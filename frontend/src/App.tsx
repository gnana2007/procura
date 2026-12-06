import { useEffect, useState } from "react";
import { LayoutDashboard, Users, Activity, Network, Handshake, Scale, Landmark, ScrollText, Lock } from "lucide-react";
import { useRun } from "./hooks/useRun"; import { api } from "./services/api"; import * as P from "./pages/pages";

const NAV = [["Overview", LayoutDashboard, P.Overview], ["Coalition", Users, P.Coalition], ["Agents", Activity, P.Agents], ["Federated", Network, P.Federated],
  ["Negotiation", Handshake, P.Negotiation], ["Allocation", Scale, P.Allocation], ["Settlement", Landmark, P.Settlement], ["Audit", ScrollText, P.Audit], ["Privacy", Lock, P.Privacy]] as const;
const GROUPS: [string, string[]][] = [["Buy", ["Overview", "Coalition", "Negotiation", "Allocation"]], ["Run", ["Agents", "Federated", "Settlement"]], ["Trust", ["Audit", "Privacy"]]];

export default function App() {
  const [tab, setTab] = useState("Overview"); const run = useRun(); const [chain, setChain] = useState<any>(null);
  useEffect(() => { api.chain().then(setChain).catch(() => setChain({ ready: false, reason: "backend unreachable" })); }, []);
  const View: any = NAV.find(n => n[0] === tab)![2];
  const snap = { ...run.snap, chain: run.snap.chain ?? chain };
  return (
    <div className="flex min-h-screen">
      <aside className="sticky top-0 h-screen w-60 shrink-0 border-r border-line p-4">
        <div className="mb-6 flex h-9 items-center px-3 text-base font-medium">Procura</div>
        {GROUPS.map(([g, items], gi) => (
          <nav key={g} className={gi ? "mt-6" : ""} aria-label={g}>
            <div className="mb-2 px-3 text-xs text-t3">{g}</div>
            <ul className="space-y-1">{items.map(n => { const [, Icon] = NAV.find(x => x[0] === n)!; const on = tab === n;
              return (<li key={n}><button onClick={() => setTab(n)} aria-current={on ? "page" : undefined}
                className={`flex h-9 w-full items-center gap-2 rounded-lg px-3 text-left transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent ${on ? "bg-raised text-t1" : "text-t2 hover:bg-raised/60"}`}>
                <span className="flex w-4 justify-center"><Icon size={16} strokeWidth={1.5} /></span>{n}</button></li>); })}</ul>
          </nav>))}
      </aside>
      <main className="min-w-0 flex-1 px-8 py-8">
        <div className="mx-auto max-w-[1280px]">
          <h1 className="mb-6 text-xl font-medium">{tab}</h1>
          {run.error && <p role="alert" className="mb-4 rounded-lg border border-bad/40 px-4 py-3 text-sm text-bad">{run.error}</p>}
          <View snap={snap} runId={run.runId} busy={run.busy} act={run.act} />
        </div>
      </main>
    </div>);
}
