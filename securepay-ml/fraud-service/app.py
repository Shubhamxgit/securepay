"""Local entry point for the repository's canonical FastAPI service."""
import importlib.util
from pathlib import Path

source = Path(__file__).resolve().parents[2] / "fraud-service" / "app.py"
spec = importlib.util.spec_from_file_location("securepay_risk_api", source)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
app = module.app
