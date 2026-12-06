"""SYNTHETIC per-business delivery datasets (non-IID on purpose). Not real-world data."""
import numpy as np
from federated.models.delay_model import SCALE
TRUE_W = np.array([1.2, 0.8, 2.6, -1.4, 0.9, 1.5, 1.1]); BASE = -2.2

PROFILES = {  # each business sees a different slice of the world and has a different amount of data
 "greenpack": dict(n=140, dist=(300, 120), qty=(300, 90), delay=(.25, .10), lead=(7, 2), peak=.3, weather=(.35, .15), load=(.5, .2), shift=0.0),
 "urbancart": dict(n=90,  dist=(60, 30),   qty=(600, 200), delay=(.15, .08), lead=(4, 1.5), peak=.6, weather=(.2, .1),  load=(.6, .2), shift=-0.3),
 "freshbox":  dict(n=70,  dist=(180, 90),  qty=(150, 60), delay=(.35, .12), lead=(3, 1), peak=.4, weather=(.45, .2), load=(.4, .2), shift=0.4),
}

TEST_N = 400   # large held-out set per business so metrics are not dominated by noise

def make_dataset(name: str, seed: int):
    c = PROFILES[name]; r = np.random.default_rng(seed); n = c["n"] + TEST_N
    g = lambda ms: np.clip(r.normal(*ms, n), 0, None)
    X = np.column_stack([g(c["dist"]), g(c["qty"]), np.clip(g(c["delay"]), 0, 1), np.clip(g(c["lead"]), 1, None),
                         (r.random(n) < c["peak"]).astype(float), np.clip(g(c["weather"]), 0, 1), np.clip(g(c["load"]), 0, 1)])
    p = 1 / (1 + np.exp(-((X / SCALE) @ TRUE_W + BASE + c["shift"])))
    y = (r.random(n) < p).astype(float)
    k = c["n"]
    return (X[:k], y[:k]), (X[k:], y[k:])
