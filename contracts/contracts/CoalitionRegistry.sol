// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Immutable-membership coalition records. Members approve a specific agreementHash. No confidential data on-chain.
contract CoalitionRegistry {
    enum Status { None, Proposed, Approved, Cancelled }
    struct Coalition { address coordinator; bytes32 agreementHash; Status status; uint32 approvals; address[] members; }

    address public owner;
    mapping(address => bool) public coordinators;
    mapping(bytes32 => Coalition) private coalitions;
    mapping(bytes32 => mapping(address => bool)) public isMember;
    mapping(bytes32 => mapping(address => bool)) public hasApproved;

    event CoalitionCreated(bytes32 indexed id, address indexed coordinator, bytes32 agreementHash, uint256 memberCount);
    event MemberApproved(bytes32 indexed id, address indexed member);
    event CoalitionApproved(bytes32 indexed id);
    event CoalitionCancelled(bytes32 indexed id);
    event CoordinatorSet(address indexed who, bool allowed);

    modifier onlyOwner() { require(msg.sender == owner, "not owner"); _; }
    modifier onlyCoordinator() { require(coordinators[msg.sender], "not coordinator"); _; }

    constructor() { owner = msg.sender; coordinators[msg.sender] = true; emit CoordinatorSet(msg.sender, true); }

    function setCoordinator(address who, bool allowed) external onlyOwner { coordinators[who] = allowed; emit CoordinatorSet(who, allowed); }

    function createCoalition(bytes32 id, address[] calldata members, bytes32 agreementHash) external onlyCoordinator {
        require(coalitions[id].status == Status.None, "exists");
        require(members.length >= 2 && members.length <= 32, "member count");
        require(agreementHash != bytes32(0), "empty hash");
        Coalition storage c = coalitions[id];
        c.coordinator = msg.sender; c.agreementHash = agreementHash; c.status = Status.Proposed;
        for (uint256 i = 0; i < members.length; i++) {
            address m = members[i];
            require(m != address(0) && !isMember[id][m], "bad/duplicate member");
            isMember[id][m] = true; c.members.push(m);
        }
        emit CoalitionCreated(id, msg.sender, agreementHash, members.length);
    }

    /// @dev Member wallet signs (sends) the approval itself, binding it to the exact agreement hash it reviewed.
    function approve(bytes32 id, bytes32 agreementHash) external {
        Coalition storage c = coalitions[id];
        require(c.status == Status.Proposed, "not proposed");
        require(isMember[id][msg.sender], "not member");
        require(c.agreementHash == agreementHash, "hash mismatch");
        require(!hasApproved[id][msg.sender], "already approved");
        hasApproved[id][msg.sender] = true; c.approvals++;
        emit MemberApproved(id, msg.sender);
        if (c.approvals == c.members.length) { c.status = Status.Approved; emit CoalitionApproved(id); }
    }

    function cancel(bytes32 id) external {
        Coalition storage c = coalitions[id];
        require(c.status == Status.Proposed, "not cancellable");
        require(msg.sender == c.coordinator || isMember[id][msg.sender], "not allowed");
        c.status = Status.Cancelled; emit CoalitionCancelled(id);
    }

    function isApproved(bytes32 id) external view returns (bool) { return coalitions[id].status == Status.Approved; }
    function statusOf(bytes32 id) external view returns (Status) { return coalitions[id].status; }
    function agreementHashOf(bytes32 id) external view returns (bytes32) { return coalitions[id].agreementHash; }
    function getMembers(bytes32 id) external view returns (address[] memory) { return coalitions[id].members; }
    function approvalsOf(bytes32 id) external view returns (uint32) { return coalitions[id].approvals; }
}
