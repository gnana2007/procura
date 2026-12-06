from federated.clients.base import FederatedBusinessClient
def make_client(seed=1, **kw): return FederatedBusinessClient("urbancart", seed + 1 * 0 + 2, **kw)
