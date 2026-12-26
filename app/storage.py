import os
from pathlib import Path


def get_evidence_root() -> Path:
    """
    Return the configured evidence directory.

    Development default: project_root/demo_data
    Standalone app: configured through
    AI_INVESTIGATION_EVIDENCE_DIR.
    """
    configured = os.environ.get("AI_INVESTIGATION_EVIDENCE_DIR")

    if configured:
        evidence_root = Path(configured).expanduser()
    else:
        evidence_root = Path(__file__).resolve().parents[1] / "demo_data"

    evidence_root = evidence_root.resolve()
    evidence_root.mkdir(parents=True, exist_ok=True)

    return evidence_root
