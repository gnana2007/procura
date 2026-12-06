// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

interface ICoalitionRegistry {
    function isApproved(bytes32 id) external view returns (bool);
    function isMember(bytes32 id, address who) external view returns (bool);
    function getMembers(bytes32 id) external view returns (address[] memory);
}
interface IReputationRegistry { function recordOutcome(address supplier, bytes32 agreementId, bytes32 evidenceHash, uint8 outcome) external; }
interface IDecisionAudit { function record(bytes32 agreementId, uint8 kind, bytes32 hash, string calldata ref) external; }

/// @notice Holds member contributions until: all funded -> verifier submits delivery evidence -> all members confirm
/// (or dispute window lapses undisputed) -> release to supplier. The coordinator (agent service) can NEVER move funds.
/// Native-currency amounts (on Hedera's EVM relay msg.value uses 18-decimal "weibars"). Demo amounts only.
contract ProcurementEscrow {
    enum State { None, Open, Funded, DeliveryVerified, Released, Disputed, Cancelled }
    struct Escrow {
        address supplier; address verifier; uint64 deadline; uint64 disputeWindow; uint64 verifiedAt;
        State state; uint256 total; uint256 funded; bytes32 evidenceHash; uint32 confirmations; uint32 memberCount;
    }

    ICoalitionRegistry public immutable registry;
    IReputationRegistry public immutable reputation;
    IDecisionAudit public immutable audit;
    address public immutable coordinator;
    address public immutable arbiter;

    mapping(bytes32 => Escrow) public escrows;
    mapping(bytes32 => mapping(address => uint256)) public dueOf;
    mapping(bytes32 => mapping(address => uint256)) public depositedOf;
    mapping(bytes32 => mapping(address => bool)) public confirmedBy;
    uint256 private _lock = 1;

    event EscrowCreated(bytes32 indexed id, address supplier, address verifier, uint256 total);
    event Funded(bytes32 indexed id, address indexed member, uint256 amount, uint256 totalFunded);
    event EscrowFunded(bytes32 indexed id);
    event DeliveryEvidence(bytes32 indexed id, bytes32 evidenceHash);
    event ReceiptConfirmed(bytes32 indexed id, address indexed member);
    event DisputeRaised(bytes32 indexed id, address indexed member);
    event Released(bytes32 indexed id, address indexed supplier, uint256 amount);
    event Cancelled(bytes32 indexed id);
    event Refunded(bytes32 indexed id, address indexed member, uint256 amount);

    modifier nonReentrant() { require(_lock == 1, "reentrant"); _lock = 2; _; _lock = 1; }
    modifier onlyCoordinator() { require(msg.sender == coordinator, "not coordinator"); _; }

    constructor(address registry_, address reputation_, address audit_, address arbiter_) {
        registry = ICoalitionRegistry(registry_); reputation = IReputationRegistry(reputation_); audit = IDecisionAudit(audit_);
        coordinator = msg.sender; arbiter = arbiter_;
    }

    function createEscrow(bytes32 id, address supplier, address verifier, uint64 deadline, uint64 disputeWindow,
                          address[] calldata members, uint256[] calldata amounts) external onlyCoordinator {
        require(escrows[id].state == State.None, "exists");
        require(registry.isApproved(id), "agreement not approved");
        require(members.length == registry.getMembers(id).length && members.length == amounts.length, "member mismatch");
        require(supplier != address(0) && verifier != address(0) && deadline > block.timestamp, "bad params");
        uint256 total = _setDues(id, members, amounts);
        Escrow storage e = escrows[id];
        e.supplier = supplier; e.verifier = verifier; e.deadline = deadline; e.disputeWindow = disputeWindow;
        e.state = State.Open; e.total = total; e.memberCount = uint32(members.length);
        emit EscrowCreated(id, supplier, verifier, total);
    }

    function _setDues(bytes32 id, address[] calldata members, uint256[] calldata amounts) internal returns (uint256 total) {
        for (uint256 i = 0; i < members.length; i++) {
            require(registry.isMember(id, members[i]) && dueOf[id][members[i]] == 0 && amounts[i] > 0, "bad member/amount");
            dueOf[id][members[i]] = amounts[i]; total += amounts[i];
        }
    }

    function fund(bytes32 id) external payable nonReentrant {
        Escrow storage e = escrows[id];
        require(e.state == State.Open, "not open");
        uint256 due = dueOf[id][msg.sender];
        require(due > 0 && depositedOf[id][msg.sender] == 0, "nothing due");
        require(msg.value == due, "exact amount required");
        depositedOf[id][msg.sender] = msg.value; e.funded += msg.value;
        emit Funded(id, msg.sender, msg.value, e.funded);
        if (e.funded == e.total) { e.state = State.Funded; emit EscrowFunded(id); }
    }

    function submitDeliveryEvidence(bytes32 id, bytes32 evidenceHash) external {
        Escrow storage e = escrows[id];
        require(msg.sender == e.verifier, "not verifier");
        require(e.state == State.Funded && evidenceHash != bytes32(0), "bad state/evidence");
        e.state = State.DeliveryVerified; e.evidenceHash = evidenceHash; e.verifiedAt = uint64(block.timestamp);
        emit DeliveryEvidence(id, evidenceHash);
    }

    function confirmReceipt(bytes32 id) external {
        Escrow storage e = escrows[id];
        require(e.state == State.DeliveryVerified && registry.isMember(id, msg.sender) && !confirmedBy[id][msg.sender], "cannot confirm");
        confirmedBy[id][msg.sender] = true; e.confirmations++; emit ReceiptConfirmed(id, msg.sender);
    }

    function raiseDispute(bytes32 id) external {
        Escrow storage e = escrows[id];
        require(e.state == State.DeliveryVerified && registry.isMember(id, msg.sender), "cannot dispute");
        require(block.timestamp <= e.verifiedAt + e.disputeWindow, "window closed");
        e.state = State.Disputed; emit DisputeRaised(id, msg.sender);
    }

    /// @dev Release when every member confirmed, or the dispute window lapsed with no dispute.
    function release(bytes32 id) external nonReentrant {
        Escrow storage e = escrows[id];
        require(e.state == State.DeliveryVerified, "not verified");
        require(e.confirmations == e.memberCount || block.timestamp > e.verifiedAt + e.disputeWindow, "conditions unmet");
        e.state = State.Released;                                   // effects before interaction
        reputation.recordOutcome(e.supplier, id, e.evidenceHash, 0);
        audit.record(id, 4, e.evidenceHash, "released");
        (bool ok, ) = e.supplier.call{value: e.total}(""); require(ok, "payout failed");
        emit Released(id, e.supplier, e.total);
    }

    function resolveDispute(bytes32 id, bool paySupplier) external nonReentrant {
        require(msg.sender == arbiter, "not arbiter");
        Escrow storage e = escrows[id];
        require(e.state == State.Disputed, "not disputed");
        if (paySupplier) {
            e.state = State.Released;
            reputation.recordOutcome(e.supplier, id, e.evidenceHash, 2);
            audit.record(id, 4, e.evidenceHash, "dispute rejected; released");
            (bool ok, ) = e.supplier.call{value: e.total}(""); require(ok, "payout failed");
            emit Released(id, e.supplier, e.total);
        } else {
            e.state = State.Cancelled;
            reputation.recordOutcome(e.supplier, id, e.evidenceHash, 1);
            audit.record(id, 4, e.evidenceHash, "dispute upheld; refundable");
            emit Cancelled(id);
        }
    }

    /// @dev Coordinator may cancel while Open (before full funding). Anyone may cancel after the deadline if not delivered.
    function cancel(bytes32 id) external {
        Escrow storage e = escrows[id];
        bool pre = e.state == State.Open || e.state == State.Funded;
        require(pre, "not cancellable");
        require((msg.sender == coordinator && e.state == State.Open) || block.timestamp > e.deadline, "not allowed yet");
        e.state = State.Cancelled; emit Cancelled(id);
    }

    function claimRefund(bytes32 id) external nonReentrant {
        require(escrows[id].state == State.Cancelled, "not cancelled");
        uint256 amt = depositedOf[id][msg.sender]; require(amt > 0, "nothing to refund");
        depositedOf[id][msg.sender] = 0;
        (bool ok, ) = msg.sender.call{value: amt}(""); require(ok, "refund failed");
        emit Refunded(id, msg.sender, amt);
    }
}
