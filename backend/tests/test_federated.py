import numpy as np
from federated.training.run_federated import run
def test_fl_runs_and_nothing_raw_leaves():
    r = run(rounds=8)
    assert r["n_clients"] == 3 and r["privacy"]["raw_records_sent_to_server"] == 0
    assert r["privacy"]["parameter_bytes_sent_to_server"] < r["privacy"]["raw_dataset_bytes_kept_local"]
    assert len(r["global_params"]) == 8
def test_no_public_attribute_exposes_raw_data():
    from federated.clients import business_a
    c = business_a.make_client(1)
    assert not [k for k, v in vars(c).items() if isinstance(v, np.ndarray) and len(v) == c.n_train and v.ndim > 0 and not k.startswith("_")]
