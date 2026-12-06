"""In-process federated experiment using the SAME client objects as the Flower app (federated/flower_app.py).
The server only ever receives parameter arrays; we log bytes exchanged vs bytes of raw data that stayed local.
Reports local-only vs federated metrics and (benchmark only) a pooled-data upper bound."""
import json, sys, numpy as np
from federated.clients import business_a, business_b, business_c
from federated.models import delay_model as M
from federated.server.aggregator import fedavg

def run(rounds=10, epochs=5, seed=1, dp=False):
    kw = dict(dp_clip=1.0, dp_noise=0.05) if dp else {}
    clients = [business_a.make_client(seed, **kw), business_b.make_client(seed, **kw), business_c.make_client(seed, **kw)]
    g, history, bytes_up = M.init_params(), [], 0
    for r in range(1, rounds + 1):
        ups = []
        for c in clients:
            p, n = c.fit(g, epochs); ups.append((p, n)); bytes_up += p.nbytes   # only this array leaves the client
        g = fedavg(ups)
        history.append(dict(round=r, clients=[c.name for c in clients],
                            global_metrics={c.name: c.evaluate(g) for c in clients}))
    local = {c.name: c.evaluate(c.local_only(rounds, epochs)) for c in clients}
    glob = {c.name: c.evaluate(g) for c in clients}
    parts = [c._pooled_for_benchmark_only() for c in clients]
    Xp, yp = np.vstack([p[0] for p in parts]), np.concatenate([p[1] for p in parts])
    pooled_p = M.init_params()
    for _ in range(rounds): pooled_p = M.train(pooled_p, Xp, yp, epochs=epochs)
    pooled = {c.name: c.evaluate(pooled_p) for c in clients}
    raw_bytes = sum(p[0].nbytes + p[1].nbytes for p in parts)
    mean = lambda d, k: float(np.mean([v[k] for v in d.values()]))
    return dict(experiment="SYNTHETIC data, 3 simulated clients", dp_simulated=dp, rounds=rounds, epochs_per_round=epochs,
        n_clients=3, local_only=local, federated=glob, pooled_upper_bound_benchmark_only=pooled, history=history,
        summary=dict(mean_auc_local=mean(local, "auc"), mean_auc_federated=mean(glob, "auc"), mean_auc_pooled=mean(pooled, "auc"),
                     mean_acc_local=mean(local, "accuracy"), mean_acc_federated=mean(glob, "accuracy"),
                     mean_logloss_local=mean(local, "log_loss"), mean_logloss_federated=mean(glob, "log_loss")),
        privacy=dict(raw_dataset_bytes_kept_local=int(raw_bytes), parameter_bytes_sent_to_server=int(bytes_up),
                     raw_records_sent_to_server=0, secure_aggregation=False,
                     note="Updates are plain parameter vectors. Secure aggregation NOT implemented; DP (if enabled) is simulated clip+noise without epsilon accounting."),
        global_params=g.tolist())

if __name__ == "__main__":
    out = run(dp="--dp" in sys.argv); print(json.dumps(out["summary"], indent=1)); print(json.dumps(out["privacy"], indent=1))

def run_multi_seed(seeds=range(1, 11), rounds=30, epochs=5, dp=False):
    """Repeat the whole experiment over seeds so the local-vs-federated comparison is not a single lucky draw."""
    rs = [run(rounds, epochs, s, dp)["summary"] for s in seeds]
    agg = {k: dict(mean=float(np.mean([r[k] for r in rs])), std=float(np.std([r[k] for r in rs]))) for k in rs[0]}
    wins = int(sum(r["mean_auc_federated"] > r["mean_auc_local"] for r in rs))
    return dict(seeds=len(rs), rounds=rounds, aggregate=agg, federated_beats_local_auc_in=f"{wins}/{len(rs)} seeds")
