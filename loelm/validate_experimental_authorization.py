"""Validate explicit experimental-only authorization for one pinned LoeLM document.

This is not a rights/licence validator and must never be used by the production
training entry point. It authorizes an isolated experiment only when the exact
pinned document bytes are supplied and the record continues to deny production
approval and deployment.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date
from pathlib import Path
from typing import Any

try:
    from .data_isolation import reject_evaluation_training_input
except ImportError:
    from data_isolation import reject_evaluation_training_input

SHA256_RE = re.compile(r"^[a-f0-9]{64}$")
COMMIT_RE = re.compile(r"^[a-f0-9]{40}$")
EXPERIMENT_SCOPE = "Experimental English-language training and testing only"
PINNED_DOCUMENT_ID = "basic-english-extension-main-3ce71ea"
PINNED_SOURCE_REVISION = "3ce71eadd56dc08f15743efdce06142d396dafcc"
PINNED_SOURCE_URL = (
    "https://github.com/Adeloyejoshual/loechat/blob/"
    f"{PINNED_SOURCE_REVISION}/loelm/corpora/basic_english_extension.txt"
)
PINNED_SHA256 = "02e5bfe2c28a08a5805436258bdca4eb51c21f132b031fc601a17a196c65d377"
PINNED_BYTE_SIZE = 7292


def validate_experimental_authorization(record_path: Path, data_path: Path) -> dict[str, Any]:
    """Check explicit experimental scope and exact data integrity; make no legal claim."""
    if not record_path.is_file():
        raise FileNotFoundError(f"Experimental authorization record not found: {record_path}")
    if not data_path.is_file():
        raise FileNotFoundError(f"Experimental input text not found: {data_path}")
    if data_path.suffix.lower() != ".txt":
        raise ValueError("Experimental input must be the pinned .txt document, not a manifest or checkpoint.")
    reject_evaluation_training_input(data_path, "experimental training corpus")

    try:
        record = json.loads(record_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Invalid experimental authorization JSON: {error}") from error

    authorization = record.get("experimental_authorization", {})
    document = record.get("document", {})
    if record.get("project") != "LoeLM v2":
        raise ValueError("Experimental authorization is not for LoeLM v2.")
    if record.get("purpose") != EXPERIMENT_SCOPE:
        raise ValueError("Authorization purpose must be experimental English-language training and testing only.")
    if authorization.get("authorized") is not True:
        raise ValueError("No explicit experimental training authorization is recorded.")
    if authorization.get("scope") != EXPERIMENT_SCOPE:
        raise ValueError("Authorization scope does not match the experimental-only scope.")
    try:
        date.fromisoformat(authorization.get("authorization_date", ""))
    except (TypeError, ValueError) as error:
        raise ValueError("Authorization date must be a valid ISO date.") from error

    if record.get("rights_review_status") != "unresolved":
        raise ValueError("Experimental authorization must not alter unresolved rights-review status.")
    if record.get("license") != "not established":
        raise ValueError("This experimental record must not claim a cleared licence.")
    if record.get("permitted_use") != (
        "not established; experimental authorization is recorded separately and is not a legal rights determination"
    ):
        raise ValueError("Experimental authorization must remain separate from legal permitted-use status.")
    if record.get("production_approval") is not False:
        raise ValueError("Production approval must remain explicitly false.")
    if record.get("deployment_authorized") is not False:
        raise ValueError("Deployment authorization must remain explicitly false.")

    expected_hash = document.get("sha256", "")
    revision = document.get("source_revision", "")
    if document.get("document_id") != PINNED_DOCUMENT_ID:
        raise ValueError("Experimental authorization is not for the pinned document ID.")
    if document.get("source_url") != PINNED_SOURCE_URL:
        raise ValueError("Experimental authorization is not for the pinned GitHub source URL.")
    if revision != PINNED_SOURCE_REVISION or not COMMIT_RE.fullmatch(revision):
        raise ValueError("Experimental authorization is not for the fixed pinned source revision.")
    if expected_hash != PINNED_SHA256 or not SHA256_RE.fullmatch(expected_hash):
        raise ValueError("Experimental authorization is not for the fixed pinned document SHA-256.")
    if document.get("size_bytes") != PINNED_BYTE_SIZE:
        raise ValueError("Experimental authorization does not record the fixed pinned document size.")
    if document.get("language") != "en":
        raise ValueError("The pinned experimental document must be English.")
    data_bytes = data_path.read_bytes()
    if len(data_bytes) != PINNED_BYTE_SIZE:
        raise ValueError(f"Pinned experimental document must be exactly {PINNED_BYTE_SIZE} bytes.")
    actual_hash = hashlib.sha256(data_bytes).hexdigest()
    if actual_hash != PINNED_SHA256:
        raise ValueError(
            f"Experimental input SHA-256 mismatch: expected {PINNED_SHA256}, got {actual_hash}."
        )

    return {
        "authorization_record": str(record_path),
        "document_id": document.get("document_id"),
        "source_revision": revision,
        "data_path": str(data_path),
        "data_sha256": actual_hash,
        "authorization_scope": authorization["scope"],
        "rights_review_status": record["rights_review_status"],
        "production_approval": False,
        "deployment_authorized": False,
        "legal_clearance_assessed": False,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization", type=Path,
                        default=Path("loelm/experimental_training_authorization.json"))
    parser.add_argument("--data", type=Path, required=True,
                        help="Local UTF-8 text bytes matching the pinned document SHA-256.")
    args = parser.parse_args()
    try:
        print(json.dumps(validate_experimental_authorization(args.authorization, args.data), indent=2))
    except (OSError, UnicodeError, ValueError) as error:
        raise SystemExit(f"Experimental authorization validation failed: {error}") from error


if __name__ == "__main__":
    main()
