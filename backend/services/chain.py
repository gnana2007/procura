"""EVM chain adapter (Hedera Testnet via JSON-RPC relay, or local Hardhat node). web3.py + compiled Hardhat artifacts.
Rules: every call returns status confirmed|failed with the real tx hash/receipt; if the chain is not configured, calls return
status 'not_executed' with tx_hash None. NEVER fabricates a hash. The LLM layer has no access to this module."""
import json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "contracts"
USD = lambda cents: cents * int(os.getenv("WEI_PER_CENT", 10**13))   # demo scaling: 1 cent -> 1e13 wei (HBAR on the relay is 18-decimals)

class ChainAdapter:
    def __init__(self):
        self.ready, self.reason, self.w3 = False, "", None
        dep = Path(os.getenv("DEPLOYMENT_FILE", ROOT / "deployments" / "hederaTestnet.json"))
        rpc = os.getenv("CHAIN_RPC_URL") or os.getenv("HEDERA_RPC_URL")
        if not (dep.exists() and rpc): self.reason = "no deployment file or CHAIN_RPC_URL; run `npm run deploy:hedera` in /contracts"; return
        try:
            from web3 import Web3
            self.w3 = Web3(Web3.HTTPProvider(rpc)); assert self.w3.is_connected(), "RPC unreachable"
            self.dep = json.loads(dep.read_text()); self.c = {n: self.w3.eth.contract(address=self.dep[n], abi=self._abi(n))
                for n in ("CoalitionRegistry", "ProcurementEscrow", "ReputationRegistry", "DecisionAuditRegistry")}
            self.ready = True
        except Exception as e: self.reason = f"chain init failed: {e}"

    @staticmethod
    def _abi(n): return json.loads((ROOT / "artifacts" / "contracts" / f"{n}.sol" / f"{n}.json").read_text())["abi"]
    def info(self): return dict(ready=self.ready, reason=self.reason, network=self.dep.get("network") if self.ready else None,
                                chain_id=self.dep.get("chainId") if self.ready else None, contracts={k: v for k, v in (self.dep.items() if self.ready else []) if k[0].isupper()})
    def _key(self, who): return os.getenv("COORDINATOR_KEY" if who == "coordinator" else "VERIFIER_KEY" if who == "verifier" else f"MEMBER_KEY_{who.upper()}")

    def tx(self, contract, fn, *args, who="coordinator", value=0) -> dict:
        if not self.ready: return dict(status="not_executed", tx_hash=None, error=self.reason)
        key = self._key(who)
        if not key: return dict(status="not_executed", tx_hash=None, error=f"no signing key configured for '{who}' (member wallets sign their own approvals)")
        try:
            acct = self.w3.eth.account.from_key(key); f = getattr(self.c[contract].functions, fn)(*args)
            txn = f.build_transaction({"from": acct.address, "nonce": self.w3.eth.get_transaction_count(acct.address), "value": value,
                                           "chainId": self.dep["chainId"], "gasPrice": self.w3.eth.gas_price})
            txn["gas"] = int(self.w3.eth.estimate_gas(txn) * 1.3)
            h = self.w3.eth.send_raw_transaction(acct.sign_transaction(txn).raw_transaction); r = self.w3.eth.wait_for_transaction_receipt(h, timeout=120)
            ok = r.status == 1
            return dict(status="confirmed" if ok else "failed", tx_hash=h.hex(), block=r.blockNumber, gas_used=r.gasUsed, signer=acct.address, contract=self.dep[contract], function=fn, error=None if ok else "reverted")
        except Exception as e: return dict(status="failed", tx_hash=None, error=str(e)[:300], function=fn)

    def address_of(self, who):
        k = self._key(who); return self.w3.eth.account.from_key(k).address if (self.ready and k) else None
    @staticmethod
    def b32(h: str) -> bytes: return bytes.fromhex(h[2:])
