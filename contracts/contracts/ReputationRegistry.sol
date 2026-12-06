// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Supplier outcome counters. Only authorised recorders (the escrow contract) can write, once per agreement, with an evidence hash.
contract ReputationRegistry {
    enum Outcome { Completed, DisputeUpheld, DisputeRejected }
    struct Rep { uint32 completed; uint32 disputed; uint32 disputesUpheld; bytes32 lastEvidence; }

    address public owner;
    mapping(address => bool) public recorders;
    mapping(address => Rep) public reputation;
    mapping(bytes32 => bool) public recorded;

    event RecorderSet(address indexed who, bool allowed);
    event OutcomeRecorded(address indexed supplier, bytes32 indexed agreementId, Outcome outcome, bytes32 evidenceHash);

    constructor() { owner = msg.sender; }
    function setRecorder(address who, bool allowed) external { require(msg.sender == owner, "not owner"); recorders[who] = allowed; emit RecorderSet(who, allowed); }

    function recordOutcome(address supplier, bytes32 agreementId, bytes32 evidenceHash, Outcome outcome) external {
        require(recorders[msg.sender], "not recorder");
        require(evidenceHash != bytes32(0), "evidence required");
        require(!recorded[agreementId], "already recorded");
        recorded[agreementId] = true;
        Rep storage r = reputation[supplier];
        if (outcome != Outcome.DisputeUpheld) r.completed++;
        if (outcome != Outcome.Completed) r.disputed++;
        if (outcome == Outcome.DisputeUpheld) r.disputesUpheld++;
        r.lastEvidence = evidenceHash;
        emit OutcomeRecorded(supplier, agreementId, outcome, evidenceHash);
    }
}
