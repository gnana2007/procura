const BASE = (import.meta as any).env?.VITE_API_URL ?? "http://localhost:8000";
async function call(path: string, method = "GET", body?: unknown) {
  const r = await fetch(BASE + path, { method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).detail ?? r.statusText);
  return r.json();
}
export const api = {
  businesses: () => call("/api/businesses"), chain: () => call("/api/chain"), newRun: () => call("/api/runs", "POST"),
  snapshot: (id: string) => call(`/api/runs/${id}`),
  request: (id: string, requester: string, text: string) => call(`/api/runs/${id}/request`, "POST", { requester, text }),
  coalition: (id: string) => call(`/api/runs/${id}/coalition`, "POST"),
  federated: (id: string, rounds = 20, multi_seed = false) => call(`/api/runs/${id}/federated`, "POST", { rounds, multi_seed }),
  negotiate: (id: string) => call(`/api/runs/${id}/negotiate`, "POST"),
  allocate: (id: string, method: string) => call(`/api/runs/${id}/allocate`, "POST", { method }),
  challenge: (id: string) => call(`/api/runs/${id}/challenge`),
  approvals: (id: string, decisions: Record<string, boolean>) => call(`/api/runs/${id}/approvals`, "POST", { decisions }),
  settle: (id: string) => call(`/api/runs/${id}/settle`, "POST", { deliver: true }),
  report: (id: string) => call(`/api/runs/${id}/report`),
};
