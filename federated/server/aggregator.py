import numpy as np
def fedavg(updates):
    """updates: list of (params ndarray, n_samples). Weighted by sample count (McMahan et al.)."""
    tot = sum(n for _, n in updates)
    return sum(p * (n / tot) for p, n in updates)
