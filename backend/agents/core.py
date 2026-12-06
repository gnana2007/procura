"""Agent runtime: structured messages, a tool registry, and an activity log. Every tool call is recorded
(agent, task, tool, status, result, explanation, timestamp) and feeds the Agent Activity Centre + audit trail."""
from __future__ import annotations
import hashlib, json, time, uuid
from dataclasses import dataclass, field, asdict
from typing import Any, Callable

def now() -> float: return round(time.time(), 3)
def canon_hash(obj) -> str: return "0x" + hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()

@dataclass
class Message:
    sender: str; recipient: str; performative: str   # request | propose | counter | accept | reject | inform
    payload: dict; id: str = field(default_factory=lambda: uuid.uuid4().hex[:8]); ts: float = field(default_factory=now)

class Bus:
    """Shared in-process bus. Replace with HTTP/queue transport for real multi-host deployment."""
    def __init__(self): self.messages: list[Message] = []; self.activity: list[dict] = []
    def send(self, m: Message): self.messages.append(m); return m
    def log(self, **kw): self.activity.append(dict(ts=now(), **kw))

class Agent:
    name = "agent"
    def __init__(self, bus: Bus): self.bus, self.tools = bus, {}
    def tool(self, name: str, fn: Callable): self.tools[name] = fn
    def call(self, tool: str, task: str, explain: Callable[[Any], str] | str = "", **kw):
        try:
            out = self.tools[tool](**kw); status = "ok"
        except Exception as e:  # failures are surfaced, never hidden
            out, status = {"error": str(e)}, "failed"
        self.bus.log(agent=self.name, task=task, tool=tool, status=status, result=_brief(out),
                     explanation=explain(out) if callable(explain) and status == "ok" else (explain if isinstance(explain, str) else ""))
        if status == "failed": raise RuntimeError(f"{self.name}.{tool} failed: {out['error']}")
        return out
    def send(self, to, perf, payload): return self.bus.send(Message(self.name, to, perf, payload))

def _brief(o, n=240):
    s = json.dumps(o, default=str); return s if len(s) <= n else s[:n] + "…"
