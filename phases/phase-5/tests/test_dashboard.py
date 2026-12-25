from pathlib import Path
import pandas as pd
from streamlit.testing.v1 import AppTest
from agentbench.dashboard_data import weighted

def test_app_loads():
    app = AppTest.from_file(str(Path(__file__).parents[1]/"app/dashboard.py")).run(timeout=60)
    assert not app.exception

def test_weighting():
    t = pd.DataFrame({"success_rate": [1, .5], "mean_latency_s": [2, 1],
                      "output_tokens": [1, 1]}, index=["a", "b"])
    assert weighted(t, {"success": 1}).index[0] == "a"
    assert weighted(t, {"latency": 1}).index[0] == "b"
    assert weighted(t, {"success": 0}) is None
