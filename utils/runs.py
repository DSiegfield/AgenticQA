from datetime import datetime
from pathlib import Path

from state import QAState

RUNS_DIR = Path("data/runs")

def save_run(state: QAState) -> Path:
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    report = state.report
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    status = report.final_status if report else "UNKNOWN"
    filename = RUNS_DIR / f"run_{timestamp}_{status}.json"
    filename.write_text(state.model_dump_json(indent=2), encoding="utf-8")
    return filename

def load_run(filepath: Path) -> QAState:
    return QAState.model_validate_json(Path(filepath).read_text(encoding="utf-8"))