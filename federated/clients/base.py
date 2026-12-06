import hashlib, numpy as np
from federated.models import delay_model as M
from federated.training.synthetic_data import make_dataset

class FederatedBusinessClient:
    """Holds its dataset privately. The ONLY outward methods are fit(global_params)->params and evaluate(params)->metrics."""
    def __init__(self, name, seed, dp_clip=None, dp_noise=0.0):
        (self.__Xtr, self.__ytr), (self.__Xte, self.__yte) = make_dataset(name, seed)
        self.name, self.dp_clip, self.dp_noise = name, dp_clip, dp_noise
        self.n_train = len(self.__ytr); self._rng = np.random.default_rng(seed + 999)
        self.data_fingerprint = hashlib.sha256(self.__Xtr.tobytes()).hexdigest()[:16]   # local-only evidence
    def fit(self, global_params, epochs=5):
        new = M.train(global_params, self.__Xtr, self.__ytr, epochs=epochs)
        delta = new - global_params
        if self.dp_clip:                            # SIMULATED DP: clip + Gaussian noise, no formal epsilon accounting
            delta = delta * min(1.0, self.dp_clip / (np.linalg.norm(delta) + 1e-12))
            delta = delta + self._rng.normal(0, self.dp_noise * self.dp_clip, delta.shape)
        return global_params + delta, self.n_train
    def evaluate(self, params): return M.evaluate(params, self.__Xte, self.__yte)
    def local_only(self, rounds, epochs=5):
        p = M.init_params()
        for _ in range(rounds): p = M.train(p, self.__Xtr, self.__ytr, epochs=epochs)
        return p
    def _pooled_for_benchmark_only(self): return self.__Xtr, self.__ytr, self.__Xte, self.__yte
