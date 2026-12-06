"""FastAPI service. Run: uvicorn backend.main:app --reload   (from repo root, with PYTHONPATH=.)
Each run is a ProcuraSession kept in memory and snapshotted to SQL. Human approvals are explicit API calls; no LLM path reaches settlement."""
import json, os, time, uuid
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from backend.api.schemas import *
from backend.database import models as db
from backend.services.orchestrator import ProcuraSession
from backend.services.demo_data import DEMO_BUSINESSES

app = FastAPI(title="Procura API")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("CORS_ORIGINS", "http://localhost:5173").split(","), allow_methods=["*"], allow_headers=["*"])
db.init(); RUNS: dict[str, ProcuraSession] = {}; HITS: dict[str, list[float]] = {}

@app.middleware("http")
async def rate_limit(request: Request, call_next):          # simple per-IP limiter (use a gateway/redis in production)
    ip = request.client.host if request.client else "?"; now = time.time(); h = [t for t in HITS.get(ip, []) if now - t < 60]; h.append(now); HITS[ip] = h
    if len(h) > int(os.getenv("RATE_LIMIT_PER_MIN", "120")):
        from fastapi.responses import JSONResponse; return JSONResponse({"detail": "rate limit"}, status_code=429)
    return await call_next(request)

def get(rid) -> ProcuraSession:
    if rid not in RUNS: raise HTTPException(404, "unknown run")
    return RUNS[rid]
def persist(rid, s):
    snap = json.dumps(s.snapshot(), default=str)
    with db.Session() as d:
        d.merge(db.RunRecord(id=rid, created=time.time(), snapshot=snap)); d.commit()
    return json.loads(snap)

@app.get("/api/businesses")
def businesses(): return [dict(id=k, name=v["name"], category=v["category"], qty=v["qty"], delivery_days=v["delivery_days"], privacy=v["privacy"]) for k, v in DEMO_BUSINESSES.items()]  # public view only
@app.get("/api/chain")
def chain(): return ProcuraSession().chain.info()
@app.post("/api/runs")
def create_run():
    rid = uuid.uuid4().hex[:10]; RUNS[rid] = ProcuraSession(); return dict(run_id=rid)
@app.get("/api/runs/{rid}")
def snapshot(rid: str): return persist(rid, get(rid))
@app.post("/api/runs/{rid}/request")
def request_(rid: str, b: RequestIn):
    s = get(rid); s.submit_request(b.requester, b.text); return persist(rid, s)
@app.post("/api/runs/{rid}/coalition")
def coalition(rid: str):
    s = get(rid); s.form_coalition(); return persist(rid, s)
@app.post("/api/runs/{rid}/federated")
def federated(rid: str, b: FederatedIn):
    s = get(rid); s.federated(b.rounds, b.multi_seed); return persist(rid, s)
@app.post("/api/runs/{rid}/negotiate")
def negotiate(rid: str):
    s = get(rid)
    try: s.negotiate()
    except RuntimeError as e: raise HTTPException(409, str(e))
    return persist(rid, s)
@app.post("/api/runs/{rid}/allocate")
def allocate(rid: str, b: AllocateIn):
    s = get(rid); s.allocate(b.method); return persist(rid, s)
@app.get("/api/runs/{rid}/challenge")
def challenge(rid: str): return get(rid).challenge()
@app.post("/api/runs/{rid}/approvals")
def approvals(rid: str, b: ApprovalsIn):
    s = get(rid); s.approvals(b.decisions); return persist(rid, s)
@app.post("/api/runs/{rid}/settle")
def settle(rid: str, b: SettleIn):
    s = get(rid); s.settle(b.deliver); return persist(rid, s)
@app.get("/api/runs/{rid}/report")
def report(rid: str): return get(rid).report()
