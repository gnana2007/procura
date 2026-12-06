// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/// @notice Append-only log of hashes (decision reports, agreement hashes, tx refs). Never stores report contents.
contract DecisionAuditRegistry {
    enum Kind { DecisionReport, AgreementHash, TransactionRef, DeliveryEvidence, Other }
    struct Entry { Kind kind; bytes32 hash; string ref; address recorder; uint64 timestamp; }

    address public owner;
    mapping(address => bool) public recorders;
    mapping(bytes32 => Entry[]) private entries;

    event Recorded(bytes32 indexed agreementId, uint256 indexed index, Kind kind, bytes32 hash, string ref, address recorder);
    event RecorderSet(address indexed who, bool allowed);

    constructor() { owner = msg.sender; recorders[msg.sender] = true; }
    function setRecorder(address who, bool allowed) external { require(msg.sender == owner, "not owner"); recorders[who] = allowed; emit RecorderSet(who, allowed); }

    function record(bytes32 agreementId, Kind kind, bytes32 hash, string calldata ref) external {
        require(recorders[msg.sender], "not recorder");
        require(hash != bytes32(0) && bytes(ref).length <= 128, "bad input");
        entries[agreementId].push(Entry(kind, hash, ref, msg.sender, uint64(block.timestamp)));
        emit Recorded(agreementId, entries[agreementId].length - 1, kind, hash, ref, msg.sender);
    }
    function count(bytes32 agreementId) external view returns (uint256) { return entries[agreementId].length; }
    function get(bytes32 agreementId, uint256 i) external view returns (Entry memory) { return entries[agreementId][i]; }
}
