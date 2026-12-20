"""Run one guarded CPU research pretraining pass over recovery-v3 seed artifacts."""
from __future__ import annotations
import hashlib, json
from argparse import Namespace
from pathlib import Path
from train import train
from validate_english_manifest import validate_english_manifest
from data_isolation import EXPERIMENTAL_RUN_ROOT

ROOT = Path(__file__).resolve().parent
ARTIFACTS = ROOT / "training_artifacts" / "recovery-v3"
OUTPUT_ROOT = EXPERIMENTAL_RUN_ROOT / "recovery-v3"
OUTPUT = OUTPUT_ROOT / "loelm-seed-recovery-v3.pt"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest_check(path: Path, data: Path) -> dict:
    result = validate_english_manifest(path)
    metadata = json.loads((ARTIFACTS / "build_metadata.json").read_text(encoding="utf-8"))
    if digest(data) != metadata["artifacts"]["pretrain_train.txt"]["sha256"]:
        raise ValueError("Pretraining corpus hash differs from recovery-v3 build record.")
    if digest(ARTIFACTS / "pretrain_validation.txt") != metadata["artifacts"]["pretrain_validation.txt"]["sha256"]:
        raise ValueError("Validation corpus hash differs from recovery-v3 build record.")
    if digest(ROOT / "corpora" / "basic_english_seed.txt") != metadata["source_sha256"]:
        raise ValueError("Original approved seed source changed since recovery-v3 build.")
    return result


def main() -> None:
    manifest = ARTIFACTS / "source_manifest.csv"
    train_data = ARTIFACTS / "pretrain_train.txt"
    validation = ARTIFACTS / "pretrain_validation.txt"
    tokenizer = ARTIFACTS / "tokenizer-512.json"
    for path in (manifest, train_data, validation, tokenizer):
        if not path.is_file():
            raise FileNotFoundError(f"Required recovery-v3 artifact missing: {path}")
    if OUTPUT.exists():
        raise FileExistsError(f"Refusing to overwrite existing candidate checkpoint: {OUTPUT}")
    validate_english_manifest(manifest)
    manifest_check(manifest, train_data)
    args = Namespace(
        data=train_data, validation_data=validation, data_manifest=manifest,
        tokenizer=tokenizer, output=OUTPUT, init_checkpoint=None,
        steps=80, batch_size=2, sequence_length=128,
        embedding_dimension=64, attention_heads=4, layers=2,
        learning_rate=0.0003, weight_decay=0.01, warmup_steps=8,
        cosine_lr=True, min_lr_ratio=0.1, dropout=0.1,
        eval_interval=10, eval_batches=8, seed=3306, device="cpu",
    )
    meta = json.loads((ARTIFACTS / "build_metadata.json").read_text(encoding="utf-8"))
    train(args, manifest_validator=manifest_check, allowed_output_root=OUTPUT_ROOT,
          checkpoint_metadata={
              "experimental_only": True,
              "production_approval": False,
              "deployment_authorized": False,
              "training_scope": "English-only, first-party Basic English Seed research pretraining",
              "source_sha256": meta["source_sha256"],
              "source_manifest_sha256": digest(manifest),
              "validation_data_path": str(validation),
              "validation_data_sha256": digest(validation),
              "validation_scope": meta["validation_scope"],
              "attribution_required": "Adeloye Joshua Damilare",
          })
    print(json.dumps({"checkpoint": str(OUTPUT), "sha256": digest(OUTPUT)}, indent=2))

if __name__ == "__main__":
    main()
