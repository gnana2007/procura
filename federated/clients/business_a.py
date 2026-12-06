from federated.clients.base import FederatedBusinessClient
def make_client(seed=1, **kw): return FederatedBusinessClient("greenpack", seed + 1 * 0 + 1, **kw)
