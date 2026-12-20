"""Opt-in, isolated trainer for explicitly authorized experimental-only sources.

This path writes only beneath loelm/experimental_runs/ and marks every output
checkpoint as experimental-only. It does not change or call the production
rights-cleared manifest validator, candidate manifest, or serving checkpoint.
"""
from __future__ import annotations

from pathlib import Path

try:
    from .experimental_run_guard import validate_experimental_run_options
    from .train import parse_args, train
    from .validate_experimental_authorization import validate_experimental_authorization
except ImportError:
    from experimental_run_guard import validate_experimental_run_options
    from train import parse_args, train
    from validate_experimental_authorization import validate_experimental_authorization

RUN_ROOT = Path("loelm/experimental_runs")
AUTHORIZATION_RECORD = Path("loelm/experimental_training_authorization.json")


def main() -> None:
    args = parse_args(
        default_output=RUN_ROOT / "basic-english-extension-candidate.pt",
        default_manifest=AUTHORIZATION_RECORD,
        manifest_help="Explicit experimental-only authorization JSON; never a production rights manifest.",
    )
    try:
        validate_experimental_run_options(
            init_checkpoint=args.init_checkpoint,
            validation_data=args.validation_data,
            tokenizer=args.tokenizer,
        )
    except ValueError as error:
        raise SystemExit(str(error)) from error
    try:
        output = train(
            args,
            manifest_validator=validate_experimental_authorization,
            allowed_output_root=RUN_ROOT,
            checkpoint_metadata={
                "experimental_only": True,
                "training_scope": "experimental English-language training and testing only",
                "production_approval": False,
                "deployment_authorized": False,
                "rights_review_status": "unresolved",
            },
        )
    except (FileNotFoundError, FileExistsError, ValueError, RuntimeError) as error:
        raise SystemExit(f"LoeLM experimental training error: {error}") from error
    print(f"Experimental-only output saved to {output}; it is not approved for production or deployment.")


if __name__ == "__main__":
    main()
