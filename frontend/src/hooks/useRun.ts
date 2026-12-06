import { useState, useCallback } from "react"; import { api } from "../services/api"; import type { Snap } from "../types";
export function useRun() {
  const [runId, setRunId] = useState<string>(""); const [snap, setSnap] = useState<Snap>({}); const [busy, setBusy] = useState(""); const [error, setError] = useState("");
  const act = useCallback(async (label: string, fn: (id: string) => Promise<Snap>) => {
    setBusy(label); setError("");
    try { let id = runId; if (!id) { id = (await api.newRun()).run_id; setRunId(id); } setSnap(await fn(id)); }
    catch (e: any) { setError(e.message); } finally { setBusy(""); }
  }, [runId]);
  return { runId, snap, busy, error, act };
}
