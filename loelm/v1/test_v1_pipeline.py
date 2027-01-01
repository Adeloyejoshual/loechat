"""Automated CPU smoke tests for the unified LoeLM V1 pipeline."""
from __future__ import annotations

import csv
from functools import partial
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path

import torch

LOELM_ROOT = Path(__file__).resolve().parent.parent
if str(LOELM_ROOT) not in sys.path:
    sys.path.insert(0, str(LOELM_ROOT))

from bpe_tokenizer import LoeLMBPETokenizer, train_bpe_tokenizer
from conversation_format import format_assistant_prompt
from model import LoeLM
from tokenizer import tokenizer_from_checkpoint
from v1.config import (
    LOELM_V1_MODEL_CONFIG,
    PROTECTED_CHECKPOINTS,
    LoeLMV1Config,
    assert_not_protected_checkpoint,
    is_excluded_source,
)
from v1.finetune_v1 import finetune_v1
from v1.prepare_dataset_v1 import assign_split, build_dataset, is_low_quality_document
from v1.prepare_sft_dataset_v1 import build_sft_dataset, record_content_sha256
from v1.train_v1 import get_lr, train


def _sample_english_corpus(repeats: int = 8) -> str:
    paragraphs = [
        "Language models learn statistical patterns from clean English text. Good training data keeps sentences clear, grammatical, and varied.",
        "When a user asks a simple question, a helpful assistant responds politely, directly, and honestly without inventing unsupported facts.",
        "Conversation memory allows a model to follow earlier turns in a chat. Keeping the latest context window intact helps produce coherent replies.",
        "Document deduplication prevents repeated text from skewing validation metrics. Splitting before tokenizer fitting keeps evaluation fair.",
    ]
    return "\n\n".join(paragraphs * repeats)


REGISTER_FIELDS = ("review_ref", "dataset_name", "source_url", "source_revision", "file_name",
                   "document_id", "content_sha256", "licence_basis", "evidence_location",
                   "human_verification_status", "reviewed_by", "reviewed_on")


def _write_register(path, entries):
    """Write a synthetic human permission register for fixture documents."""
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=REGISTER_FIELDS)
        writer.writeheader()
        for index, entry in enumerate(entries, start=1):
            writer.writerow(dict(
                review_ref=entry.get("review_ref", f"review:fixtures/R-{index:04d}"),
                dataset_name=entry["dataset_name"],
                source_url=entry["source_url"],
                source_revision=entry.get("source_revision", "fixture-revision"),
                file_name=entry["file_name"],
                document_id=entry["document_id"],
                content_sha256=entry["content_sha256"],
                licence_basis=entry.get("licence_basis", "First-party fixture text written for this test"),
                evidence_location=entry.get("evidence_location", "loelm/v1/test_v1_pipeline.py"),
                human_verification_status=entry.get("human_verification_status", "approved"),
                reviewed_by=entry.get("reviewed_by", "Fixture Reviewer"),
                reviewed_on=entry.get("reviewed_on", "2026-01-15"),
            ))
    return path


def _prepared_fixture(root):
    # Exercise the real preparation gate; never grant a smoke-test exemption.
    manifest = root / "fixture.csv"
    fields = ("dataset_name", "file_name", "document_id", "source_url", "language_code",
              "rights_review_status", "content_sha256")
    entries = []
    with manifest.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        for role in ("train", "validation"):
            key = next(str(i) for i in range(500) if assign_split(str(i)) == role)
            data = "\n\n".join(f"{role} fixture {i}. {p}" for i, p in enumerate(_sample_english_corpus().split("\n\n"))).encode()
            path = root / f"{role}-source.txt"
            path.write_bytes(data)
            digest = hashlib.sha256(data).hexdigest()
            writer.writerow(dict(dataset_name="fixture", file_name=path.name, document_id=key,
                                 source_url="https://example.org", language_code="en", rights_review_status="approved",
                                 content_sha256=digest))
            entries.append(dict(dataset_name="fixture", file_name=path.name, document_id=key,
                                source_url="https://example.org", content_sha256=digest))
    register = _write_register(root / "permission_register.csv", entries)
    out = root / "prepared"
    build_dataset(manifest_path=manifest, payload_dir=root, output_dir=out, permission_register_path=register)
    pin = hashlib.sha256((out / "dataset_report.json").read_bytes()).hexdigest()
    return out / "train.txt", out / "validation.txt", partial(train, expected_report_sha256=pin)


class TestLoeLMV1Pipeline(unittest.TestCase):
    def test_v1_model_config_is_approx_10m_params(self) -> None:
        model = LoeLM(LOELM_V1_MODEL_CONFIG)
        params = sum(p.numel() for p in model.parameters())
        self.assertGreaterEqual(params, 9_000_000)
        self.assertLessEqual(params, 12_000_000)
        self.assertEqual(LOELM_V1_MODEL_CONFIG.vocab_size, 8192)
        self.assertEqual(LOELM_V1_MODEL_CONFIG.max_sequence_length, 512)

    def test_protected_checkpoint_guard_blocks_legacy_backups(self) -> None:
        for protected in PROTECTED_CHECKPOINTS:
            with self.assertRaises(ValueError):
                assert_not_protected_checkpoint(protected)

    def test_excluded_source_guard_blocks_taskmaster(self) -> None:
        self.assertIsNotNone(is_excluded_source("google-taskmaster natural_dialogue"))
        self.assertIsNotNone(is_excluded_source("MultiWOZ dialogue"))
        self.assertIsNone(is_excluded_source("18f-plain-language-guide"))

    def test_lr_schedule_warmup_and_cosine_decay(self) -> None:
        self.assertAlmostEqual(get_lr(0, 100, 1e-3, 10, 0.1), 1e-4)
        self.assertAlmostEqual(get_lr(9, 100, 1e-3, 10, 0.1), 1e-3)
        self.assertAlmostEqual(get_lr(100, 100, 1e-3, 10, 0.1), 1e-4)

    def test_low_quality_filter(self) -> None:
        self.assertIsNotNone(is_low_quality_document("too short"))
        self.assertIsNotNone(is_low_quality_document("\ufffd" * 100))
        self.assertIsNotNone(is_low_quality_document("word " * 100))
        self.assertIsNone(
            is_low_quality_document(
                "This is a clean, readable English paragraph containing enough distinct words "
                "and proper punctuation to pass the basic LoeLM V1 quality filter."
            )
        )

    def test_dataset_pipeline_excludes_taskmaster_dedups_and_prevents_leakage(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload_dir = root / "payloads"
            payload_dir.mkdir()
            out_dir = root / "out"

            good_text = "\n\n".join([
                f"Clean English document number {i} explains how clear writing, careful reasoning, "
                "and honest answers help people understand everyday questions."
                for i in range(1, 25)
            ] + [
                # Exact duplicate of document 1 to verify deduplication.
                "Clean English document number 1 explains how clear writing, careful reasoning, "
                "and honest answers help people understand everyday questions."
            ])
            good_file = payload_dir / "clean_english.txt"
            good_file.write_text(good_text, encoding="utf-8")
            good_sha = hashlib.sha256(good_file.read_bytes()).hexdigest()

            tm_file = payload_dir / "google_taskmaster_natural_dialogue.txt"
            tm_file.write_text("User: Book me a pizza.\nAssistant: Sure, ordering now." * 10, encoding="utf-8")
            tm_sha = hashlib.sha256(tm_file.read_bytes()).hexdigest()

            manifest = root / "manifest.csv"
            with manifest.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(
                    f,
                    fieldnames=[
                        "dataset_name", "file_name", "language_code",
                        "rights_review_status", "content_sha256", "source_url",
                    ],
                )
                w.writeheader()
                w.writerow({
                    "dataset_name": "clean-english-test",
                    "file_name": "clean_english.txt",
                    "language_code": "en",
                    "rights_review_status": "approved",
                    "content_sha256": good_sha,
                    "source_url": "https://example.org/clean",
                })
                w.writerow({
                    "dataset_name": "google-taskmaster",
                    "file_name": "google_taskmaster_natural_dialogue.txt",
                    "language_code": "en",
                    "rights_review_status": "approved",
                    "content_sha256": tm_sha,
                    "source_url": "https://github.com/google-research-datasets/Taskmaster",
                })

            register = _write_register(root / "permission_register.csv", [dict(
                dataset_name="clean-english-test", file_name="clean_english.txt",
                document_id="clean-english-test:clean_english.txt",
                source_url="https://example.org/clean", content_sha256=good_sha)])
            report = build_dataset(
                manifest_path=manifest,
                payload_dir=payload_dir,
                output_dir=out_dir,
                permission_register_path=register,
            )
            self.assertEqual(report["leakage_check"], "passed")
            self.assertEqual(len(report["excluded_sources_skipped"]), 1)
            self.assertEqual(report["rejected_reasons"].get("duplicate_document"), 1)
            total_docs = sum(s["documents"] for s in report["splits"].values())
            self.assertEqual(total_docs, 24)
            # Every paragraph from the single source file must stay in the exact same split.
            non_empty_splits = [name for name, s in report["splits"].items() if s["documents"] > 0]
            self.assertEqual(len(non_empty_splits), 1)
            self.assertEqual(report["splits"][non_empty_splits[0]]["source_documents"], 1)

    def test_tokenizer_train_save_resume_and_generate_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            train_txt, val_txt, run_training = _prepared_fixture(root)
            tok_path = root / "tokenizer.json"
            ckpt_dir = root / "ckpts"


            report = train_bpe_tokenizer(train_txt, tok_path, vocab_size=512, min_frequency=2)
            tok = LoeLMBPETokenizer.from_file(tok_path)
            self.assertEqual(report["vocab_size"], tok.vocab_size)
            self.assertIsNotNone(tok.user_token_id)
            self.assertIsNotNone(tok.assistant_token_id)

            prompt = format_assistant_prompt("Hello! How are you?")
            ids = tok.encode(prompt, add_bos=True, add_eos=True)
            self.assertEqual(tok.decode(ids), prompt)

            # First 2 steps on CPU.
            cfg1 = LoeLMV1Config(
                vocab_size=tok.vocab_size,
                max_sequence_length=32,
                embedding_dimension=32,
                attention_heads=4,
                transformer_layers=2,
                dropout=0.0,
                micro_batch_size=2,
                gradient_accumulation_steps=2,
                max_steps=2,
                warmup_steps=1,
                eval_interval=2,
                eval_batches=2,
                save_interval=2,
                log_interval=1,
                precision="fp32",
                seed=7,
            )
            res1 = run_training(
                train_text=train_txt,
                val_text=val_txt,
                tokenizer_path=tok_path,
                checkpoint_dir=ckpt_dir,
                cfg=cfg1,
                device_name="cpu",
            )
            self.assertEqual(res1["final_step"], 2)
            self.assertTrue(Path(res1["latest_checkpoint"]).is_file())
            self.assertTrue(Path(res1["best_checkpoint"]).is_file())

            # Resume from step 2 -> step 4.
            cfg2 = LoeLMV1Config(
                vocab_size=tok.vocab_size,
                max_sequence_length=32,
                embedding_dimension=32,
                attention_heads=4,
                transformer_layers=2,
                dropout=0.0,
                micro_batch_size=2,
                gradient_accumulation_steps=2,
                max_steps=4,
                warmup_steps=1,
                eval_interval=2,
                eval_batches=2,
                save_interval=2,
                log_interval=1,
                precision="fp32",
                seed=7,
            )
            resume_args = dict(
                train_text=train_txt,
                val_text=val_txt,
                tokenizer_path=tok_path,
                checkpoint_dir=ckpt_dir,
                cfg=cfg2,
                device_name="cpu",
                resume_path=Path(res1["latest_checkpoint"]),
            )
            with self.assertRaisesRegex(ValueError, "SHA-256 mismatch"):
                run_training(**resume_args, expected_resume_sha256="0" * 64)
            pin = hashlib.sha256(resume_args["resume_path"].read_bytes()).hexdigest()
            res2 = run_training(**resume_args, expected_resume_sha256=pin)
            self.assertEqual(res2["start_step"], 2)
            self.assertEqual(res2["final_step"], 4)

            # Verify metrics log recorded both phases and generation runs cleanly.
            lines = Path(res2["metrics_log"]).read_text(encoding="utf-8").strip().splitlines()
            steps = {json.loads(line)["step"] for line in lines}
            self.assertIn(4, steps)

            model = LoeLM.from_checkpoint(res2["latest_checkpoint"], map_location="cpu")
            model.eval()
            in_ids = torch.tensor([tok.encode(prompt, add_bos=True)], dtype=torch.long)
            with torch.inference_mode():
                out = model.generate(in_ids, max_new_tokens=10, temperature=0.8, top_k=10,
                                     eos_token_id=tok.eos_token_id)
            generated = tok.decode(out[0, in_ids.shape[1]:].tolist())
            self.assertIsInstance(generated, str)

    def test_strict_provenance_rejects_missing_invalid_mismatched_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            payload_dir = root / "payloads"
            payload_dir.mkdir()
            p = payload_dir / "doc.txt"
            p.write_text("A clean English paragraph with enough words to pass the quality filter easily.", encoding="utf-8")
            good_sha = hashlib.sha256(p.read_bytes()).hexdigest()

            manifest = root / "manifest.csv"
            fields = ["dataset_name", "file_name", "language_code", "rights_review_status", "content_sha256", "source_url"]
            rows = [
                {"dataset_name": "", "file_name": "doc.txt", "language_code": "en", "rights_review_status": "approved", "content_sha256": good_sha, "source_url": "https://example.org"},
                {"dataset_name": "ok", "file_name": "doc.txt", "language_code": "en", "rights_review_status": "approved", "content_sha256": good_sha, "source_url": ""},
                {"dataset_name": "ok", "file_name": "doc.txt", "language_code": "en", "rights_review_status": "pending", "content_sha256": good_sha, "source_url": "https://example.org"},
                {"dataset_name": "ok", "file_name": "doc.txt", "language_code": "fr", "rights_review_status": "approved", "content_sha256": good_sha, "source_url": "https://example.org"},
                {"dataset_name": "ok", "file_name": "doc.txt", "language_code": "en", "rights_review_status": "approved", "content_sha256": "", "source_url": "https://example.org"},
                {"dataset_name": "ok", "file_name": "doc.txt", "language_code": "en", "rights_review_status": "approved", "content_sha256": "not-a-hash", "source_url": "https://example.org"},
                {"dataset_name": "ok", "file_name": "doc.txt", "language_code": "en", "rights_review_status": "approved", "content_sha256": "0" * 64, "source_url": "https://example.org"},
            ]
            with manifest.open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=fields)
                w.writeheader()
                w.writerows(rows)

            register = _write_register(root / "permission_register.csv", [])
            report = build_dataset(manifest_path=manifest, payload_dir=payload_dir, output_dir=root / "out",
                                   permission_register_path=register)
            rej = report["rejected_reasons"]
            self.assertEqual(rej.get("missing_source_identity"), 1)
            self.assertEqual(rej.get("missing_source_provenance"), 1)
            self.assertEqual(rej.get("rights_not_approved:pending"), 1)
            self.assertEqual(rej.get("non_english:fr"), 1)
            self.assertEqual(rej.get("missing_sha256"), 1)
            self.assertEqual(rej.get("invalid_sha256_format"), 1)
            self.assertEqual(rej.get("sha256_mismatch"), 1)
            self.assertEqual(sum(s["documents"] for s in report["splits"].values()), 0)

    def test_sft_dataset_prep_and_end_to_end_pretrain_sft_inference_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            train_txt, val_txt, run_training = _prepared_fixture(root)
            tok_path = root / "tok.json"
            pt_dir = root / "pt"
            sft_data_dir = root / "sft_data"
            sft_ckpt_dir = root / "sft_ckpts"
            eval_dir = root / "eval"
            eval_dir.mkdir()
            (eval_dir / "conv.jsonl").write_text(json.dumps({"prompt": "Contaminated eval prompt"}) + "\n", encoding="utf-8")

            train_bpe_tokenizer(train_txt, tok_path, vocab_size=512, min_frequency=2)
            tok = LoeLMBPETokenizer.from_file(tok_path)

            raw_sft = root / "raw_sft.jsonl"
            records = [
                {"document_id": "c1", "conversation_id": "c1", "source": "first-party", "rights_review_status": "approved", "prompt": "Hello!", "response": "Hi there! How can I help you?"},
                {"document_id": "c2", "conversation_id": "c2", "source": "first-party", "rights_review_status": "approved", "messages": [{"role": "user", "content": "What is 2+2?"}, {"role": "assistant", "content": "It is 4."}, {"role": "user", "content": "Thanks!"}, {"role": "assistant", "content": "You are welcome."}]},
                {"document_id": "c1", "conversation_id": "c1", "source": "first-party", "rights_review_status": "approved", "prompt": "Hello!", "response": "Hi there! How can I help you?"},  # duplicate stable ID
                {"document_id": "c3", "conversation_id": "c3", "source": "google-taskmaster", "rights_review_status": "approved", "prompt": "Book flight", "response": "Booked"},  # excluded
                {"document_id": "c4", "conversation_id": "c4", "source": "first-party", "rights_review_status": "pending", "prompt": "Pending", "response": "No"},  # unapproved row flag
                {"document_id": "c5", "conversation_id": "c5", "source": "first-party", "rights_review_status": "approved", "prompt": "Contaminated eval prompt", "response": "Leaked"},
                {"document_id": "c6", "conversation_id": "c6", "source": "first-party", "rights_review_status": "approved", "prompt": "", "response": "Empty"},
            ]
            # Add enough distinct conversations so both train and val splits are non-empty.
            for i in range(25):
                records.append({
                    "document_id": f"gen-{i}",
                    "conversation_id": f"gen-{i}",
                    "source": "first-party",
                    "rights_review_status": "approved",
                    "prompt": f"Tell me fact number {i}.",
                    "response": f"Here is a clear English reply for topic {i}.",
                })
            raw_sft.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
            # Human permission register: one exact approved entry per distinct
            # document_id (the loader rejects duplicate document versions).
            register_entries, seen_register_ids = [], set()
            for record in records:
                if record["document_id"] in seen_register_ids:
                    continue
                seen_register_ids.add(record["document_id"])
                register_entries.append(dict(
                    dataset_name=record["source"], source_url="https://example.org/sft",
                    file_name=raw_sft.name, document_id=record["document_id"],
                    content_sha256=record_content_sha256(record)))
            sft_register = _write_register(root / "sft_permission_register.csv", register_entries)

            sft_report = build_sft_dataset(input_jsonl=raw_sft, output_dir=sft_data_dir, evaluation_dir=eval_dir,
                                           permission_register_path=sft_register)
            self.assertEqual(sft_report["leakage_check"], "passed")
            self.assertEqual(sft_report["permission_register_sha256"],
                             hashlib.sha256(sft_register.read_bytes()).hexdigest())
            self.assertEqual(sft_report["rejected_reasons"].get("duplicate_document_id"), 1)
            self.assertEqual(sft_report["rejected_reasons"].get("excluded_source"), 1)
            self.assertEqual(sft_report["rejected_reasons"].get("rights_not_approved:pending"), 1)
            self.assertEqual(sft_report["rejected_reasons"].get("malformed_or_empty"), 1)
            self.assertEqual(sft_report["rejected_reasons"].get("evaluation_contamination"), 1)

            cfg = LoeLMV1Config(
                vocab_size=tok.vocab_size, max_sequence_length=64, embedding_dimension=32,
                attention_heads=4, transformer_layers=2, dropout=0.0,
                micro_batch_size=2, gradient_accumulation_steps=1, max_steps=2,
                warmup_steps=1, eval_interval=2, eval_batches=1, save_interval=2,
                log_interval=1, precision="fp32", seed=11,
            )
            pt_res = run_training(train_text=train_txt, val_text=val_txt, tokenizer_path=tok_path,
                           checkpoint_dir=pt_dir, cfg=cfg, device_name="cpu")

            sft_train = Path(sft_report["splits"]["train"]["path"])
            sft_val = Path(sft_report["splits"]["validation"]["path"])
            if not sft_val.read_text(encoding="utf-8").strip():
                sft_val = sft_train

            sft1 = finetune_v1(
                base_checkpoint=Path(pt_res["latest_checkpoint"]),
                train_jsonl=sft_train, val_jsonl=sft_val,
                checkpoint_dir=sft_ckpt_dir, device_name="cpu", precision_req="fp32",
                micro_batch_size=2, grad_accum=1, max_steps=2, eval_interval=2,
                save_interval=2, log_interval=1, seed=11,
            )
            sft2 = finetune_v1(
                base_checkpoint=Path(pt_res["latest_checkpoint"]),
                train_jsonl=sft_train, val_jsonl=sft_val,
                checkpoint_dir=sft_ckpt_dir, resume_path=Path(sft1["latest_checkpoint"]),
                expected_resume_sha256=hashlib.sha256(Path(sft1["latest_checkpoint"]).read_bytes()).hexdigest(),
                device_name="cpu", precision_req="fp32",
                micro_batch_size=2, grad_accum=1, max_steps=4, eval_interval=2,
                save_interval=2, log_interval=1, seed=11,
            )
            self.assertEqual(sft2["start_step"], 2)
            self.assertEqual(sft2["final_step"], 4)

            # Verify inference-compatible loading (exact path used by loelm/inference.py).
            loaded_tok = tokenizer_from_checkpoint(Path(sft2["latest_checkpoint"]))
            loaded_model = LoeLM.from_checkpoint(sft2["latest_checkpoint"], map_location="cpu")
            loaded_model.eval()
            self.assertEqual(loaded_tok.vocab_size, loaded_model.config.vocab_size)
            in_ids = torch.tensor([loaded_tok.encode(format_assistant_prompt("Hello!"), add_bos=True)], dtype=torch.long)
            with torch.inference_mode():
                out = loaded_model.generate(in_ids, max_new_tokens=8, temperature=0.8, top_k=10,
                                            eos_token_id=loaded_tok.eos_token_id)
            self.assertIsInstance(loaded_tok.decode(out[0, in_ids.shape[1]:].tolist()), str)

    def test_train_rejects_empty_data_and_resume_mismatches(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            train_txt, val_txt, run_training = _prepared_fixture(root)
            empty_txt = root / "empty.txt"
            tok_path = root / "tok.json"
            tok2_path = root / "tok2.json"
            ckpt_dir = root / "ckpts"

            empty_txt.write_text("   \n", encoding="utf-8")
            alt_txt = root / "alt.txt"
            alt_txt.write_text("Completely different astronomy vocabulary: nebula pulsar quasar galaxy comet orbit.\n" * 6, encoding="utf-8")
            train_bpe_tokenizer(train_txt, tok_path, vocab_size=512, min_frequency=2)
            train_bpe_tokenizer(alt_txt, tok2_path, vocab_size=512, min_frequency=2)
            tok = LoeLMBPETokenizer.from_file(tok_path)

            base_cfg = LoeLMV1Config(
                vocab_size=tok.vocab_size, max_sequence_length=32, embedding_dimension=32,
                attention_heads=4, transformer_layers=2, dropout=0.0,
                micro_batch_size=2, gradient_accumulation_steps=1, max_steps=1,
                warmup_steps=1, eval_interval=1, eval_batches=1, save_interval=1,
                log_interval=1, precision="fp32", seed=3,
            )

            # Empty train / val data must fail closed.
            with self.assertRaises(ValueError):
                run_training(train_text=empty_txt, val_text=val_txt, tokenizer_path=tok_path,
                      checkpoint_dir=ckpt_dir, cfg=base_cfg, device_name="cpu")
            with self.assertRaises(ValueError):
                run_training(train_text=train_txt, val_text=empty_txt, tokenizer_path=tok_path,
                      checkpoint_dir=ckpt_dir, cfg=base_cfg, device_name="cpu")

            res = run_training(train_text=train_txt, val_text=val_txt, tokenizer_path=tok_path,
                        checkpoint_dir=ckpt_dir, cfg=base_cfg, device_name="cpu")

            # Architecture mismatch on resume must fail closed.
            wrong_arch = LoeLMV1Config(
                vocab_size=tok.vocab_size, max_sequence_length=32, embedding_dimension=64,
                attention_heads=4, transformer_layers=2, dropout=0.0,
                micro_batch_size=2, gradient_accumulation_steps=1, max_steps=2,
                warmup_steps=1, eval_interval=1, eval_batches=1, save_interval=1,
                log_interval=1, precision="fp32", seed=3,
            )
            with self.assertRaises(ValueError) as ctx:
                run_training(train_text=train_txt, val_text=val_txt, tokenizer_path=tok_path,
                      checkpoint_dir=ckpt_dir, cfg=wrong_arch, device_name="cpu",
                      resume_path=Path(res["latest_checkpoint"]))
            self.assertIn("architecture mismatch", str(ctx.exception))

            # Tokenizer mismatch on resume must fail closed.
            with self.assertRaises(ValueError) as ctx2:
                run_training(train_text=train_txt, val_text=val_txt, tokenizer_path=tok2_path,
                      checkpoint_dir=ckpt_dir, cfg=base_cfg, device_name="cpu",
                      resume_path=Path(res["latest_checkpoint"]))
            self.assertIn("tokenizer", str(ctx2.exception).lower())


if __name__ == "__main__":
    unittest.main()
