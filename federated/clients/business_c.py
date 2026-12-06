from federated.clients.base import FederatedBusinessClient
def make_client(seed=1, **kw): return FederatedBusinessClient("freshbox", seed + 1 * 0 + 3, **kw)
