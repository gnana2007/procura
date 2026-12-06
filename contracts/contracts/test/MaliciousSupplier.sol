// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;
interface IEscrow { function release(bytes32) external; }
/// @notice Test-only: tries to re-enter release() when paid.
contract MaliciousSupplier {
    IEscrow public escrow; bytes32 public id; bool public reentryReverted;
    function arm(address e, bytes32 i) external { escrow = IEscrow(e); id = i; }
    receive() external payable { try escrow.release(id) {} catch { reentryReverted = true; } }
}
