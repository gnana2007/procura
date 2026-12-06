"""Real Flower deployment of the same clients. Run (3 terminals + server) after `pip install flwr`:
  python -m federated.flower_app server
  python -m federated.flower_app client a|b|c
Or in one process:  python -m federated.flower_app simulate"""
import sys, numpy as np, flwr as fl
from federated.clients import business_a, business_b, business_c
from federated.models import delay_model as M
FACT = {"a": business_a.make_client, "b": business_b.make_client, "c": business_c.make_client}

class Client(fl.client.NumPyClient):
    def __init__(self, c): self.c = c
    def get_parameters(self, config): return [M.init_params()]
    def fit(self, params, config):
        p, n = self.c.fit(params[0], int(config.get("epochs", 5))); return [p], n, {}
    def evaluate(self, params, config):
        m = self.c.evaluate(params[0]); return float(m["log_loss"]), self.c.n_train, {"accuracy": m["accuracy"], "auc": m["auc"]}

def weighted(ms):
    tot = sum(n for n, _ in ms); return {k: sum(n * m[k] for n, m in ms) / tot for k in ("accuracy", "auc")}

def strategy():
    return fl.server.strategy.FedAvg(min_fit_clients=3, min_available_clients=3, evaluate_metrics_aggregation_fn=weighted,
                                     on_fit_config_fn=lambda r: {"epochs": 5}, initial_parameters=fl.common.ndarrays_to_parameters([M.init_params()]))

if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "server": fl.server.start_server(server_address="0.0.0.0:8080", config=fl.server.ServerConfig(num_rounds=10), strategy=strategy())
    elif mode == "client": fl.client.start_client(server_address="127.0.0.1:8080", client=Client(FACT[sys.argv[2]](1)).to_client())
    else: fl.simulation.start_simulation(client_fn=lambda cid: Client(list(FACT.values())[int(cid)](1)).to_client(), num_clients=3,
                                         config=fl.server.ServerConfig(num_rounds=10), strategy=strategy())
