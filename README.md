# Procura — privacy-preserving autonomous collective procurement

Businesses run local agents that find compatible partners, form temporary buying coalitions, negotiate with suppliers, split cost with
auditable fair-allocation maths, and settle through escrow contracts. **Centrepiece: privacy-preserving coalition formation + the Fair Allocation Engine.**

> Everything in the demo is fictional: 3 demo businesses, SIMULATED suppliers/reputation, SYNTHETIC datasets. Amounts are not real money.

## What is verified vs. what you must run yourself
| Component | Status |
|---|---|
| Allocation engine (proportional / marginal / exact Shapley, subsidies, challenge) | ✅ implemented and unit-tested (`backend/tests/test_allocation.py`) |
| Agents, message bus, 2-stage coalition, negotiation, verification, hash-chained audit, orchestrator | ✅ implemented and tested end-to-end offline (`backend/tests/test_pipeline.py`, `scripts/demo.py`) |
| Federated learning (3 isolated clients, FedAvg, parameter-only exchange) | ✅ runs and tested with numpy clients; **Flower wrapper (`federated/flower_app.py`) written but not executed in the build sandbox** |
| Solidity contracts + Hardhat tests + deploy/e2e scripts | ⚠️ written carefully, **not compiled or run** (no network in the build sandbox). Run `npm test` first and fix any compiler issue |
| FastAPI service, SQLAlchemy persistence, web3 adapter | ⚠️ syntax-checked only; needs `pip install -r backend/requirements.txt` |
| React frontend (9 views, restyled with the unslop skill) | ⚠️ type-checked against stub module declarations only (no `npm install` in the build sandbox); needs `npm install` and a visual check in a browser |
| Real Hedera Testnet transaction | ⚠️ needs your funded testnet accounts; the backend reports `not_executed` (never a fake hash) until configured |

## Quick start
```bash
# 1. Offline end-to-end demo + tests (numpy only)
python scripts/demo.py
PYTHONPATH=. python scripts/mini_pytest.py backend/tests/*.py      # or: pytest backend/tests

# 2. Contracts
cd contracts && npm install && npm test            # unit tests (Hardhat in-process)
npm run e2e:local                                  # full lifecycle with real signed txs on local Hardhat

# 3. Hedera Testnet: create 6 ECDSA accounts at portal.hedera.com, fund them, copy .env.example -> .env, fill keys
npm run deploy:hedera && npm run e2e:hedera        # prints real tx hashes (look them up on hashscan.io/testnet)

# 4. Full app
pip install -r backend/requirements.txt && PYTHONPATH=. uvicorn backend.main:app --reload
cd frontend && npm install && npm run dev          # http://localhost:5173
# Flower: pip install flwr && python -m federated.flower_app simulate
```



## Measured federated result (synthetic, 10 seeds × 30 rounds, held-out local test sets)
Mean AUC: local-only 0.634 ± 0.019, federated 0.642 ± 0.021, pooled benchmark 0.637. Federated beat local in 6/10 seeds.
**Conclusion: no demonstrated improvement.** With a low-dimensional logistic model, local data is already adequate; the value shown is that
the federated model matches local performance without any raw data leaving a client. Do not claim otherwise without a harder task or real data.

## Architecture & honest limitations
- **Privacy boundary** = `BusinessClient` object (private fields name-mangled, only decisions leave). Production: separate hosts + authenticated API.
  Repeated feasibility queries can leak information; no rate-limiting on queries per business in the simulation. Baselines are shared with the allocation
  engine *by permission* (needed to compute savings).
- **Federated**: parameters are exchanged in clear; **no secure aggregation**. DP is simulated clip+Gaussian noise without epsilon accounting (`--dp`).
- **Allocation**: integer cents, exact `Fraction` Shapley, largest-remainder rounding, explicit subsidy record if a cap would be violated, infeasibility reported not hidden.
  Marginal method rescales weights to the payable total. No method is claimed universally fair.
- **Agents**: tools and decisions are deterministic Python. Hugging Face (`InferenceClient`, `HF_TOKEN`) is used only for request extraction and
  selection explanations; output is validated (`validate_request`) and falls back to deterministic logic. No LLM path reaches the chain adapter.
  Core uses dataclass/function validation; Pydantic validates the HTTP boundary (`backend/api/schemas.py`). `smolagents` is listed but not wired in.
- **Chain**: coordinator (agent service) can create records but can never move funds. Funds release only after full funding → verifier evidence →
  all members confirm (or undisputed window) . Disputes go to an arbiter. Reputation is writable only by the escrow contract, once per agreement.
  Verifier and arbiter are trusted roles in this MVP. Wallet-signature auth for the HTTP API is **not** implemented (members sign on-chain approvals only).
- Hedera amounts: the JSON-RPC relay uses 18-decimal units; `WEI_PER_CENT` scales demo cents to tiny HBAR amounts.
- Not built: separate landing/auth pages, supplier-reputation page (data is in `ReputationRegistry`), role-based API auth, deployment manifests.

## Frontend design credit
The frontend visual pass follows the **unslop** skill by Damir Sokolovsky ([@heydamir](https://x.com/heydamir)), CC BY 4.0, https://github.com/heydamir/unslop.
Applied: graphite neutral ramp with one kraft accent, IBM Plex Sans/Mono, sentence-case labels, line icons at one size and stroke, no gradients/glows/emoji,
4px spacing grid, one accent per chart, quiet motion (`transition-colors` only). Direction: *exact, quiet, ledger-like; kraft-paper and packing-bench world;
signature = hollow dot for data that stays local, filled dot for data that is shared.*
Not applied: the skill's `tokens.md`, `signs.md` and `visuals.md` references could not be fetched, so exact token values are my own choices following the main SKILL.md rules.
No hero image or story video was made.
