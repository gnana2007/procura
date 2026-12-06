import { useState } from "react";
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, LineChart, Line, CartesianGrid } from "recharts";
import { api } from "../services/api";
import { Card, Status, Act, Empty, Note, Stat, Bar1, Tbl, Visibility, Dot, tick, tooltipStyle } from "../components/ui";
import { money, label, Snap } from "../types";

type P = { snap: Snap; runId: string; busy: string; act: (l: string, f: (id: string) => Promise<Snap>) => Promise<void> };
const GRID = "rgba(236,236,238,0.08)"; const NEUTRALS = ["#70707a", "#a2a2a9"]; const ACCENT = "#d29a62";
const SIM = "Fictional businesses, simulated suppliers, synthetic data. Amounts are not real money.";

export function Overview({ snap, busy, act }: P) {
  const [text, setText] = useState("I need 300 packaging boxes, with delivery within seven days. The quality must meet the specified standard.");
  const a = snap.allocation?.chosen; const pct = a ? Math.round((100 * a.total_savings_cents) / a.baseline_total_cents) : null;
  const steps: [string, boolean][] = [["Request parsed", !!snap.request], ["Coalition formed", !!snap.coalition], ["Federated model trained", !!snap.federated], ["Supplier selected", !!snap.selected], ["Cost allocated", !!a], ["Members approved", !!snap.approvals?.length && snap.approvals.every((x: any) => x.approved)], ["Escrow released", snap.settlement?.stage === "payment_released"]];
  return (
    <div className="space-y-8">
      <div className="max-w-2xl"><h2 className="text-2xl font-medium">Buy together without sharing your prices</h2>
        <p className="mt-3 leading-6 text-t2">Each business runs its own agent. The agents find partners, negotiate with suppliers, split the cost with a method you can inspect, and settle through escrow.</p></div>
      <Note>{SIM}</Note>
      <div className="grid grid-cols-12 gap-4">
        <Card className="col-span-12 lg:col-span-7">
          <label htmlFor="req" className="mb-2 block text-xs text-t3">Request</label>
          <textarea id="req" className="w-full rounded-lg border border-line bg-raised p-3 text-sm leading-5 focus-visible:outline focus-visible:outline-2 focus-visible:outline-accent" rows={3} value={text} onChange={e => setText(e.target.value)} />
          <div className="mt-4 flex flex-wrap gap-2">
            <Act label="Parse request" busy={busy} onClick={() => act("Parse request", id => api.request(id, "greenpack", text))} />
            <Act ghost label="Form coalition" busy={busy} disabled={!snap.request} onClick={() => act("Form coalition", id => api.coalition(id))} />
            <Act ghost label="Train federated model" busy={busy} disabled={!snap.coalition} onClick={() => act("Train federated model", id => api.federated(id))} />
            <Act ghost label="Negotiate" busy={busy} disabled={!snap.coalition} onClick={() => act("Negotiate", id => api.negotiate(id))} />
            <Act ghost label="Allocate cost" busy={busy} disabled={!snap.selected} onClick={() => act("Allocate cost", id => api.allocate(id, "shapley"))} />
          </div></Card>
        <Card className="col-span-12 lg:col-span-5"><div className="grid grid-cols-2 gap-6">
          <Stat accent label="Total savings" value={money(a?.total_savings_cents)} meta={pct != null ? `${pct}% vs buying alone` : undefined} />
          <Stat label="Coalition" value={snap.coalition ? `${snap.coalition.total_qty} units` : "—"} meta={snap.coalition ? `${snap.coalition.members.length} members` : undefined} />
          <Stat label="Payable" value={money(a?.total_payable_cents)} meta={a ? `${a.method} allocation` : undefined} />
          <Stat label="Settlement" value={<span className="text-base">{snap.settlement?.stage?.replace(/_/g, " ") ?? "—"}</span>} /></div></Card>
      </div>
      <Card title="Progress"><ul className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">{steps.map(([l, ok]) => <li key={l}><Status s={ok ? `ok · ${l}` : l} /></li>)}</ul></Card>
    </div>);
}

export function Coalition({ snap }: P) {
  if (!snap.discovery) return <Empty t="Parse a request and form a coalition on the Overview page" />;
  return (
    <div className="space-y-4">
      <Card title="Public matching" right={<Visibility kind="shared" label="category, zone, window, approximate quantity" />}>
        <Tbl head={["Business", "Match", "Quantity", "Delivery", "Result"]} right={[2]}
          rows={snap.discovery.map((d: any) => [d.name, <span className="flex items-center gap-3"><span className="num w-10">{d.compatibility.toFixed(2)}</span><Bar1 pct={d.compatibility * 100} /></span>, d.qty, d.delivery ? "Compatible" : "Incompatible", <Status s={d.eligible ? "eligible" : "excluded"} />])} /></Card>
      <Card title="Private feasibility" right={<Visibility kind="local" label="budgets and reservation prices stay local" />}>
        <Tbl head={["Business", "Response"]} rows={snap.feasibility.map((f: any) => [label(f.member), <Status s={f.status} />])} /></Card>
      <Card title="Proposal"><p className="leading-6 text-t2">{snap.coalition.total_qty} units across {snap.coalition.members.map(label).join(", ")}. Indicative catalogue price <span className="num text-t1">{money(snap.coalition.proposal.indicative_unit_cents)}</span> per unit (simulated).</p></Card>
    </div>);
}

export function Agents({ snap }: P) {
  return (
    <div className="space-y-4">
      <Card title="Agent activity">{!snap.activity?.length ? <Empty t="No activity yet" /> :
        <Tbl head={["Time", "Agent", "Tool", "Status", "Result", "Explanation"]} rows={snap.activity.map((a: any) => [<span className="num text-t3">{new Date(a.ts * 1000).toLocaleTimeString()}</span>, a.agent, <span className="num">{a.tool}</span>, <Status s={a.status} />, <span className="num text-xs text-t2">{a.result}</span>, <span className="text-xs text-t2">{a.explanation}</span>])} />}</Card>
      <Card title="Messages">{!snap.messages?.length ? <Empty t="No messages yet" /> : <ul className="space-y-1">{snap.messages.slice(-25).map((m: any) => <li key={m.id} className="num text-xs text-t2">{m.sender} → {m.recipient} <span className="text-t3">{m.performative}</span> {JSON.stringify(m.payload)}</li>)}</ul>}</Card>
    </div>);
}

export function Federated({ snap, busy, act }: P) {
  const f = snap.federated; const [ms, setMs] = useState(false); const names: string[] = f ? Object.keys(f.local_only) : [];
  const series = f ? f.history.map((h: any) => { const v = names.map(k => h.global_metrics[k].auc); return { round: h.round, mean: v.reduce((a: number, b: number) => a + b, 0) / v.length, ...Object.fromEntries(names.map((k, i) => [k, v[i]])) }; }) : [];
  return (
    <div className="space-y-4">
      <Note>Synthetic data on three simulated clients. Updates travel as plain parameter vectors: secure aggregation is not implemented, and differential privacy is off.</Note>
      <div className="flex items-center gap-4"><Act label="Train federated model" busy={busy} disabled={!snap.coalition} onClick={() => act("Train federated model", id => api.federated(id, 20, ms))} />
        <label className="flex items-center gap-2 text-xs text-t2"><input type="checkbox" checked={ms} onChange={e => setMs(e.target.checked)} />Also run the 10-seed comparison</label></div>
      {!f ? <Empty t="Not run yet" /> : (<>
        <div className="grid grid-cols-12 gap-4">
          <Card title="Global model AUC by round" className="col-span-12 lg:col-span-8"><div className="h-72"><ResponsiveContainer>
            <LineChart data={series}><CartesianGrid stroke={GRID} vertical={false} /><XAxis dataKey="round" tick={tick} stroke={GRID} /><YAxis domain={[0.4, 0.8]} tick={tick} stroke={GRID} width={36} /><Tooltip contentStyle={tooltipStyle} />
              {names.map((k, i) => <Line key={k} dataKey={k} stroke={NEUTRALS[i % 2]} strokeOpacity={0.6} dot={false} strokeWidth={1} />)}<Line dataKey="mean" name="mean of clients" stroke={ACCENT} dot={false} strokeWidth={2} /></LineChart></ResponsiveContainer></div></Card>
          <Card title="Local only vs federated" className="col-span-12 lg:col-span-4">
            <Tbl head={["Client", "Local", "Federated"]} right={[1, 2]} rows={[...names.map(k => [label(k), f.local_only[k].auc.toFixed(3), f.federated[k].auc.toFixed(3)]), [<span className="text-t3">Mean</span>, f.summary.mean_auc_local.toFixed(3), <span className="text-accent">{f.summary.mean_auc_federated.toFixed(3)}</span>]]} />
            <p className="mt-4 text-xs leading-5 text-t3">AUC on each client's held-out set. A single run is not evidence of improvement. Pooled-data benchmark: <span className="num">{f.summary.mean_auc_pooled.toFixed(3)}</span>.</p></Card></div>
        <Card title="What left each client" right={<Visibility kind="local" label="raw datasets stayed local" />}>
          <div className="grid grid-cols-2 gap-6 md:grid-cols-4"><Stat label="Clients" value={f.n_clients} /><Stat label="Rounds" value={f.rounds} /><Stat label="Raw records sent" value={f.privacy.raw_records_sent_to_server} />
            <Stat label="Parameter bytes sent" value={f.privacy.parameter_bytes_sent_to_server.toLocaleString("en-US")} meta={`${f.privacy.raw_dataset_bytes_kept_local.toLocaleString("en-US")} bytes of data kept local`} /></div></Card>
        {f.multi_seed && <Card title="Ten-seed comparison"><p className="leading-6 text-t2">Federated beat local on AUC in {f.multi_seed.federated_beats_local_auc_in}. Mean AUC <span className="num text-t1">{f.multi_seed.aggregate.mean_auc_local.mean.toFixed(3)} ± {f.multi_seed.aggregate.mean_auc_local.std.toFixed(3)}</span> local against <span className="num text-t1">{f.multi_seed.aggregate.mean_auc_federated.mean.toFixed(3)} ± {f.multi_seed.aggregate.mean_auc_federated.std.toFixed(3)}</span> federated.</p></Card>}</>)}
    </div>);
}

export function Negotiation({ snap }: P) {
  if (!snap.deals) return <Empty t="Form a coalition, then negotiate from the Overview page" />;
  return (
    <div className="space-y-4">
      <Note>Supplier quotes and reputation evidence are simulated seed data.</Note>
      <Card title="Offers"><Tbl head={["Supplier", "Initial", "Final", "Quality", "Lead time", "On time", "Verdict"]} right={[1, 2, 4, 5]}
        rows={snap.verification.map((v: any, i: number) => [v.supplier, money(snap.deals[i].initial_unit_cents), money(v.unit_cents), v.quality, `${v.lead_days} d`, `${Math.round(v.reliability * 100)}%`,
          v.eligible ? <Status s="eligible" /> : <span className="text-xs text-bad">{v.issues.join("; ")}</span>])} /></Card>
      <Card title="Selected supplier"><p className="leading-6 text-t2"><span className="text-t1">{snap.selected.supplier}</span>. {snap.selection_explanation.text} <span className="text-xs text-t3">({snap.selection_explanation.engine})</span></p></Card>
      <Card title="Rounds"><Tbl head={["Supplier", "Round", "Buyer counter", "Supplier offer", ""]} right={[1, 2, 3]}
        rows={snap.deals.flatMap((d: any) => d.rounds.map((r: any) => [d.supplier, r.round, money(r.buyer_counter), money(r.supplier_offer_after), r.accepted ? <Status s="ok · accepted" /> : ""]))} /></Card>
    </div>);
}

export function Allocation({ snap, busy, act, runId }: P) {
  const a = snap.allocation; const [ch, setCh] = useState<any>(null); const methods = ["proportional", "marginal", "shapley"];
  return (
    <div className="space-y-4">
      <div className="flex gap-2" role="group" aria-label="Allocation method">{methods.map(m => <Act key={m} ghost label={m} pressed={a?.chosen.method === m} busy={busy} disabled={!snap.selected} onClick={() => act(m, id => api.allocate(id, m))} />)}</div>
      {!a ? <Empty t="Negotiate first, then allocate" /> : (<>
        <div className="grid grid-cols-12 gap-4">
          <Card className="col-span-12 lg:col-span-4"><div className="space-y-6">
            <Stat accent label="Total savings" value={money(a.chosen.total_savings_cents)} meta={`vs ${money(a.chosen.baseline_total_cents)} buying alone`} />
            <Stat label="Payable" value={money(a.chosen.total_payable_cents)} meta={`goods ${money(a.chosen.cost_breakdown.goods)} · delivery ${money(a.chosen.cost_breakdown.delivery)} · tax ${money(a.chosen.cost_breakdown.tax)} · fees ${money(a.chosen.cost_breakdown.fee)}`} /></div></Card>
          <Card title="Contribution by method" className="col-span-12 lg:col-span-8"><div className="h-64"><ResponsiveContainer>
            <BarChart data={a.chosen.rows.map((r: any, i: number) => ({ member: label(r.member).split(" ")[0], ...Object.fromEntries(methods.map(m => [m, a.all[m].rows[i].contribution_cents / 100])) }))} barGap={2}>
              <CartesianGrid stroke={GRID} vertical={false} /><XAxis dataKey="member" tick={tick} stroke={GRID} /><YAxis tick={tick} stroke={GRID} width={56} /><Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(236,236,238,0.04)" }} />
              {methods.map((m, i) => <Bar key={m} dataKey={m} fill={m === a.chosen.method ? ACCENT : NEUTRALS[i % 2]} radius={[2, 2, 0, 0]} />)}</BarChart></ResponsiveContainer></div>
            <p className="mt-2 text-xs text-t3">Highlighted: the method used for this agreement.</p></Card></div>
        <Card title={`Allocation by ${a.chosen.method}`}>
          <Tbl head={["Business", "Units", "Buying alone", "Contribution", "Saving", "Saving %"]} right={[1, 2, 3, 4, 5]} rows={a.chosen.rows.map((r: any) => [label(r.member), r.qty, money(r.baseline_cents), money(r.contribution_cents), money(r.saving_cents), `${r.saving_pct.toFixed(1)}%`])} />
          <p className="mt-4 max-w-3xl text-xs leading-5 text-t3">{a.explain[a.chosen.method]} No method is universally fair, so compare them above and challenge any result.</p>
          <p className="num mt-2 break-all text-xs text-t3">input {a.agreement.input_hash}</p>
          <div className="mt-4 flex items-center gap-4"><Act ghost label="Recompute independently" busy={busy} onClick={async () => setCh(await api.challenge(runId))} />{ch && <Status s={ch.valid ? "ok · reproduced exactly" : "mismatch"} />}</div></Card></>)}
    </div>);
}

const LIFE = ["proposed", "human_approved", "onchain_committed", "escrow_funded", "delivery_verified", "payment_released"];
export function Settlement({ snap, busy, act }: P) {
  const st = snap.settlement; const at = st ? LIFE.indexOf(st.stage) : -1;
  return (
    <div className="space-y-4">
      <Note>{snap.chain?.ready ? `Connected to ${snap.chain.network} (chain ${snap.chain.chain_id}).` : `Chain not configured: ${snap.chain?.reason ?? "start the backend first"}. Settlement steps report not_executed and no transaction is simulated.`}</Note>
      <Card title="Approval" right={<Visibility kind="shared" label="each business signs its own commitment" />}>
        {!snap.allocation ? <Empty t="Allocate the cost first" /> : (<>
          <div className="flex flex-wrap gap-2"><Act label="All three approve" busy={busy} onClick={() => act("All three approve", id => api.approvals(id, { greenpack: true, urbancart: true, freshbox: true }))} />
            <Act ghost label="FreshBox rejects" busy={busy} onClick={() => act("FreshBox rejects", id => api.approvals(id, { greenpack: true, urbancart: true, freshbox: false }))} />
            <Act ghost label="Execute settlement" busy={busy} disabled={st?.stage !== "human_approved"} onClick={() => act("Execute settlement", id => api.settle(id))} /></div>
          {snap.approvals && <ul className="mt-4 flex flex-wrap gap-6">{snap.approvals.map((x: any) => <li key={x.member} className="flex items-center gap-2">{label(x.member)}<Status s={x.approved ? "approved" : "rejected"} /></li>)}</ul>}</>)}</Card>
      <Card title="Lifecycle"><ol className="grid grid-cols-6 gap-2">{LIFE.map((l, i) => (
        <li key={l}><div className="relative mb-3 h-2"><div className={`absolute left-0 right-0 top-1/2 h-px ${i <= at ? "bg-accent" : "bg-line"}`} /><span className={`absolute left-0 top-0 size-2 rounded-full ${i <= at ? "bg-accent" : "border border-t3 bg-surface"}`} /></div>
          <div className={`text-xs ${i <= at ? "text-t1" : "text-t3"}`}>{l.replace(/_/g, " ")}</div></li>))}</ol>
        {st?.blocked && <p className="mt-4 text-sm text-t2">Stopped: {st.blocked}</p>}</Card>
      <Card title="Transactions">{!st?.steps?.length ? <Empty t="None executed" /> : <Tbl head={["Step", "Status", "Transaction hash", "Block"]} right={[3]} rows={st.steps.map((s: any) => [s.step, <Status s={s.status} />, <span className="num text-xs break-all">{s.tx_hash ?? "—"}</span>, s.block ?? "—"])} />}</Card>
    </div>);
}

export function Audit({ snap, runId }: P) {
  return (
    <div className="space-y-4">
      <Card title="Decision log" right={<Visibility kind="shared" label="only hashes are anchored on-chain" />}>{!snap.audit?.length ? <Empty t="No entries yet" /> :
        <Tbl head={["#", "Kind", "Body hash", "Chain hash"]} rows={snap.audit.map((e: any) => [<span className="num text-t3">{e.index}</span>, e.kind.replace(/_/g, " "), <span className="num text-xs">{e.body_hash.slice(0, 18)}…</span>, <span className="num text-xs">{e.hash.slice(0, 18)}…</span>])} />}</Card>
      <Card title="Final report"><Act ghost label="Open JSON report" disabled={!runId} onClick={async () => { const r = await api.report(runId); const w = window.open(); w?.document.write(`<pre>${JSON.stringify(r, null, 2)}</pre>`); }} /></Card>
    </div>);
}

export function Privacy() {
  return (
    <div className="space-y-4">
      <Card title="What each tier can see"><ul className="space-y-4">
        <li className="flex gap-3"><span className="mt-1.5"><Dot kind="shared" /></span><div><div className="font-medium">Public</div><p className="text-t2">Category, zone, delivery window and approximate quantity. Used to discover partners.</p></div></li>
        <li className="flex gap-3"><span className="mt-1.5"><Dot kind="shared" /></span><div><div className="font-medium">Shared with permission</div><p className="text-t2">Buying-alone cost and approved cap. Seen only by the allocation engine, to compute savings.</p></div></li>
        <li className="flex gap-3"><span className="mt-1.5"><Dot kind="local" /></span><div><div className="font-medium">Private</div><p className="text-t2">Reservation prices, budgets, supplier strategy and raw datasets. These never leave the business and never go on-chain.</p></div></li></ul></Card>
      <Note>Limits of this demo: the businesses run in one process, so the boundary is an object boundary and not a network or cryptographic one. Repeated feasibility queries could leak information. There is no secure aggregation or multi-party computation.</Note>
    </div>);
}
