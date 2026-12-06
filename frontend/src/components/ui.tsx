import { Loader2 } from "lucide-react";
import type { ReactNode } from "react";

export const Card = ({ title, right, children, className = "" }: { title?: string; right?: ReactNode; children: ReactNode; className?: string }) => (
  <section className={`rounded-xl border border-line bg-surface p-5 ${className}`}>
    {(title || right) && <div className="mb-4 flex h-6 items-center justify-between"><h3 className="text-sm font-medium text-t2">{title}</h3>{right}</div>}
    {children}
  </section>);

/** Signature- hollow dot = stays on the business's own machine, filled dot = shared. Used the same way everywhere. */
export const Dot = ({ kind }: { kind: "local" | "shared" }) => (
  <span aria-hidden className={`inline-block size-2 shrink-0 rounded-full ${kind === "shared" ? "bg-accent" : "border border-t3"}`} />);
export const Visibility = ({ kind, label }: { kind: "local" | "shared"; label: string }) => (
  <span className="inline-flex items-center gap-2 text-xs text-t2"><Dot kind={kind} />{label}</span>);

export const Status = ({ s }: { s: string }) => {
  const tone = /^(ok|approved|confirmed|eligible|released|true)|: ok/.test(s) ? "bg-good" : /fail|reject|not_executed|blocked|false|mismatch/.test(s) ? "bg-bad" : "bg-t3";
  return <span className="inline-flex items-center gap-2 text-sm text-t2"><span aria-hidden className={`size-2 rounded-full ${tone}`} />{s}</span>;
};

export const Act = ({ label, busy, onClick, disabled, ghost, pressed }: { label: string; busy?: string; onClick: () => void; disabled?: boolean; ghost?: boolean; pressed?: boolean }) => (
  <button className={ghost ? "btn-ghost" : "btn"} aria-pressed={pressed} disabled={!!busy || disabled} onClick={onClick}>
    {busy === label && <Loader2 size={16} strokeWidth={1.5} className="animate-spin" />}{label}</button>);

export const Empty = ({ t }: { t: string }) => <p className="text-sm text-t3">{t}</p>;
export const Note = ({ children }: { children: ReactNode }) => <p className="border-l border-line pl-4 text-xs leading-5 text-t3">{children}</p>;
export const Stat = ({ label, value, meta, accent }: { label: string; value: ReactNode; meta?: string; accent?: boolean }) => (
  <div><div className="text-xs text-t3">{label}</div><div className={`num mt-2 text-2xl font-medium ${accent ? "text-accent" : ""}`}>{value}</div>{meta && <div className="mt-1 text-xs text-t3">{meta}</div>}</div>);
export const Bar1 = ({ pct }: { pct: number }) => (<div className="h-1 w-24 rounded-full bg-raised"><div className="h-1 rounded-full bg-t2" style={{ width: `${Math.max(0, Math.min(100, pct))}%` }} /></div>);
export const Tbl = ({ head, rows, right = [] as number[] }: { head: string[]; rows: ReactNode[][]; right?: number[] }) => (
  <table className="w-full"><thead><tr>{head.map((h, i) => <th key={h} className={`th ${right.includes(i) ? "text-right" : ""}`}>{h}</th>)}</tr></thead>
    <tbody>{rows.map((r, i) => <tr key={i} className="border-t border-line">{r.map((c, j) => <td key={j} className={`td ${right.includes(j) ? "num text-right" : ""}`}>{c}</td>)}</tr>)}</tbody></table>);
export const tick = { fill: "#70707a", fontSize: 11, fontFamily: "IBM Plex Mono, ui-monospace, monospace" };
export const tooltipStyle = { background: "#18181a", border: "1px solid rgba(236,236,238,0.08)", borderRadius: 8, fontSize: 12 };
