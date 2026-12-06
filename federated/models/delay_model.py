"""Supplier delivery-delay risk: logistic regression in numpy. Chosen over an LLM because the task is
small tabular binary classification. Parameters are a flat ndarray -> trivially exchangeable via Flower."""
import numpy as np

FEATURES = ["distance_km", "order_qty", "supplier_past_delay_rate", "lead_time_days", "peak_season", "weather_risk", "supplier_load"]
# fixed PUBLIC scale constants (no client statistics are shared to standardise)
SCALE = np.array([500.0, 1000.0, 1.0, 14.0, 1.0, 1.0, 1.0])
D = len(FEATURES)

def sigmoid(z): return 1.0 / (1.0 + np.exp(-np.clip(z, -30, 30)))
def init_params(): return np.zeros(D + 1)
def predict_proba(p, X): return sigmoid((X / SCALE) @ p[:D] + p[D])

def train(p, X, y, epochs=20, lr=0.5, l2=1e-3):
    p = p.copy(); Xs = X / SCALE; n = len(y)
    for _ in range(epochs):
        err = sigmoid(Xs @ p[:D] + p[D]) - y
        p[:D] -= lr * (Xs.T @ err / n + l2 * p[:D]); p[D] -= lr * err.mean()
    return p

def auc(y, s):
    order = np.argsort(s); ranks = np.empty(len(s)); ranks[order] = np.arange(1, len(s) + 1)
    for v in np.unique(s):                      # average ranks for ties
        m = s == v
        if m.sum() > 1: ranks[m] = ranks[m].mean()
    pos = y == 1; n1, n0 = pos.sum(), (~pos).sum()
    return float((ranks[pos].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else float("nan")

def evaluate(p, X, y):
    pr = predict_proba(p, X)
    ll = -np.mean(y * np.log(pr + 1e-9) + (1 - y) * np.log(1 - pr + 1e-9))
    return dict(accuracy=float(((pr >= .5) == y).mean()), auc=auc(y, pr), log_loss=float(ll), n=int(len(y)))
