"""V1 pretraining trust boundary: consume the exact bytes bound to a trusted report."""
import hashlib
import json
import re
from pathlib import Path

from data_isolation import reject_evaluation_training_input, reject_experimental_training_input

REPORT_SCHEMA = 4
POLICY = "permission-register-approved-english-v1"


def verified_splits(paths: dict[str, Path], expected_report_sha256: str | None) -> dict[str, bytes]:
    for role, path in paths.items():
        if role not in {"train", "validation"} or path.resolve().name != f"{role}.txt" or path.name != f"{role}.txt":
            raise ValueError(f"Expected prepared {role}.txt, not raw acquisition data: {path}")
        reject_evaluation_training_input(path, role)
        reject_experimental_training_input(path, role)
    dirs = {p.resolve().parent for p in paths.values()}
    if len(dirs) != 1:
        raise ValueError("Splits must come from the same preparation output.")
    pin = (expected_report_sha256 or "").strip().lower()
    if not re.fullmatch(r"[0-9a-f]{64}", pin):
        raise ValueError("An independently trusted 64-hex preparation report SHA-256 is required.")
    report_path = dirs.pop() / "dataset_report.json"
    if not report_path.is_file():
        raise ValueError("Missing preparation report.")
    raw = report_path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError("Preparation report SHA-256 mismatch.")
    report = json.loads(raw)
    if not (isinstance(report, dict) and report.get("schema_version") == REPORT_SCHEMA
            and isinstance(report.get("manifest_sha256"), str)
            and re.fullmatch(r"[0-9a-f]{64}", report["manifest_sha256"])
            and isinstance(report.get("permission_register_sha256"), str)
            and re.fullmatch(r"[0-9a-f]{64}", report["permission_register_sha256"])
            and report.get("pipeline") == "LoeLM-V1-dataset" and report.get("rights_policy") == POLICY
            and report.get("leakage_check") == "passed" and isinstance(report.get("splits"), dict)):
        raise ValueError("Not a verified V1 preparation report. Re-run dataset preparation.")
    result = {}
    for role, path in paths.items():
        stat = report["splits"].get(role)
        data = path.read_bytes()
        if not (isinstance(stat, dict) and data and stat.get("bytes") == len(data)
                and stat.get("sha256") == hashlib.sha256(data).hexdigest()):
            raise ValueError(f"Empty or mismatched {role} split in preparation output.")
        result[role] = data
    return result
