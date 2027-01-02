"""Dataset acquisition & reproducibility milestone tests.

Covers permission-register enforcement (no approval from licence labels or
manifest flags alone), pinned canonical manifests, independent rebuild
comparison, corruption detection, and document-level split leakage.
No network, no downloads, no tokenizer fitting, no training.
"""
from __future__ import annotations

import contextlib
import csv
import hashlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
import unittest.mock
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from v1.config import PROTECTED_CHECKPOINTS, PROTECTED_CHECKPOINT_SHA256
from v1.permission_register import REGISTER_FIELDS, load_permission_register, parse_permission_register
from v1.normalization_policy import joiner_context_counts, normalize_word_joiners
from v1.prepare_dataset_v1 import (
    PREPARATION_VARIANT_MERGE_ADJACENT,
    assign_split,
    build_dataset,
    document_ids_digest,
    is_low_quality_document,
    normalize_for_hash,
    sha256_text,
)
from v1.prepared_inputs import verified_splits
from v1 import run_preparation_experiment_55b as exp55
from v1.prepare_sft_dataset_v1 import build_sft_dataset, record_content_sha256
from v1 import acquire_pride_and_prejudice as acq
from v1 import acquire_standard_ebooks as gacq
from v1 import analyze_data_quality as dq55
from v1 import audit_corpus_quality as audit
from v1 import build_independent_evaluation as evalbuild
from v1 import reproducible_build as rb


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def paragraph(key: str) -> str:
    return (f"Observation {key}: villagers gather early in the morning to measure rainfall, "
            "record the temperature of the river water, and note how the fields respond "
            "to the changing seasons throughout the year.")


def unique_paragraph(key: str) -> str:
    return (f"Field note {key}: teachers in the small town school prepare lessons about "
            "maps, plants, and the water cycle so that every child can follow the "
            "explanation and ask questions during the lively afternoon classes.")


def write_csv(path: Path, fields, rows) -> Path:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(fields), lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)
    return path


MANIFEST_FIELDS = ("dataset_name", "file_name", "document_id", "source_url", "source_revision",
                   "language_code", "rights_review_status", "content_sha256")


def manifest_row(file_name, document_id, sha, **over):
    row = dict(dataset_name="fixture-dataset", file_name=file_name, document_id=document_id,
               source_url="https://example.org/fixture", source_revision="fixture-revision-1",
               language_code="en", rights_review_status="approved", content_sha256=sha)
    row.update(over)
    return row


def register_entry(document_id, sha, file_name, **over):
    entry = dict(review_ref=f"review:fixtures/{document_id}", dataset_name="fixture-dataset",
                 source_url="https://example.org/fixture", source_revision="fixture-revision-1",
                 file_name=file_name, document_id=document_id, content_sha256=sha,
                 licence_basis="First-party fixture text written for this test",
                 evidence_location="loelm/v1/test_reproducibility.py",
                 human_verification_status="approved", reviewed_by="Fixture Reviewer",
                 reviewed_on="2026-01-15")
    entry.update(over)
    return entry


def register_bytes(entries) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=REGISTER_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(entries)
    return buffer.getvalue().encode("utf-8")


def id_for_split(split: str, prefix: str) -> str:
    return next(f"{prefix}-{i}" for i in range(1000) if assign_split(f"{prefix}-{i}") == split)


class CorpusFixture(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.payloads = self.root / "payloads"
        self.payloads.mkdir()

    def add_document(self, file_name, document_id, paragraphs, **manifest_over):
        data = "\n\n".join(paragraphs).encode("utf-8")
        (self.payloads / file_name).write_bytes(data)
        sha = sha256_hex(data)
        row = manifest_row(file_name, document_id, sha, **manifest_over)
        entry = register_entry(document_id, sha, file_name)
        return row, entry

    def write_inputs(self, rows, entries):
        manifest = write_csv(self.root / "manifest.csv", MANIFEST_FIELDS, rows)
        register = self.root / "permission_register.csv"
        register.write_bytes(register_bytes(entries))
        return manifest, register

    def build(self, out_name, rows, entries, **kwargs):
        manifest, register = self.write_inputs(rows, entries)
        out = self.root / out_name
        report = build_dataset(manifest_path=manifest, payload_dir=self.payloads, output_dir=out,
                               permission_register_path=register, **kwargs)
        return out, report

    def four_split_corpus(self):
        rows, entries = [], []
        for index, split in enumerate(("train", "train", "validation", "test")):
            doc_id = id_for_split(split, f"doc-{split}-{index}")
            row, entry = self.add_document(f"{doc_id}.txt", doc_id,
                                           [paragraph(doc_id + "a"), paragraph(doc_id + "b")])
            rows.append(row)
            entries.append(entry)
        return rows, entries


class SftPermissionEnforcementTests(unittest.TestCase):
    """SFT permission enforcement: row approval is never sufficient alone.

    Each record needs a stable document_id with one exact approved register
    entry binding the canonical record content SHA-256, the source dataset,
    and the input file name. Evaluation contamination and conversation-level
    split isolation are preserved.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def record(self, document_id="sft-1", **over):
        row = {
            "document_id": document_id,
            "conversation_id": f"conv-{document_id}",
            "source": "first-party-sft",
            "rights_review_status": "approved",
            "prompt": f"Question {document_id}: what does the river carry?",
            "response": f"Answer {document_id}: it carries clean water downstream.",
        }
        row.update(over)
        return row

    def register(self, rows, *, name="permission_register.csv", **entry_overrides):
        entries = []
        for row in rows:
            entry = dict(
                review_ref=f"review:fixtures/{row['document_id']}",
                dataset_name=row["source"],
                source_url="https://example.org/sft-fixture",
                source_revision="fixture-revision-1",
                file_name="sft_input.jsonl",
                document_id=row["document_id"],
                content_sha256=record_content_sha256(row),
                licence_basis="First-party fixture conversations written for this test",
                evidence_location="loelm/v1/test_reproducibility.py",
                human_verification_status="approved",
                reviewed_by="Fixture Reviewer",
                reviewed_on="2026-01-15",
            )
            entry.update(entry_overrides.get(row["document_id"], {}))
            entries.append(entry)
        path = self.root / name
        path.write_bytes(register_bytes(entries))
        return path

    def build(self, rows, register_path, *, input_name="sft_input.jsonl", evaluation_dir=None, **kwargs):
        input_path = self.root / input_name
        input_path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
        out = self.root / "out"
        report = build_sft_dataset(input_jsonl=input_path, output_dir=out,
                                   permission_register_path=register_path,
                                   evaluation_dir=evaluation_dir, **kwargs)
        accepted = []
        for split in ("train", "validation"):
            for line in (out / f"sft_{split}.jsonl").read_text(encoding="utf-8").splitlines():
                if line.strip():
                    accepted.append(json.loads(line))
        return report, accepted

    def test_approved_registered_records_accepted_and_bound(self):
        rows = [self.record("sft-1"), self.record("sft-2")]
        register = self.register(rows)
        report, accepted = self.build(rows, register)
        self.assertEqual(report["schema_version"], 2)
        self.assertEqual(report["rights_policy"], "permission-register-approved-sft-v1")
        self.assertEqual(report["permission_register_sha256"],
                         sha256_hex(register.read_bytes()))
        self.assertEqual(report["rejected_reasons"], {})
        self.assertEqual(len(accepted), 2)
        for row in accepted:
            self.assertEqual(row["content_sha256"], record_content_sha256(
                next(r for r in rows if r["document_id"] == row["document_id"])))
            self.assertEqual(row["permission_review_ref"],
                             f"review:fixtures/{row['document_id']}")

    def test_row_approved_alone_rejected_without_register_entry(self):
        row = self.record("sft-1")
        register = self.register([self.record("other")])
        report, accepted = self.build([row], register)
        self.assertEqual(accepted, [])
        self.assertEqual(report["rejected_reasons"], {"permission_not_in_register": 1})

    def test_pending_and_rejected_register_entries_rejected(self):
        rows = [self.record("sft-pending"), self.record("sft-rejected")]
        register = self.register(rows, **{
            "sft-pending": {"human_verification_status": "pending"},
            "sft-rejected": {"human_verification_status": "rejected"},
        })
        report, accepted = self.build(rows, register)
        self.assertEqual(accepted, [])
        self.assertEqual(report["rejected_reasons"], {
            "permission_register_not_approved:pending": 1,
            "permission_register_not_approved:rejected": 1,
        })

    def test_content_hash_mismatch_rejected(self):
        # Register binds different bytes than the parsed record (e.g. the
        # response was edited after review); it must not match.
        row = self.record("sft-1")
        register = self.register([self.record("sft-1", response="Edited after review.")])
        report, accepted = self.build([row], register)
        self.assertEqual(accepted, [])
        self.assertEqual(report["rejected_reasons"], {"permission_not_in_register": 1})

    def test_source_mismatch_rejected(self):
        row = self.record("sft-1")
        # Same document/content hash, but the register binds a different
        # source dataset than the record's `source` field.
        register = self.register([row], **{"sft-1": {"dataset_name": "someone-else"}})
        report, accepted = self.build([row], register)
        self.assertEqual(accepted, [])
        self.assertEqual(report["rejected_reasons"], {"permission_register_source_mismatch": 1})

    def test_input_file_mismatch_rejected(self):
        row = self.record("sft-1")
        register = self.register([row], **{"sft-1": {"file_name": "other_input.jsonl"}})
        report, accepted = self.build([row], register)
        self.assertEqual(accepted, [])
        self.assertEqual(report["rejected_reasons"], {"permission_register_source_mismatch": 1})

    def test_missing_document_id_rejected(self):
        row = self.record("sft-1")
        del row["document_id"]
        register = self.register([self.record("sft-1")])
        report, accepted = self.build([row], register)
        self.assertEqual(accepted, [])
        self.assertEqual(report["rejected_reasons"], {"missing_document_id": 1})

    def test_duplicate_document_id_rejected(self):
        row = self.record("sft-1")
        duplicate = self.record("sft-1", prompt="Second question with the same ID.",
                                response="Second answer.")
        register = self.register([row])
        report, accepted = self.build([row, duplicate], register)
        self.assertEqual(len(accepted), 1)
        self.assertEqual(report["rejected_reasons"], {"duplicate_document_id": 1})

    def test_duplicate_conversation_id_rejected_even_with_new_document(self):
        rows = [self.record("sft-1", conversation_id="shared-conv"),
                self.record("sft-2", conversation_id="shared-conv")]
        register = self.register(rows)
        report, accepted = self.build(rows, register)
        self.assertEqual(len(accepted), 1)
        self.assertEqual(report["rejected_reasons"], {"duplicate_conversation_id": 1})

    def test_missing_or_pending_row_flag_rejected_before_register(self):
        missing = self.record("sft-1")
        del missing["rights_review_status"]
        pending = self.record("sft-2", rights_review_status="pending")
        register = self.register([self.record("sft-1"), self.record("sft-2")])
        report, accepted = self.build([missing, pending], register)
        self.assertEqual(accepted, [])
        self.assertEqual(report["rejected_reasons"], {
            "rights_not_approved:missing": 1,
            "rights_not_approved:pending": 1,
        })

    def test_wrong_register_pin_fails_closed_before_output(self):
        row = self.record("sft-1")
        register = self.register([row])
        input_path = self.root / "sft_input.jsonl"
        input_path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        out = self.root / "never-created"
        with self.assertRaises(ValueError):
            build_sft_dataset(input_jsonl=input_path, output_dir=out,
                              permission_register_path=register,
                              expected_permission_register_sha256="0" * 64)
        self.assertFalse(out.exists())

    def test_missing_register_fails_closed_before_output(self):
        row = self.record("sft-1")
        input_path = self.root / "sft_input.jsonl"
        input_path.write_text(json.dumps(row) + "\n", encoding="utf-8")
        out = self.root / "never-created"
        with self.assertRaises(FileNotFoundError):
            build_sft_dataset(input_jsonl=input_path, output_dir=out,
                              permission_register_path=self.root / "absent.csv")
        self.assertFalse(out.exists())

    def test_register_arg_is_mandatory_in_cli(self):
        for argv in ([], ["--permission-register", str(self.root / "x.csv")]):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    with unittest.mock.patch.object(sys, "argv", ["prepare_sft_dataset_v1.py", *argv]):
                        import v1.prepare_sft_dataset_v1 as sft_module
                        sft_module.main()
            self.assertNotEqual(caught.exception.code, 0)

    def test_evaluation_contamination_still_rejected(self):
        evaluation_dir = self.root / "evaluation"
        evaluation_dir.mkdir()
        eval_row = self.record("eval-1", prompt="Shared evaluation prompt sentinel?")
        (evaluation_dir / "eval.jsonl").write_text(json.dumps({
            "prompt": "Shared evaluation prompt sentinel?",
            "response": "Evaluation answer.",
        }) + "\n", encoding="utf-8")
        register = self.register([eval_row])
        report, accepted = self.build([eval_row], register, evaluation_dir=evaluation_dir)
        self.assertEqual(accepted, [])
        self.assertEqual(report["rejected_reasons"], {"evaluation_contamination": 1})

    def test_conversation_split_isolation_preserved(self):
        rows = [self.record(f"sft-{i}") for i in range(40)]
        register = self.register(rows)
        report, accepted = self.build(rows, register)
        self.assertEqual(report["leakage_check"], "passed")
        self.assertEqual(len(accepted), 40)
        train_rows = [json.loads(line) for line in
                      (self.root / "out" / "sft_train.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        val_rows = [json.loads(line) for line in
                    (self.root / "out" / "sft_validation.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertTrue(train_rows and val_rows)
        self.assertFalse({r["conversation_id"] for r in train_rows}
                         & {r["conversation_id"] for r in val_rows})
        self.assertFalse({r["document_id"] for r in train_rows}
                         & {r["document_id"] for r in val_rows})


class PermissionEnforcementTests(CorpusFixture):
    def test_manifest_approval_without_register_entry_is_rejected(self):
        row, _entry = self.add_document("a.txt", "doc-a", [paragraph("a")])
        _out, report = self.build("out", [row], [])
        self.assertEqual(report["rejected_reasons"], {"permission_not_in_register": 1})
        self.assertEqual(sum(s["documents"] for s in report["splits"].values()), 0)

    def test_pending_register_entry_rejected_despite_public_domain_label(self):
        row, entry = self.add_document("a.txt", "doc-a", [paragraph("a")])
        entry = register_entry(entry["document_id"], entry["content_sha256"], "a.txt",
                               human_verification_status="pending",
                               licence_basis="CC0 public domain dedication",
                               reviewed_by="", reviewed_on="")
        _out, report = self.build("out", [row], [entry])
        self.assertEqual(report["rejected_reasons"], {"permission_register_not_approved:pending": 1})
        self.assertEqual(sum(s["documents"] for s in report["splits"].values()), 0)

    def test_register_entry_for_other_document_or_version_does_not_transfer(self):
        row, entry = self.add_document("a.txt", "doc-a", [paragraph("a")])
        other_sha = sha256_hex(b"different bytes entirely")
        for mutated in (register_entry("doc-other", entry["content_sha256"], "a.txt"),
                        register_entry("doc-a", other_sha, "a.txt")):
            with self.subTest(document_id=mutated["document_id"]):
                _out, report = self.build("out", [row], [mutated])
                self.assertEqual(report["rejected_reasons"], {"permission_not_in_register": 1})

    def test_register_source_mismatch_is_rejected(self):
        row, entry = self.add_document("a.txt", "doc-a", [paragraph("a")])
        mismatched = register_entry("doc-a", entry["content_sha256"], "a.txt",
                                    source_url="https://example.org/someone-else")
        _out, report = self.build("out", [row], [mismatched])
        self.assertEqual(report["rejected_reasons"], {"permission_register_source_mismatch": 1})

    def test_missing_register_fails_closed(self):
        row, _entry = self.add_document("a.txt", "doc-a", [paragraph("a")])
        manifest, _register = self.write_inputs([row], [])
        with self.assertRaises(FileNotFoundError):
            build_dataset(manifest_path=manifest, payload_dir=self.payloads,
                          output_dir=self.root / "out",
                          permission_register_path=self.root / "does-not-exist.csv")

    def test_register_pin_mismatch_fails_before_build(self):
        row, entry = self.add_document("a.txt", "doc-a", [paragraph("a")])
        with self.assertRaisesRegex(ValueError, "Permission register SHA-256 mismatch"):
            self.build("out", [row], [entry], expected_permission_register_sha256="0" * 64)

    def test_loader_rejects_unverifiable_approvals(self):
        good_sha = "a" * 64
        base = register_entry("doc-a", good_sha, "a.txt")
        variants = {
            "duplicate review_ref": [base, register_entry("doc-b", "b" * 64, "b.txt")],
            "missing evidence": [register_entry("doc-a", good_sha, "a.txt", evidence_location="")],
            "unresolved basis": [register_entry("doc-a", good_sha, "a.txt",
                                                licence_basis="Public domain, subject to verification")],
            "anonymous reviewer": [register_entry("doc-a", good_sha, "a.txt", reviewed_by="unknown")],
            "future review date": [register_entry("doc-a", good_sha, "a.txt", reviewed_on="2999-01-01")],
            "unknown status": [register_entry("doc-a", good_sha, "a.txt",
                                              human_verification_status="auto-approved")],
        }
        variants["duplicate review_ref"][1]["review_ref"] = base["review_ref"]
        for name, entries in variants.items():
            with self.subTest(case=name), self.assertRaises(ValueError):
                parse_permission_register(register_bytes(entries))
        # The unmodified entry parses, and a pending licence-labelled entry is
        # structurally fine but never treated as approved.
        register = parse_permission_register(register_bytes(
            [register_entry("doc-a", good_sha, "a.txt", human_verification_status="pending",
                            licence_basis="CC0 public domain dedication", reviewed_by="", reviewed_on="")]))
        self.assertFalse(register.entry_for("doc-a", good_sha).approved)


class PackedRegisterBindingTests(CorpusFixture):
    PACK_FIELDS = ("dataset_name", "file_name", "document_id", "byte_offset", "byte_length",
                   "language_code", "rights_review_status", "content_sha256", "source_url",
                   "source_revision", "archive_url", "remote_archive_sha256", "parquet_row",
                   "dataset_license", "page_rights_review_status", "page_rights_evidence")

    def _packed_inputs(self, register_ref):
        text = paragraph("packed-page")
        data = text.encode("utf-8")
        pack = self.payloads / "pages.utf8pack"
        pack.write_bytes(data)
        sha = sha256_hex(data)
        revision = "20b2c9f0d743a587e1be1cc836d0ea084fd662d4"
        evidence = json.dumps(dict(review_ref=register_ref, document_id="fineweb-edu:id:p1",
                                   content_sha256=sha))
        row = dict(dataset_name="fineweb-edu-sample-10bt-shard-000", file_name="pages.utf8pack",
                   document_id="fineweb-edu:id:p1", byte_offset=0, byte_length=len(data),
                   language_code="en", rights_review_status="approved", content_sha256=sha,
                   source_url="https://example.org/page-1", source_revision=revision,
                   archive_url="https://example.org/archive.parquet",
                   remote_archive_sha256="b" * 64, parquet_row=0, dataset_license="ODC-By-1.0",
                   page_rights_review_status="approved", page_rights_evidence=evidence)
        manifest = write_csv(self.root / "packed.csv", self.PACK_FIELDS, [row])
        entry = register_entry("fineweb-edu:id:p1", sha, "pages.utf8pack",
                               review_ref=register_ref, dataset_name=row["dataset_name"],
                               source_url="https://example.org/page-1", source_revision=revision)
        register = self.root / "permission_register.csv"
        register.write_bytes(register_bytes([entry]))
        return manifest, register

    def test_packed_page_bound_to_register_entry(self):
        manifest, register = self._packed_inputs("review:fixtures/R-1")
        report = build_dataset(manifest_path=manifest, payload_dir=self.payloads,
                               output_dir=self.root / "out", permission_register_path=register)
        self.assertEqual(sum(s["documents"] for s in report["splits"].values()), 1)

    def test_packed_evidence_ref_must_match_register_entry(self):
        manifest, register = self._packed_inputs("review:fixtures/R-2")
        # Manifest evidence cites R-1 (via _packed_inputs evidence replaced below);
        # simplest faithful mismatch: register cites R-2 while manifest cites R-1.
        with manifest.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        rows[0]["page_rights_evidence"] = json.dumps(dict(
            review_ref="review:fixtures/R-1", document_id=rows[0]["document_id"],
            content_sha256=rows[0]["content_sha256"]))
        write_csv(manifest, self.PACK_FIELDS, rows)
        report = build_dataset(manifest_path=manifest, payload_dir=self.payloads,
                               output_dir=self.root / "out", permission_register_path=register)
        self.assertEqual(report["rejected_reasons"], {"permission_register_mismatch": 1})
        self.assertEqual(sum(s["documents"] for s in report["splits"].values()), 0)


class PinnedManifestTests(CorpusFixture):
    def test_pin_includes_only_approved_and_is_byte_reproducible(self):
        rows, entries = [], []
        for index in range(2):
            row, entry = self.add_document(f"doc{index}.txt", f"doc-{index}", [paragraph(str(index))])
            rows.append(row)
            entries.append(entry)
        _row3, pending = self.add_document("doc2.txt", "doc-2", [paragraph("2")])
        entries.append(register_entry("doc-2", pending["content_sha256"], "doc2.txt",
                                      human_verification_status="pending", reviewed_by="", reviewed_on=""))
        manifest, register = self.write_inputs(rows, entries)
        self.assertTrue(manifest.is_file())
        raw1, pin1 = rb.create_pinned_manifest(register_path=register, payload_dir=self.payloads)
        raw2, pin2 = rb.create_pinned_manifest(register_path=register, payload_dir=self.payloads)
        self.assertEqual(raw1, raw2)
        self.assertEqual(pin1, pin2)
        self.assertEqual(pin1["documents"], 2)
        self.assertEqual(pin1["document_ids"], ["doc-0", "doc-1"])
        self.assertEqual(pin1["skipped_unapproved"],
                         [{"document_id": "doc-2", "reason": "human_verification_status:pending"}])
        self.assertNotIn(b"doc-2", raw1)
        self.assertEqual(sha256_hex(raw1), pin1["manifest_sha256"])

    def test_pin_refuses_corrupt_payload_and_excluded_source(self):
        row, entry = self.add_document("a.txt", "doc-a", [paragraph("a")])
        _manifest, register = self.write_inputs([row], [entry])
        (self.payloads / "a.txt").write_bytes(paragraph("tampered").encode("utf-8"))
        with self.assertRaisesRegex(ValueError, "does not match"):
            rb.create_pinned_manifest(register_path=register, payload_dir=self.payloads)

        _row2, _entry2 = self.add_document("b.txt", "doc-b", [paragraph("b")])
        excluded = register_entry("doc-b", _entry2["content_sha256"], "b.txt",
                                  dataset_name="google-taskmaster")
        register.write_bytes(register_bytes([excluded]))
        with self.assertRaisesRegex(ValueError, "excluded source"):
            rb.create_pinned_manifest(register_path=register, payload_dir=self.payloads)

    def test_canonicalize_is_row_order_independent(self):
        fields = MANIFEST_FIELDS
        rows = [manifest_row(f"f{i}.txt", f"doc-{i}", f"{i}" * 64) for i in range(5)]

        def canonical(order):
            buffer = io.StringIO(newline="")
            writer = csv.DictWriter(buffer, fieldnames=fields, lineterminator="\r\n")
            writer.writeheader()
            for row in order:
                writer.writerow(row)
            return rb.canonicalize_manifest_bytes(buffer.getvalue().encode("utf-8"))

        self.assertEqual(canonical(rows), canonical(list(reversed(rows))))

    def test_pinned_manifest_builds_and_pin_tampering_fails(self):
        rows, entries = self.four_split_corpus()
        _manifest, register = self.write_inputs(rows, entries)
        manifest_bytes, pin = rb.create_pinned_manifest(register_path=register, payload_dir=self.payloads)
        pinned = self.root / "pinned.csv"
        pinned.write_bytes(manifest_bytes)
        out = self.root / "out"
        report = build_dataset(manifest_path=pinned, payload_dir=self.payloads, output_dir=out,
                               permission_register_path=register,
                               expected_manifest_sha256=pin["manifest_sha256"],
                               expected_permission_register_sha256=pin["permission_register_sha256"])
        self.assertEqual(report["manifest_sha256"], pin["manifest_sha256"])
        self.assertEqual(sum(s["documents"] for s in report["splits"].values()), 8)
        pinned.write_bytes(manifest_bytes + b"\n")
        with self.assertRaisesRegex(ValueError, "manifest SHA-256 mismatch"):
            build_dataset(manifest_path=pinned, payload_dir=self.payloads, output_dir=self.root / "out2",
                          permission_register_path=register,
                          expected_manifest_sha256=pin["manifest_sha256"])


class RebuildVerificationTests(CorpusFixture):
    def test_two_independent_builds_match(self):
        rows, entries = self.four_split_corpus()
        manifest, register = self.write_inputs(rows, entries)
        outs = []
        for name in ("rebuild-a", "rebuild-b"):
            out = self.root / name
            build_dataset(manifest_path=manifest, payload_dir=self.payloads, output_dir=out,
                          permission_register_path=register)
            outs.append(out)
        report = rb.compare_prepared_outputs(outs[0], outs[1])
        self.assertEqual(report["verdict"], "match")
        self.assertEqual(report["mismatches"], [])
        self.assertEqual(report["manifest_sha256"], sha256_hex(manifest.read_bytes()))
        self.assertEqual(report["permission_register_sha256"], sha256_hex(register.read_bytes()))
        for split in ("train", "validation"):
            self.assertGreater(report["splits"][split]["documents"], 0)
            self.assertEqual(report["splits"][split]["document_ids"],
                             sorted(report["splits"][split]["document_ids"]))

    def test_corrupted_split_is_detected(self):
        rows, entries = self.four_split_corpus()
        out_a, _ = self.build("rebuild-a", rows, entries)
        out_b, _ = self.build("rebuild-b", rows, entries)
        train = out_a / "train.txt"
        data = bytearray(train.read_bytes())
        data[0] ^= 0x01
        train.write_bytes(bytes(data))
        with self.assertRaisesRegex(ValueError, "do not match"):
            rb.verify_prepared_output(out_a)
        report = rb.compare_prepared_outputs(out_a, out_b)
        self.assertEqual(report["verdict"], "mismatch")
        self.assertTrue(any(m.startswith("rebuild_a") for m in report["mismatches"]))

    def test_tampered_report_split_hash_is_detected(self):
        rows, entries = self.four_split_corpus()
        out, _report = self.build("out", rows, entries)
        report_path = out / "dataset_report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        report["splits"]["train"]["sha256"] = "0" * 64
        report_path.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "do not match"):
            rb.verify_prepared_output(out)

    def test_different_register_bytes_break_the_match(self):
        rows, entries = self.four_split_corpus()
        out_a, _ = self.build("rebuild-a", rows, entries)
        extra = register_entry("doc-unrelated", "d" * 64, "unrelated.txt",
                               human_verification_status="pending", reviewed_by="", reviewed_on="")
        out_b, _ = self.build("rebuild-b", rows, entries + [extra])
        report = rb.compare_prepared_outputs(out_a, out_b)
        self.assertEqual(report["verdict"], "mismatch")
        self.assertTrue(any("permission_register_sha256" in m for m in report["mismatches"]))

    def test_document_id_leakage_in_report_is_detected(self):
        rows, entries = self.four_split_corpus()
        out, _report = self.build("out", rows, entries)
        report_path = out / "dataset_report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        leaked = report["splits"]["train"]["document_ids"][0]
        val = report["splits"]["validation"]
        val["document_ids"] = sorted(val["document_ids"] + [leaked])
        val["source_documents"] = len(val["document_ids"])
        val["document_ids_sha256"] = document_ids_digest(val["document_ids"])
        report_path.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "split leakage"):
            rb.verify_prepared_output(out)

    def test_content_leakage_across_splits_is_detected(self):
        rows, entries = self.four_split_corpus()
        out, _report = self.build("out", rows, entries)
        report_path = out / "dataset_report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        train_text = (out / "train.txt").read_text(encoding="utf-8")
        leaked_block = train_text.split("\n\n")[0]
        new_val = (leaked_block + "\n").encode("utf-8")
        (out / "validation.txt").write_bytes(new_val)
        val = report["splits"]["validation"]
        val.update(bytes=len(new_val), sha256=sha256_hex(new_val), documents=1)
        report_path.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Content split leakage"):
            rb.verify_prepared_output(out)

    def test_empty_required_split_fails_verification(self):
        doc_id = id_for_split("train", "only-train")
        row, entry = self.add_document("only.txt", doc_id, [paragraph("only")])
        out, _report = self.build("out", [row], [entry])
        with self.assertRaisesRegex(ValueError, "Required split validation is empty"):
            rb.verify_prepared_output(out)

    def test_compare_cli_writes_report_and_exit_codes(self):
        rows, entries = self.four_split_corpus()
        out_a, _ = self.build("rebuild-a", rows, entries)
        out_b, _ = self.build("rebuild-b", rows, entries)
        report_path = self.root / "rebuild_report.json"
        code = rb.main(["compare", "--rebuild-a", str(out_a), "--rebuild-b", str(out_b),
                        "--output", str(report_path)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(report_path.read_text(encoding="utf-8"))["verdict"], "match")
        (out_b / "validation.txt").write_bytes(b"corrupted validation bytes")
        code = rb.main(["compare", "--rebuild-a", str(out_a), "--rebuild-b", str(out_b),
                        "--output", str(report_path)])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(report_path.read_text(encoding="utf-8"))["verdict"], "mismatch")


class SplitIsolationTests(CorpusFixture):
    def test_duplicate_document_id_is_rejected(self):
        train_id = id_for_split("train", "dup")
        row1, entry1 = self.add_document("one.txt", train_id, [paragraph("one")])
        row2, _entry2 = self.add_document("two.txt", train_id, [unique_paragraph("two")])
        _out, report = self.build("out", [row1, row2], [entry1])
        self.assertEqual(report["rejected_reasons"].get("duplicate_document_id"), 1)
        self.assertEqual(sum(s["documents"] for s in report["splits"].values()), 1)

    def test_same_paragraph_in_two_documents_cannot_leak_across_splits(self):
        train_id = id_for_split("train", "shared-train")
        val_id = id_for_split("validation", "shared-val")
        shared = paragraph("shared")
        row1, entry1 = self.add_document("train-doc.txt", train_id, [shared, unique_paragraph("train-only")])
        row2, entry2 = self.add_document("val-doc.txt", val_id, [shared.upper(), unique_paragraph("val-only")])
        out, report = self.build("out", [row1, row2], [entry1, entry2])
        self.assertEqual(report["rejected_reasons"].get("duplicate_document"), 1)
        # Independent verification: splits are disjoint at document and content level.
        verified = rb.verify_prepared_output(out, require_splits=("train",))
        self.assertIn(shared, (out / "train.txt").read_text(encoding="utf-8"))
        self.assertNotIn(shared.upper(), (out / "validation.txt").read_text(encoding="utf-8"))
        self.assertLessEqual(set(verified["splits"]["train"]["document_ids"]),
                             {train_id})


PINNED_DATASET = Path(__file__).resolve().parent / "pinned_dataset"


def _normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _assert_rebuild_matches_committed(testcase: unittest.TestCase, comparison, committed, pin,
                                      expected_sizes=None) -> None:
    """The exact assertions CI makes between a fresh comparison and the
    committed rebuild report. Tamper tests reuse this so a changed committed
    report (or a changed fresh rebuild) fails here, not just in prose."""
    testcase.assertEqual(comparison["verdict"], "match")
    testcase.assertEqual(comparison["mismatches"], [])
    testcase.assertEqual(comparison["manifest_sha256"], pin["manifest_sha256"])
    testcase.assertEqual(comparison["permission_register_sha256"], pin["permission_register_sha256"])
    testcase.assertEqual(comparison["manifest_sha256"], committed["manifest_sha256"])
    testcase.assertEqual(comparison["permission_register_sha256"], committed["permission_register_sha256"])
    if expected_sizes is None:
        expected_sizes = {"train": (32, 16), "validation": (4, 2), "test": (4, 2)}
    seen_ids: set[str] = set()
    for split, (paragraphs, documents) in expected_sizes.items():
        # No subTest here: tamper tests call this helper expecting a plain
        # AssertionError when the committed report has been altered.
        rebuilt_split = comparison["splits"][split]
        committed_split = committed["splits"][split]
        testcase.assertEqual((rebuilt_split["documents"], rebuilt_split["source_documents"]),
                             (paragraphs, documents), split)
        testcase.assertEqual(rebuilt_split["sha256"], committed_split["sha256"], split)
        testcase.assertEqual(rebuilt_split["bytes"], committed_split["bytes"], split)
        testcase.assertEqual(rebuilt_split["document_ids"], committed_split["document_ids"], split)
        testcase.assertFalse(seen_ids & set(rebuilt_split["document_ids"]), split)
        seen_ids.update(rebuilt_split["document_ids"])
    testcase.assertEqual(seen_ids, set(pin["document_ids"]))


class PinnedDatasetArtifactTests(unittest.TestCase):
    """The committed pinned dataset must verify end-to-end, every CI run.

    Loads the actual committed artifacts (pin record, register, manifest,
    payloads, rebuild report), checks every register entry is human-approved
    with existing evidence, rebuilds twice from the pinned inputs into clean
    directories, and requires a `match` verdict identical to the committed
    rebuild report. This proves reproducibility of the committed bytes; it
    does not adjudicate legal sufficiency beyond the recorded first-party
    permission, and it is not a training-readiness determination.
    """

    def setUp(self):
        self.pin = json.loads((PINNED_DATASET / "source_manifest.pin.json").read_text(encoding="utf-8"))
        with (PINNED_DATASET / "source_manifest.csv").open(encoding="utf-8", newline="") as handle:
            self.manifest_rows = list(csv.DictReader(handle))
        self.register = load_permission_register(
            PINNED_DATASET / "permission_register.csv", self.pin["permission_register_sha256"])

    def test_pin_record_matches_committed_bytes_and_regenerates_identically(self):
        self.assertEqual(sha256_hex((PINNED_DATASET / "source_manifest.csv").read_bytes()),
                         self.pin["manifest_sha256"])
        self.assertEqual(sha256_hex((PINNED_DATASET / "permission_register.csv").read_bytes()),
                         self.pin["permission_register_sha256"])
        self.assertEqual(self.pin["documents"], 20)
        self.assertEqual(self.pin["skipped_unapproved"], [])
        self.assertEqual(self.pin["document_ids"], sorted(self.pin["document_ids"]))
        self.assertEqual(len(set(self.pin["document_ids"])), 20)
        manifest_bytes, pin_record = rb.create_pinned_manifest(
            register_path=PINNED_DATASET / "permission_register.csv",
            payload_dir=PINNED_DATASET / "payloads",
            expected_register_sha256=self.pin["permission_register_sha256"])
        self.assertEqual(manifest_bytes, (PINNED_DATASET / "source_manifest.csv").read_bytes())
        self.assertEqual(pin_record, self.pin)

    def test_every_entry_approved_with_existing_evidence_and_manifest_binding(self):
        repo_root = ROOT.parent
        self.assertEqual(len(self.register.entries), 20)
        self.assertEqual({entry.reviewed_by for entry in self.register.entries.values()},
                         {"Adeloye Joshua Damilare"})
        self.assertEqual({entry.reviewed_on for entry in self.register.entries.values()},
                         {"2027-01-01"})
        manifest_by_id = {row["document_id"]: row for row in self.manifest_rows}
        self.assertEqual(set(manifest_by_id), set(self.pin["document_ids"]))
        for entry in self.register.entries.values():
            with self.subTest(document_id=entry.document_id):
                self.assertTrue(entry.approved)
                self.assertTrue((repo_root / entry.evidence_location).is_file())
                row = manifest_by_id[entry.document_id]
                self.assertEqual(row["content_sha256"], entry.content_sha256)
                self.assertEqual(row["dataset_name"], entry.dataset_name)
                self.assertEqual(row["file_name"], entry.file_name)
                self.assertEqual(row["source_url"], entry.source_url)
                self.assertEqual(row["source_revision"], entry.source_revision)
                self.assertEqual(row["rights_review_status"], "approved")
                self.assertEqual(row["language_code"], "en")
                payload = (PINNED_DATASET / "payloads" / row["file_name"]).read_bytes()
                self.assertEqual(sha256_hex(payload), row["content_sha256"])

    def test_payloads_are_clean_english_and_separated_from_evaluation(self):
        paragraphs: list[str] = []
        word_total = 0
        for row in self.manifest_rows:
            text = (PINNED_DATASET / "payloads" / row["file_name"]).read_bytes().decode("utf-8")
            self.assertTrue(all(ord(char) < 128 for char in text))
            blocks = [block for block in text.strip().split("\n\n") if block.strip()]
            self.assertEqual(len(blocks), 2)
            for block in blocks:
                self.assertGreaterEqual(len(block.split()), 10)
                paragraphs.append(_normalize_text(block))
            word_total += len(text.split())
        self.assertEqual(len(paragraphs), 40)
        self.assertEqual(len(set(paragraphs)), 40)
        self.assertGreaterEqual(word_total, 1000)
        # Evaluation separation: no payload paragraph matches any evaluation
        # string, and the payloads do not live under the frozen evaluation tree.
        self.assertFalse((PINNED_DATASET / "payloads").resolve().is_relative_to((ROOT / "evaluation").resolve()))
        eval_strings: set[str] = set()
        for path in (ROOT / "evaluation").glob("*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                for value in json.loads(line).values():
                    if isinstance(value, str):
                        eval_strings.add(_normalize_text(value))
        self.assertTrue(eval_strings)
        self.assertFalse(set(paragraphs) & eval_strings)

    def test_committed_inputs_rebuild_twice_and_match_committed_report(self):
        committed = json.loads((PINNED_DATASET / "rebuild_report.json").read_text(encoding="utf-8"))
        self.assertEqual(committed["verdict"], "match")
        with tempfile.TemporaryDirectory() as tmp:
            outputs = []
            for label in ("rebuild_a", "rebuild_b"):
                out = Path(tmp) / label
                build_dataset(manifest_path=PINNED_DATASET / "source_manifest.csv",
                              payload_dir=PINNED_DATASET / "payloads", output_dir=out,
                              permission_register_path=PINNED_DATASET / "permission_register.csv",
                              expected_manifest_sha256=self.pin["manifest_sha256"],
                              expected_permission_register_sha256=self.pin["permission_register_sha256"])
                outputs.append(out)
            comparison = rb.compare_prepared_outputs(outputs[0], outputs[1])
        _assert_rebuild_matches_committed(self, comparison, committed, self.pin)
        for name, status in rb.protected_checkpoint_status().items():
            if status["present"]:
                self.assertTrue(status["ok"], name)

    def test_evidence_record_is_inspectable_grant_with_full_scope(self):
        # Every entry's evidence_location must resolve to the grant record,
        # and that record must actually grant the operations dataset
        # preparation and training need — not merely assert approval.
        repo_root = ROOT.parent
        evidence_paths = {repo_root / entry.evidence_location
                          for entry in self.register.entries.values()}
        self.assertEqual(evidence_paths, {PINNED_DATASET / "PERMISSION_BASIS.md"})
        grant_text = evidence_paths.pop().read_text(encoding="utf-8").lower()
        self.assertIn("adeloye joshua damilare", grant_text)
        self.assertIn("2027-01-01", grant_text)
        for operation in ("copy", "store", "modify", "prepare", "training", "redistribute"):
            with self.subTest(operation=operation):
                self.assertIn(operation, grant_text)

    def test_pins_recorded_consistently_outside_the_verified_files(self):
        # The comparison is only independent if the same pins are recorded
        # in locations outside the two files whose bytes are being verified:
        # the pin record itself, this review record, and REPRODUCIBILITY.md
        # in the parent directory. Tampering with any one copy breaks this.
        locations = {
            "pin record": PINNED_DATASET / "source_manifest.pin.json",
            "review record": PINNED_DATASET / "REVIEW_RECORD.md",
            "rebuild procedure (parent dir)": Path(__file__).resolve().parent / "REPRODUCIBILITY.md",
        }
        for label, path in locations.items():
            with self.subTest(location=label):
                text = path.read_text(encoding="utf-8")
                self.assertIn(self.pin["manifest_sha256"], text)
                self.assertIn(self.pin["permission_register_sha256"], text)


class PinnedDatasetTamperTests(unittest.TestCase):
    """CI integrity: deliberately tampering with any committed artifact type
    (payload, manifest, permission entry, rebuild report) must be detected.

    Each test copies the pinned dataset to a temporary directory, corrupts
    exactly one artifact, and asserts the same check the artifact tests (or
    the builder/pin tool) perform fails. The committed tree is never mutated.
    """

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)
        self.pin = json.loads((PINNED_DATASET / "source_manifest.pin.json").read_text(encoding="utf-8"))
        self.copy = self.root / "pinned_dataset"
        shutil.copytree(PINNED_DATASET, self.copy)

    def build(self, out_name, *, manifest=None, register=None, payloads=None, **pins):
        return build_dataset(
            manifest_path=manifest or PINNED_DATASET / "source_manifest.csv",
            payload_dir=payloads or PINNED_DATASET / "payloads",
            output_dir=self.root / out_name,
            permission_register_path=register or PINNED_DATASET / "permission_register.csv",
            expected_manifest_sha256=pins.get("manifest_sha256", self.pin["manifest_sha256"]),
            expected_permission_register_sha256=pins.get(
                "register_sha256", self.pin["permission_register_sha256"]))

    def test_payload_mutation_breaks_pinning_and_build(self):
        payload = self.copy / "payloads" / "bicycle-care.txt"
        mutated = bytearray(payload.read_bytes())
        mutated[10] ^= 1
        payload.write_bytes(bytes(mutated))
        with self.assertRaises(ValueError):
            rb.create_pinned_manifest(register_path=self.copy / "permission_register.csv",
                                      payload_dir=self.copy / "payloads")
        report = self.build("payload_out", payloads=self.copy / "payloads")
        self.assertEqual(report["rejected_reasons"].get("sha256_mismatch"), 1)
        accepted_ids = {doc for split in report["splits"].values() for doc in split["document_ids"]}
        self.assertNotIn("loelm-v1-pinned:bicycle-care", accepted_ids)

    def test_manifest_hash_mutation_breaks_pin_and_row_binding(self):
        # (a) The committed bytes no longer match the independently recorded
        # manifest pin: preparation fails closed.
        with self.assertRaises(ValueError):
            self.build("manifest_pin_out", manifest=self.copy / "source_manifest.csv",
                       manifest_sha256="0" * 64)
        # (b) A row whose content_sha256 was edited does not bind to the
        # payload bytes (nor to the register), so the row is rejected.
        manifest = self.copy / "source_manifest.csv"
        with manifest.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        rows[0]["content_sha256"] = "0" * 64
        with manifest.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        report = self.build("manifest_row_out", manifest=manifest,
                            manifest_sha256=sha256_hex(manifest.read_bytes()))
        self.assertEqual(report["rejected_reasons"].get("sha256_mismatch"), 1)

    def test_permission_entry_mutation_is_detected(self):
        register = self.copy / "permission_register.csv"
        with register.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle))
        target = rows[0]["document_id"]
        rows[0]["human_verification_status"] = "pending"
        with register.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)
        mutated_sha = sha256_hex(register.read_bytes())
        # The register no longer matches its independent pin...
        self.assertNotEqual(mutated_sha, self.pin["permission_register_sha256"])
        with self.assertRaises(ValueError):
            load_permission_register(register, self.pin["permission_register_sha256"])
        # ...the pin tool excludes the entry instead of pinning it...
        _manifest, pin_record = rb.create_pinned_manifest(
            register_path=register, payload_dir=self.copy / "payloads",
            expected_register_sha256=mutated_sha)
        self.assertEqual(pin_record["documents"], 19)
        self.assertEqual(pin_record["skipped_unapproved"],
                         [{"document_id": target, "reason": "human_verification_status:pending"}])
        # ...and the builder rejects the document even when handed the
        # mutated register's own digest as the expected pin.
        report = self.build("register_out", register=register, register_sha256=mutated_sha)
        self.assertEqual(report["rejected_reasons"].get("permission_register_not_approved:pending"), 1)
        accepted_ids = {doc for split in report["splits"].values() for doc in split["document_ids"]}
        self.assertNotIn(target, accepted_ids)

    def test_rebuild_report_mutation_is_detected(self):
        out = self.root / "built"
        build_dataset(manifest_path=PINNED_DATASET / "source_manifest.csv",
                      payload_dir=PINNED_DATASET / "payloads", output_dir=out,
                      permission_register_path=PINNED_DATASET / "permission_register.csv",
                      expected_manifest_sha256=self.pin["manifest_sha256"],
                      expected_permission_register_sha256=self.pin["permission_register_sha256"])
        comparison = rb.compare_prepared_outputs(out, out)
        committed = json.loads((PINNED_DATASET / "rebuild_report.json").read_text(encoding="utf-8"))
        _assert_rebuild_matches_committed(self, comparison, committed, self.pin)
        # Tamper with the committed-report copy the way a silent edit would:
        # the exact assertion CI performs must now fail.
        tampered = json.loads(json.dumps(committed))
        tampered["splits"]["train"]["sha256"] = "0" * 64
        with self.assertRaises(AssertionError):
            _assert_rebuild_matches_committed(self, comparison, tampered, self.pin)
        # Tampering with a prepared output's own report likewise fails
        # independent verification of that output.
        report_path = out / "dataset_report.json"
        report = json.loads(report_path.read_text(encoding="utf-8"))
        report["splits"]["validation"]["sha256"] = "0" * 64
        report_path.write_text(json.dumps(report), encoding="utf-8")
        with self.assertRaises(ValueError):
            rb.verify_prepared_output(out)


ACQUIRED_DATASET = Path(__file__).resolve().parent / "acquired_dataset"


class AcquiredDatasetArtifactTests(unittest.TestCase):
    """The independently evidenced acquired corpus (Pride and Prejudice)
    must verify end-to-end: upstream evidence retained byte-for-byte,
    register approved by the named human reviewer, exact payload bindings,
    and two clean rebuilds matching the committed rebuild report. Proving
    permission-evidence integrity and reproducibility is not a training
    decision."""

    def setUp(self):
        self.pin = json.loads((ACQUIRED_DATASET / "source_manifest.pin.json").read_text(encoding="utf-8"))
        with (ACQUIRED_DATASET / "source_manifest.csv").open(encoding="utf-8", newline="") as handle:
            self.manifest_rows = list(csv.DictReader(handle))
        self.register = load_permission_register(
            ACQUIRED_DATASET / "permission_register.csv", self.pin["permission_register_sha256"])

    def test_pin_matches_bytes_and_regenerates_identically(self):
        self.assertEqual(sha256_hex((ACQUIRED_DATASET / "source_manifest.csv").read_bytes()),
                         self.pin["manifest_sha256"])
        self.assertEqual(sha256_hex((ACQUIRED_DATASET / "permission_register.csv").read_bytes()),
                         self.pin["permission_register_sha256"])
        self.assertEqual(self.pin["documents"], 61)
        self.assertEqual(self.pin["skipped_unapproved"], [])
        manifest_bytes, pin_record = rb.create_pinned_manifest(
            register_path=ACQUIRED_DATASET / "permission_register.csv",
            payload_dir=ACQUIRED_DATASET / "payloads",
            expected_register_sha256=self.pin["permission_register_sha256"])
        self.assertEqual(manifest_bytes, (ACQUIRED_DATASET / "source_manifest.csv").read_bytes())
        self.assertEqual(pin_record, self.pin)

    def test_upstream_evidence_retained_byte_for_byte(self):
        expected = {
            "LICENSE.md": acq.LICENSE_SHA256,
            "production-notes.md": "4e39dbeff62c9cbcbc4184652c5e935924a2e7070c29f0a3c0a8b37172b9c661",
            "colophon.xhtml": "a12aab7a502e6b6b4b3758864625e0840274e435aeb02e5b5d6f1513b15fb474",
        }
        for name, digest in expected.items():
            with self.subTest(evidence=name):
                self.assertEqual(sha256_hex((ACQUIRED_DATASET / "evidence" / name).read_bytes()), digest)
        licence_text = (ACQUIRED_DATASET / "evidence" / "LICENSE.md").read_text(encoding="utf-8").lower()
        self.assertIn("public domain", licence_text)
        self.assertIn("cc0 1.0", licence_text)

    def test_register_approved_bound_and_payloads_intact(self):
        self.assertEqual({entry.reviewed_by for entry in self.register.entries.values()},
                         {"Adeloye Joshua Damilare"})
        self.assertEqual({entry.reviewed_on for entry in self.register.entries.values()}, {"2027-01-01"})
        self.assertEqual(len(self.manifest_rows), 61)
        manifest_by_id = {row["document_id"]: row for row in self.manifest_rows}
        total_paragraphs = 0
        for entry in self.register.entries.values():
            with self.subTest(document_id=entry.document_id):
                self.assertTrue(entry.approved)
                self.assertEqual(entry.dataset_name, acq.DATASET_NAME)
                self.assertEqual(entry.source_revision, acq.COMMIT)
                self.assertEqual(entry.evidence_location, acq.EVIDENCE_LOCATION)
                self.assertTrue((ROOT.parent / entry.evidence_location).is_file())
                row = manifest_by_id[entry.document_id]
                self.assertEqual(row["source_revision"], acq.COMMIT)
                payload = (ACQUIRED_DATASET / "payloads" / row["file_name"]).read_bytes()
                self.assertEqual(sha256_hex(payload), entry.content_sha256)
                self.assertEqual(sha256_hex(payload), row["content_sha256"])
                blocks = [b for b in payload.decode("utf-8").strip().split("\n\n") if b.strip()]
                self.assertGreaterEqual(len(blocks), 5)
                total_paragraphs += len(blocks)
        self.assertEqual(total_paragraphs, 2043)

    def test_evaluation_exact_overlap_zero(self):
        paragraphs = set()
        for path in (ACQUIRED_DATASET / "payloads").glob("*.txt"):
            for block in path.read_text(encoding="utf-8").strip().split("\n\n"):
                if block.strip():
                    paragraphs.add(_normalize_text(block))
        eval_strings = set()
        for path in (ROOT / "evaluation").glob("*.jsonl"):
            for line in path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    for value in json.loads(line).values():
                        if isinstance(value, str):
                            eval_strings.add(_normalize_text(value))
        self.assertTrue(eval_strings)
        self.assertFalse(paragraphs & eval_strings)

    def test_rebuilds_twice_and_matches_committed_report(self):
        committed = json.loads((ACQUIRED_DATASET / "rebuild_report.json").read_text(encoding="utf-8"))
        self.assertEqual(committed["verdict"], "match")
        with tempfile.TemporaryDirectory() as tmp:
            outputs = []
            for label in ("rebuild_a", "rebuild_b"):
                out = Path(tmp) / label
                build_dataset(manifest_path=ACQUIRED_DATASET / "source_manifest.csv",
                              payload_dir=ACQUIRED_DATASET / "payloads", output_dir=out,
                              permission_register_path=ACQUIRED_DATASET / "permission_register.csv",
                              expected_manifest_sha256=self.pin["manifest_sha256"],
                              expected_permission_register_sha256=self.pin["permission_register_sha256"])
                outputs.append(out)
            comparison = rb.compare_prepared_outputs(outputs[0], outputs[1])
        _assert_rebuild_matches_committed(
            self, comparison, committed, self.pin,
            expected_sizes={"train": (1443, 54), "validation": (187, 6), "test": (22, 1)})


class AcquisitionScriptTests(unittest.TestCase):
    """Offline tests for the acquisition script's deterministic core:
    extraction, pending-by-default register output, and hash fail-closed."""

    def test_extract_paragraphs_decodes_entities_and_collapses_whitespace(self):
        xhtml = ("<html><body><section><h2>I</h2>"
                 "<p>  Hello &amp;   welcome\n   to <i>this</i> place. </p>"
                 "<p>Second &lt;para&gt;.</p><p>  </p>"
                 "</section></body></html>")
        self.assertEqual(acq.extract_paragraphs(xhtml),
                         ["Hello & welcome to this place.", "Second <para>."])

    def test_register_rows_pending_unless_human_reviewer_supplied(self):
        payloads = {"chapter-01.txt": b"One.\n", "chapter-02.txt": b"Two.\n"}
        pending = acq.register_rows(payloads)
        self.assertEqual({row["human_verification_status"] for row in pending}, {"pending"})
        self.assertEqual({row["reviewed_by"] for row in pending}, {""})
        approved = acq.register_rows(payloads, reviewer="Fixture Reviewer", review_date="2027-01-01")
        self.assertEqual({row["human_verification_status"] for row in approved}, {"approved"})
        with self.assertRaises(ValueError):
            acq.register_rows(payloads, reviewer="Fixture Reviewer")

    def test_wrong_archive_bytes_fail_closed(self):
        with self.assertRaises(ValueError):
            acq.payloads_from_archive(b"not the pinned archive")

    def test_payloads_from_archive_with_pinned_hashes(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            def add(name, data):
                info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                archive.writestr(info, data)
            add("repo-master/LICENSE.md", b"public domain CC0 fixture\n")
            add("repo-master/production-notes.md", b"notes\n")
            add("repo-master/src/epub/text/colophon.xhtml", b"<p>colophon</p>")
            add("repo-master/src/epub/text/chapter-2.xhtml", "<p>Two.</p>")
            add("repo-master/src/epub/text/chapter-10.xhtml", "<p>Ten.</p>")
            add("repo-master/src/epub/text/titlepage.xhtml", "<p>Not a payload.</p>")
        archive_bytes = buffer.getvalue()
        with unittest.mock.patch.object(acq, "ARCHIVE_SHA256", sha256_hex(archive_bytes)), \
                unittest.mock.patch.object(acq, "LICENSE_SHA256", sha256_hex(b"public domain CC0 fixture\n")):
            payloads, evidence = acq.payloads_from_archive(archive_bytes)
        self.assertEqual(payloads, {"chapter-02.txt": b"Two.\n", "chapter-10.txt": b"Ten.\n"})
        self.assertEqual(set(evidence), {"LICENSE.md", "production-notes.md", "colophon.xhtml"})

    def test_write_generation_pending_register_loads_and_stays_pending(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "generation"
            register_path = acq.write_generation(
                out, {"chapter-01.txt": b"One.\n"}, {"LICENSE.md": b"licence\n"})
            register = load_permission_register(register_path)
            entries = list(register.entries.values())
            self.assertEqual(len(entries), 1)
            self.assertFalse(entries[0].approved)
            self.assertEqual((out / "payloads" / "chapter-01.txt").read_bytes(), b"One.\n")


HUCK_FINN = ACQUIRED_DATASET / "huckleberry-finn"
INDEPENDENT_EVALUATION = Path(__file__).resolve().parent / "independent_evaluation"
TRAINING_PAYLOAD_DIRS = (
    PINNED_DATASET / "payloads",
    ACQUIRED_DATASET / "payloads",
    HUCK_FINN / "payloads",
)
TRAINING_ARTIFACT_FILES = (
    PINNED_DATASET / "permission_register.csv", PINNED_DATASET / "source_manifest.csv",
    ACQUIRED_DATASET / "permission_register.csv", ACQUIRED_DATASET / "source_manifest.csv",
    HUCK_FINN / "permission_register.csv", HUCK_FINN / "source_manifest.csv",
)


def _training_paragraphs() -> set[str]:
    paragraphs: set[str] = set()
    for directory in TRAINING_PAYLOAD_DIRS:
        for path in directory.glob("*.txt"):
            for block in path.read_text(encoding="utf-8").strip().split("\n\n"):
                if block.strip():
                    paragraphs.add(_normalize_text(block))
    return paragraphs


class HuckleberryFinnArtifactTests(unittest.TestCase):
    """Second acquired corpus (Twain) verifies exactly as Pride and
    Prejudice does: retained upstream evidence, approved register,
    byte-identical pin regeneration, two-build match. Expansion of
    coverage is not a training decision."""

    def setUp(self):
        self.pin = json.loads((HUCK_FINN / "source_manifest.pin.json").read_text(encoding="utf-8"))
        with (HUCK_FINN / "source_manifest.csv").open(encoding="utf-8", newline="") as handle:
            self.manifest_rows = list(csv.DictReader(handle))
        self.register = load_permission_register(
            HUCK_FINN / "permission_register.csv", self.pin["permission_register_sha256"])

    def test_pin_matches_bytes_and_regenerates_identically(self):
        self.assertEqual(sha256_hex((HUCK_FINN / "source_manifest.csv").read_bytes()),
                         self.pin["manifest_sha256"])
        self.assertEqual(sha256_hex((HUCK_FINN / "permission_register.csv").read_bytes()),
                         self.pin["permission_register_sha256"])
        self.assertEqual(self.pin["documents"], 43)
        self.assertEqual(self.pin["skipped_unapproved"], [])
        manifest_bytes, pin_record = rb.create_pinned_manifest(
            register_path=HUCK_FINN / "permission_register.csv",
            payload_dir=HUCK_FINN / "payloads",
            expected_register_sha256=self.pin["permission_register_sha256"])
        self.assertEqual(manifest_bytes, (HUCK_FINN / "source_manifest.csv").read_bytes())
        self.assertEqual(pin_record, self.pin)

    def test_upstream_evidence_retained_and_register_bound(self):
        self.assertEqual(sha256_hex((HUCK_FINN / "evidence" / "LICENSE.md").read_bytes()),
                         "d43a48ec63e94be9703699b5725bf301d8890c72f3b2038142a55b834837fb19")
        self.assertEqual(sha256_hex((HUCK_FINN / "evidence" / "colophon.xhtml").read_bytes()),
                         "fb9193d02d9ac6e7754960c8ef0c87ee97251ebdd1cdace8f6582a5b93da391e")
        self.assertFalse((HUCK_FINN / "evidence" / "production-notes.md").exists())
        self.assertEqual({e.reviewed_by for e in self.register.entries.values()},
                         {"Adeloye Joshua Damilare"})
        self.assertEqual({e.reviewed_on for e in self.register.entries.values()}, {"2027-01-01"})
        manifest_by_id = {row["document_id"]: row for row in self.manifest_rows}
        total_paragraphs = 0
        for entry in self.register.entries.values():
            with self.subTest(document_id=entry.document_id):
                self.assertTrue(entry.approved)
                self.assertEqual(entry.dataset_name, "standardebooks-huckleberry-finn")
                self.assertEqual(entry.source_revision, "bc5d473a5c0b7191279372c6ea87ed1a4501389c")
                self.assertEqual(entry.evidence_location,
                                 "loelm/v1/acquired_dataset/huckleberry-finn/evidence/LICENSE.md")
                row = manifest_by_id[entry.document_id]
                payload = (HUCK_FINN / "payloads" / row["file_name"]).read_bytes()
                self.assertEqual(sha256_hex(payload), entry.content_sha256)
                total_paragraphs += len(
                    [b for b in payload.decode("utf-8").strip().split("\n\n") if b.strip()])
        self.assertEqual(total_paragraphs, 2170)

    def test_rebuilds_twice_and_matches_committed_report(self):
        committed = json.loads((HUCK_FINN / "rebuild_report.json").read_text(encoding="utf-8"))
        self.assertEqual(committed["verdict"], "match")
        with tempfile.TemporaryDirectory() as tmp:
            outputs = []
            for label in ("rebuild_a", "rebuild_b"):
                out = Path(tmp) / label
                build_dataset(manifest_path=HUCK_FINN / "source_manifest.csv",
                              payload_dir=HUCK_FINN / "payloads", output_dir=out,
                              permission_register_path=HUCK_FINN / "permission_register.csv",
                              expected_manifest_sha256=self.pin["manifest_sha256"],
                              expected_permission_register_sha256=self.pin["permission_register_sha256"])
                outputs.append(out)
            comparison = rb.compare_prepared_outputs(outputs[0], outputs[1])
        _assert_rebuild_matches_committed(
            self, comparison, committed, self.pin,
            expected_sizes={"train": (1147, 37), "validation": (104, 3), "test": (94, 3)})


class GenericAcquisitionScriptTests(unittest.TestCase):
    """Offline tests for the parameterized acquisition script."""

    def _spec(self, archive_sha="a" * 64, license_sha="b" * 64):
        return gacq.WorkSpec(
            repo="standardebooks/mark-twain_the-adventures-of-huckleberry-finn",
            commit="bc5d473a5c0b7191279372c6ea87ed1a4501389c",
            archive_sha256=archive_sha, license_sha256=license_sha,
            dataset_name="standardebooks-huckleberry-finn",
            document_prefix="standardebooks:huckleberry-finn",
            evidence_location="loelm/v1/acquired_dataset/huckleberry-finn/evidence/LICENSE.md",
            licence_basis="fixture basis")

    def test_spec_validation_rejects_unpinned_revisions(self):
        with self.assertRaises(ValueError):
            gacq.WorkSpec(repo="standardebooks/x", commit="master",
                          archive_sha256="a" * 64, license_sha256="b" * 64,
                          dataset_name="d", document_prefix="p",
                          evidence_location="e", licence_basis="l").validate()
        with self.assertRaises(ValueError):
            self._spec(archive_sha="xyz").validate()

    def test_synthetic_archive_extraction_and_pending_register(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            def add(name, data):
                archive.writestr(zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0)), data)
            add("repo/LICENSE.md", b"licence fixture\n")
            add("repo/src/epub/text/chapter-10.xhtml", "<p>Ten.</p>")
            add("repo/src/epub/text/chapter-2.xhtml", "<p>Two.</p>")
        archive_bytes = buffer.getvalue()
        spec = self._spec(archive_sha=sha256_hex(archive_bytes),
                          license_sha=sha256_hex(b"licence fixture\n"))
        payloads, evidence = gacq.payloads_from_archive(archive_bytes, spec)
        self.assertEqual(payloads, {"chapter-02.txt": b"Two.\n", "chapter-10.txt": b"Ten.\n"})
        self.assertEqual(set(evidence), {"LICENSE.md"})
        rows = gacq.register_rows(payloads, spec)
        self.assertEqual([r["document_id"] for r in rows],
                         ["standardebooks:huckleberry-finn:chapter-02",
                          "standardebooks:huckleberry-finn:chapter-10"])
        self.assertEqual({r["human_verification_status"] for r in rows}, {"pending"})
        with self.assertRaises(ValueError):
            gacq.payloads_from_archive(b"wrong bytes", spec)


class IndependentEvaluationTests(unittest.TestCase):
    """The Frankenstein evaluation set: provenance-pinned, item-disjoint,
    quarantine-enforced (never a training source)."""

    def setUp(self):
        self.provenance = json.loads(
            (INDEPENDENT_EVALUATION / "provenance.json").read_text(encoding="utf-8"))
        self.texts = [json.loads(line) for line in
                      (INDEPENDENT_EVALUATION / "eval_texts.jsonl").read_text(encoding="utf-8").splitlines()
                      if line.strip()]
        self.continuations = [json.loads(line) for line in
                              (INDEPENDENT_EVALUATION / "eval_continuations.jsonl").read_text(encoding="utf-8").splitlines()
                              if line.strip()]

    def test_provenance_matches_pinned_spec_and_evidence(self):
        self.assertEqual(self.provenance["source_repo"], evalbuild.SPEC.repo)
        self.assertEqual(self.provenance["commit"], evalbuild.SPEC.commit)
        self.assertEqual(self.provenance["archive_sha256"], evalbuild.SPEC.archive_sha256)
        self.assertEqual(self.provenance["paragraphs_total"], 690)
        self.assertEqual(self.provenance["counts"],
                         {"eval_texts": 40, "eval_continuations": 53})
        for name, digest in self.provenance["evidence_sha256"].items():
            with self.subTest(evidence=name):
                self.assertEqual(
                    sha256_hex((INDEPENDENT_EVALUATION / "evidence" / name).read_bytes()), digest)
        self.assertIn("eval only", self.provenance["quarantine"].lower())

    def test_items_well_formed_and_disjoint(self):
        self.assertEqual([r["id"] for r in self.texts],
                         [f"eval-text-{i:03d}" for i in range(1, 41)])
        self.assertEqual([r["id"] for r in self.continuations],
                         [f"eval-cont-{i:03d}" for i in range(1, 54)])
        for row in self.texts:
            self.assertTrue(row["text"].strip())
            self.assertRegex(row["source"], r"^chapter-\d+$")
        for row in self.continuations:
            self.assertRegex(row["prompt"], r"[.!?]$")
            self.assertGreaterEqual(len(row["prompt"].split()), 5)
            self.assertGreaterEqual(len(row["target"].split()), 10)
        text_keys = {(r["source"], r["paragraph_index"]) for r in self.texts}
        cont_keys = {(r["source"], r["paragraph_index"]) for r in self.continuations}
        self.assertFalse(text_keys & cont_keys)

    def test_zero_overlap_with_all_training_payloads(self):
        training = _training_paragraphs()
        self.assertTrue(training)
        text_keys = {_normalize_text(r["text"]) for r in self.texts}
        cont_full = {_normalize_text(r["prompt"] + " " + r["target"]) for r in self.continuations}
        self.assertFalse(text_keys & training)
        self.assertFalse(cont_full & training)

    def test_quarantine_no_training_artifact_references_eval_source(self):
        for path in TRAINING_ARTIFACT_FILES:
            with self.subTest(file=path.name):
                self.assertNotIn("frankenstein", path.read_text(encoding="utf-8").lower())

    def test_selection_is_deterministic_and_disjoint_on_synthetic_chapters(self):
        paragraph = "Alpha bravo charlie delta echo. " + " ".join(["word"] * 40)
        chapters = {1: [paragraph] * 40}
        texts, continuations = evalbuild.select_items(chapters)
        self.assertEqual([r["paragraph_index"] for r in texts], [16, 33])
        eligible = [i for i in range(40) if i % 17 != 16]
        expected_cont = [eligible[i] for i in range(0, len(eligible), 9)]
        self.assertEqual([r["paragraph_index"] for r in continuations], expected_cont)
        self.assertEqual(continuations[0]["prompt"], "Alpha bravo charlie delta echo.")


class CorpusQualityAuditTests(unittest.TestCase):
    """Milestone 54 audit: unit checks for the metrics, plus an integration
    check that a fresh audit run reproduces the committed report exactly
    (proving the published figures are reproducible, not hand-written)."""

    def test_tokenize_words_normalizes_curly_apostrophes(self):
        self.assertEqual(audit.tokenize_words("Don’t stop, BELIEVER’S! 123 go."),
                         ["don't", "stop", "believer's", "go"])

    def test_sentence_split_heuristic_on_controlled_text(self):
        text = "First sentence here. Second one follows! Is this third? Yes it is."
        sentences = audit.split_sentences(text)
        self.assertEqual(len(sentences), 4)

    def test_length_stats_nearest_rank(self):
        stats = audit.length_stats([10, 20, 30, 40])
        self.assertEqual(stats, {"count": 4, "min": 10, "mean": 25.0, "median": 20,
                                 "p90": 40, "p99": 40, "max": 40})
        self.assertEqual(audit.length_stats([])["count"], 0)

    def test_exact_duplicates_detected(self):
        items = [audit._item("s", "a.txt", i, t) for i, t in
                 enumerate(["Hello world.", "hello   World.", "Something else entirely."])]
        result = audit.exact_duplicates(items)
        self.assertEqual(result["extra_occurrences"], 1)
        self.assertEqual(result["unique_paragraphs"], 2)
        self.assertEqual(result["examples"][0]["again"]["paragraph_index"], 1)

    def test_near_duplicates_detected_with_shared_shingles(self):
        def tok(prefix, i):
            return f"{prefix}{chr(97 + i // 26)}{chr(97 + i % 26)}"
        base = " ".join(tok("w", i) for i in range(60))
        near = " ".join(tok("w", i) for i in range(58)) + " extra tokens here"
        far = " ".join(tok("x", i) for i in range(60))
        items = [audit._item("s", "a.txt", 0, base),
                 audit._item("s", "a.txt", 1, near),
                 audit._item("s", "a.txt", 2, far)]
        pairs = audit.near_duplicate_pairs(items, threshold=0.6)
        self.assertEqual(len(pairs), 1)
        self.assertEqual((pairs[0]["a"]["paragraph_index"], pairs[0]["b"]["paragraph_index"]), (0, 1))
        self.assertGreaterEqual(pairs[0]["jaccard"], 0.8)
        # Cross-set mode (eval-vs-training shape): identical text matches, far text does not.
        cross = audit.near_duplicate_pairs(items[:1], items[2:], threshold=0.6)
        self.assertEqual(cross, [])

    def test_committed_report_reproduces_exactly(self):
        committed = json.loads((ROOT / "v1" / "corpus_quality_audit.json").read_text(encoding="utf-8"))
        fresh = audit.build_report(ROOT.parent)
        self.assertEqual(fresh, committed)
        # Spot-check the headline measured figures (also guarding the JSON).
        self.assertEqual(committed["combined"]["documents"], 104)
        self.assertEqual(committed["combined"]["paragraphs"], 4213)
        self.assertEqual(committed["combined"]["words_whitespace"], 231531)
        self.assertEqual(committed["combined"]["vocabulary"]["types"], 10486)
        self.assertEqual(committed["combined"]["exact_duplicates"]["extra_occurrences"], 33)
        self.assertEqual(committed["combined"]["near_duplicates"]["pairs_ge_0.8"], 1)
        self.assertEqual(committed["evaluation_overlap"]["exact_overlap_paragraphs"], 0)
        for stats in committed["sources"].values():
            self.assertTrue(stats["verification"]["pin_regeneration_byte_identical"])
            self.assertEqual(stats["prepared"]["leakage_check"], "passed")
        self.assertFalse(committed["scope_confirmations"]["training_performed"])
        self.assertFalse(committed["scope_confirmations"]["tokenizer_fitted"])


class DataQuality55AAnalysisTests(unittest.TestCase):
    """Milestone 55A is analysis-only: these tests pin the measurement
    helpers and the proposed-variant simulations. Nothing here wires a
    variant into acquisition or preparation."""

    def test_joiner_context_classification(self):
        text = "word\u2060—dash ⸺\u2060shire end\u2060"
        counts = dq55.classify_joiner_contexts(text)
        self.assertEqual(counts["before_em_dash"], 1)
        self.assertEqual(counts["before_alphanumeric"], 1)
        self.assertEqual(counts["end_of_text"], 1)

    def test_joiner_policies(self):
        text = "word\u2060—dash ⸺\u2060shire"
        self.assertEqual(dq55.apply_joiner_policy(text, "retain"), text)
        self.assertEqual(dq55.apply_joiner_policy(text, "remove"), "word—dash ⸺shire")
        self.assertEqual(dq55.apply_joiner_policy(text, "context_aware"),
                         "word—dash ⸺\u2060shire")
        with self.assertRaises(ValueError):
            dq55.apply_joiner_policy(text, "bogus")

    def test_current_extractor_splits_blockquote_siblings_like_reference(self):
        # Milestone 55A finding: the current extractor already flushes at
        # every <p> boundary; sibling <p>s inside <blockquote> are separate
        # paragraphs, identical to ground-truth <p>-span segmentation.
        xhtml = ("<blockquote><p>Dear Madam,</p><p>Body text here.</p>"
                 "<p>Yours, etc.</p></blockquote><p>After.</p>")
        expected = ["Dear Madam,", "Body text here.", "Yours, etc.", "After."]
        self.assertEqual(dq55.current_extract(xhtml), expected)
        self.assertEqual(dq55.reference_p_span_paragraphs(xhtml), expected)

    def test_single_long_source_p_stays_one_paragraph_in_both_extractors(self):
        long_body = " ".join(["word"] * 1500)
        xhtml = f"<blockquote><p>{long_body}</p></blockquote>"
        self.assertEqual(dq55.current_extract(xhtml), [long_body])
        self.assertEqual(dq55.reference_p_span_paragraphs(xhtml), [long_body])

    def test_current_extractor_ignores_non_p_heading_text(self):
        xhtml = ("<html><head><title>XXXV</title></head><body>"
                 "<h2>XXXV</h2><p>Real paragraph text here.</p></body></html>")
        self.assertEqual(dq55.current_extract(xhtml), ["Real paragraph text here."])
        self.assertEqual(dq55.reference_p_span_paragraphs(xhtml),
                         ["Real paragraph text here."])

    def test_merge_adjacent_simulation_recovers_short_dialogue_in_context(self):
        long_para = " ".join(["word"] * 30)
        shorts = ["Hello there friend, how are you?",
                  "I am quite well and thanks to you.",
                  "That is very good news indeed."]
        paras = [long_para] + shorts + [long_para, "Bye now."]
        result = dq55.simulate_merge_adjacent({"chapter-01.txt": paras})
        self.assertEqual(result["groups_passing_current_filter"], 3)
        self.assertEqual(result["paragraphs_recovered"], 5)
        self.assertEqual(result["paragraphs_dropped_tail"], 1)

    def test_committed_analysis_matches_headline_figures(self):
        report = json.loads((ROOT / "v1" / "data_quality_analysis_55a.json").read_text(encoding="utf-8"))
        joiner = report["word_joiner"]
        self.assertEqual(joiner["pride_and_prejudice"]["total_joiners"], 520)
        self.assertEqual(joiner["huckleberry_finn"]["total_joiners"], 984)
        self.assertEqual(joiner["huckleberry_finn"]["context_following_char"],
                         {"before_em_dash": 984})
        self.assertEqual(
            joiner["pride_and_prejudice"]["context_following_char"].get("before_em_dash"), 508)
        blockquote = report["blockquote_extraction"]
        self.assertEqual(blockquote["pride_and_prejudice"]["paragraphs_current_extractor"], 2043)
        self.assertEqual(blockquote["pride_and_prejudice"]["paragraphs_reference_p_spans"], 2043)
        self.assertEqual(blockquote["huckleberry_finn"]["paragraphs_current_extractor"], 2170)
        self.assertEqual(blockquote["huckleberry_finn"]["paragraphs_reference_p_spans"], 2170)
        self.assertTrue(blockquote["pride_and_prejudice"]["paragraph_segmentation_identical"])
        self.assertTrue(blockquote["huckleberry_finn"]["paragraph_segmentation_identical"])
        pp_mega = blockquote["pride_and_prejudice"]["mega_paragraphs_over_1000_words_current"]
        self.assertEqual(len(pp_mega), 2)
        self.assertTrue(all(m["single_source_p"] for m in pp_mega))
        self.assertEqual(blockquote["huckleberry_finn"]["mega_paragraphs_over_1000_words_current"], [])
        filt = report["short_paragraph_filter"]
        self.assertEqual(filt["huckleberry_finn"]["rejected_current"], 825)
        self.assertEqual(filt["pride_and_prejudice"]["rejected_current"], 391)
        self.assertEqual(filt["huckleberry_finn"]["variant_b_merge_adjacent"]["paragraphs_recovered"], 2166)
        self.assertFalse(report["scope_confirmations"]["pipeline_changed"])
        self.assertFalse(report["scope_confirmations"]["tokenizer_fitted"])


class NormalizationPolicy55BTests(unittest.TestCase):
    """Milestone 55B R1 DEFERRED: policy u2060-context-aware-v1 is designed
    and pinned by tests, but wired into nothing. These tests prove the rule,
    including preservation of the 12 intra-word cases, on synthetic text
    and on the committed payloads (read-only)."""

    def test_removes_dash_adjacent_and_preserves_intra_word(self):
        self.assertEqual(normalize_word_joiners("sister\u2060—Elizabeth"), "sister—Elizabeth")
        self.assertEqual(normalize_word_joiners("⸺\u2060shire"), "⸺\u2060shire")
        self.assertEqual(normalize_word_joiners("route\u206066"), "route\u206066")

    def test_removes_before_space_punctuation_and_end_of_text(self):
        self.assertEqual(normalize_word_joiners("word\u2060 next"), "word next")
        self.assertEqual(normalize_word_joiners("word\u2060.next"), "word.next")
        self.assertEqual(normalize_word_joiners("end\u2060"), "end")

    def test_idempotent_and_untouched_without_joiners(self):
        text = "plain text without joiners — dash ⸺shire"
        self.assertEqual(normalize_word_joiners(text), text)
        once = normalize_word_joiners("a\u2060—b ⸺\u2060shire c\u2060")
        self.assertEqual(normalize_word_joiners(once), once)

    def test_context_counts(self):
        counts = joiner_context_counts("a\u2060—b ⸺\u2060shire c\u2060 d\u2060e")
        self.assertEqual(counts, {"total": 4, "removed": 2, "preserved_intra_word": 2})

    def test_committed_payload_inventory_matches_policy_design(self):
        expected = {
            "acquired_dataset/payloads": {"total": 520, "removed": 508, "preserved_intra_word": 12},
            "acquired_dataset/huckleberry-finn/payloads": {"total": 984, "removed": 984,
                                                           "preserved_intra_word": 0},
        }
        for rel, want in expected.items():
            totals = {"total": 0, "removed": 0, "preserved_intra_word": 0}
            for path in sorted((ROOT / "v1" / rel).glob("*.txt")):
                got = joiner_context_counts(path.read_text(encoding="utf-8"))
                for key in totals:
                    totals[key] += got[key]
            self.assertEqual(totals, want, rel)


class MergeAdjacentExperiment55BTests(CorpusFixture):
    """Milestone 55B R3: merge-adjacent grouping is opt-in, default-OFF,
    thresholds unchanged, file-local, fully traceable, and its reports are
    rejected by the prepared-inputs trust boundary."""

    LONG = ("The morning light came slowly over the hills while the whole "
            "village prepared for market day with baskets of bread and "
            "flowers and news from distant towns beyond the river.")
    LONG2 = ("By evening the square had emptied and the lanterns were lit "
             "along the narrow street while families returned home through "
             "the cool air carrying parcels wrapped in brown paper.")

    def _two_file_inputs(self):
        rows, entries = [], []
        for file_name, doc_id, paras in (
                ("doc-a.txt", "doc-a", [self.LONG, "“Good morning!” she said.",
                                        "“And to you,” he replied warmly.", self.LONG2, "Bye now."]),
                ("doc-b.txt", "doc-b", ["“Wait for me!”", self.LONG2])):
            row, entry = self.add_document(file_name, doc_id, paras)
            rows.append(row)
            entries.append(entry)
        return rows, entries

    def test_default_path_unchanged_no_sidecar_no_variant_keys(self):
        rows, entries = self._two_file_inputs()
        out_default, report_default = self.build("out-default", rows, entries)
        out_explicit, report_explicit = self.build("out-explicit", rows, entries,
                                                   merge_adjacent=False)
        def _strip_paths(report):
            report = json.loads(json.dumps(report))
            for stat in report["splits"].values():
                stat.pop("path", None)
            return report
        self.assertEqual(_strip_paths(report_default), _strip_paths(report_explicit))
        for split in ("train", "validation", "test"):
            self.assertEqual((out_default / f"{split}.txt").read_bytes(),
                             (out_explicit / f"{split}.txt").read_bytes())
        self.assertFalse((out_default / "merge_adjacent_provenance.json").exists())
        self.assertEqual(report_default["pipeline"], "LoeLM-V1-dataset")
        self.assertNotIn("preparation_variant", report_default)
        self.assertNotIn("merge_adjacent_experiment", report_default)

    def test_merge_recovers_short_dialogue_in_context_and_drops_tail(self):
        rows, entries = self._two_file_inputs()
        _out, report = self.build("out-merge", rows, entries, merge_adjacent=True)
        stats = report["merge_adjacent_experiment"]
        # doc-a: [LONG] alone, [short, short, LONG2] recovered group, [Bye now.] tail.
        # doc-b: [short, LONG] recovered group.
        self.assertEqual(stats["groups_emitted"], 3)
        self.assertEqual(stats["groups_single_paragraph"], 1)
        self.assertEqual(stats["groups_multi_paragraph"], 2)
        self.assertEqual(stats["paragraphs_in_emitted_groups"], 6)
        self.assertEqual(stats["paragraphs_recovered_below_filter"], 3)
        self.assertEqual(stats["paragraphs_recovered_starting_with_quote"], 3)
        self.assertEqual(stats["paragraphs_dropped_tail"], 1)
        self.assertEqual(report["preparation_variant"], PREPARATION_VARIANT_MERGE_ADJACENT)
        self.assertEqual(report["pipeline"], "LoeLM-V1-dataset-merge-adjacent-experiment")

    def test_never_merges_across_files(self):
        rows, entries = [], []
        row, entry = self.add_document("doc-a.txt", "doc-a",
                                       [self.LONG, "“Hold on,” she called out."])
        rows.append(row); entries.append(entry)
        row, entry = self.add_document("doc-b.txt", "doc-b",
                                       ["“Wait for me!”", self.LONG2])
        rows.append(row); entries.append(entry)
        out, report = self.build("out-merge", rows, entries, merge_adjacent=True)
        provenance = json.loads((out / "merge_adjacent_provenance.json").read_text(encoding="utf-8"))
        records = provenance["records"]
        self.assertEqual(provenance["preparation_variant"], PREPARATION_VARIANT_MERGE_ADJACENT)
        # doc-a tail short dropped (not carried into doc-b); doc-b group local.
        self.assertEqual(report["merge_adjacent_experiment"]["paragraphs_dropped_tail"], 1)
        doc_b = [r for r in records if r["source_doc_id"] == "doc-b"]
        self.assertEqual(len(doc_b), 1)
        self.assertEqual((doc_b[0]["paragraph_start"], doc_b[0]["paragraph_end"]), (0, 1))
        self.assertEqual(doc_b[0]["paragraph_count"], 2)
        self.assertEqual(doc_b[0]["recovered_paragraphs"], 1)

    def test_thresholds_unchanged_tail_never_passes(self):
        # Joined tail stays below BOTH length thresholds (24 chars / 4 words):
        # grouping must not relax the filter to let it through.
        rows, entries = [], []
        row, entry = self.add_document("doc-a.txt", "doc-a",
                                       [self.LONG, "Too short one.", "And two."])
        rows.append(row); entries.append(entry)
        _out, report = self.build("out-merge", rows, entries, merge_adjacent=True)
        stats = report["merge_adjacent_experiment"]
        self.assertEqual(stats["groups_emitted"], 1)
        self.assertEqual(stats["paragraphs_dropped_tail"], 2)
        self.assertEqual(stats["paragraphs_recovered_below_filter"], 0)

    def test_provenance_traceability_and_paragraph_accounting(self):
        rows, entries = self._two_file_inputs()
        out, report = self.build("out-merge", rows, entries, merge_adjacent=True)
        records = json.loads((out / "merge_adjacent_provenance.json").read_text(encoding="utf-8"))["records"]
        stats = report["merge_adjacent_experiment"]
        total_blocks = 5 + 2
        accounted = (stats["paragraphs_in_emitted_groups"]
                     + stats["paragraphs_in_duplicate_rejected_groups"]
                     + stats["paragraphs_dropped_tail"])
        self.assertEqual(accounted, total_blocks)
        self.assertEqual(sum(r["paragraph_count"] for r in records),
                         stats["paragraphs_in_emitted_groups"])
        payload_blocks = {
            "doc-a": [self.LONG, "“Good morning!” she said.", "“And to you,” he replied warmly.",
                      self.LONG2, "Bye now."],
            "doc-b": ["“Wait for me!”", self.LONG2],
        }
        for rec in records:
            joined = "\n\n".join(payload_blocks[rec["source_doc_id"]]
                                 [rec["paragraph_start"]:rec["paragraph_end"] + 1])
            self.assertIsNone(is_low_quality_document(joined))
            self.assertEqual(rec["words"], len(joined.split()))
            self.assertEqual(rec["group_normalized_sha256"],
                             sha256_text(normalize_for_hash(joined)))
            self.assertIn(rec["split"], ("train", "validation", "test"))

    def test_split_assignment_identical_to_standard(self):
        # Note: the set of *contributing* documents per split can differ
        # legitimately (dedup granularity changes with grouping); what must
        # not differ is the per-document split assignment itself, and no
        # document may contribute to two splits in either variant.
        rows, entries = self._two_file_inputs()
        _o1, report_std = self.build("out-std", rows, entries)
        _o2, report_mrg = self.build("out-mrg", rows, entries, merge_adjacent=True)
        for report in (report_std, report_mrg):
            seen: dict[str, str] = {}
            for split in ("train", "validation", "test"):
                for doc_id in report["splits"][split]["document_ids"]:
                    self.assertNotIn(doc_id, seen)
                    seen[doc_id] = split
                    self.assertEqual(split, assign_split(doc_id))

    def test_duplicate_group_rejected_and_counted(self):
        rows, entries = [], []
        for doc_id in ("doc-a", "doc-b"):
            row, entry = self.add_document(f"{doc_id}.txt", doc_id, [self.LONG])
            rows.append(row); entries.append(entry)
        _out, report = self.build("out-merge", rows, entries, merge_adjacent=True)
        stats = report["merge_adjacent_experiment"]
        self.assertEqual(stats["groups_emitted"], 1)
        self.assertEqual(stats["groups_rejected_duplicate"], 1)
        self.assertEqual(stats["paragraphs_in_duplicate_rejected_groups"], 1)
        self.assertEqual(report["rejected_reasons"].get("duplicate_document"), 1)

    def test_experiment_report_rejected_by_trust_boundary_default_accepted(self):
        rows, entries = self.four_split_corpus()
        out_std, _rep = self.build("out-std", rows, entries)
        pin = sha256_hex((out_std / "dataset_report.json").read_bytes())
        splits = verified_splits({"train": out_std / "train.txt",
                                  "validation": out_std / "validation.txt"}, pin)
        self.assertTrue(splits["train"] and splits["validation"])
        out_mrg, _rep2 = self.build("out-mrg", rows, entries, merge_adjacent=True)
        pin_mrg = sha256_hex((out_mrg / "dataset_report.json").read_bytes())
        with self.assertRaises(ValueError):
            verified_splits({"train": out_mrg / "train.txt",
                             "validation": out_mrg / "validation.txt"}, pin_mrg)

    def test_committed_experiment_matches_headline_figures(self):
        report = json.loads((ROOT / "v1" / "preparation_experiment_55b.json").read_text(encoding="utf-8"))
        pp = report["sources"]["pride_and_prejudice"]
        hu = report["sources"]["huckleberry_finn"]
        self.assertTrue(pp["standard_matches_committed_rebuild"])
        self.assertTrue(hu["standard_matches_committed_rebuild"])
        self.assertTrue(pp["merge_paragraph_accounting"]["reconciles"])
        self.assertTrue(hu["merge_paragraph_accounting"]["reconciles"])
        self.assertEqual(pp["merge_adjacent"]["grouping"]["groups_emitted"], 1721)
        self.assertEqual(hu["merge_adjacent"]["grouping"]["groups_emitted"], 1531)
        self.assertEqual(pp["merge_adjacent"]["grouping"]["paragraphs_dropped_tail"], 3)
        self.assertEqual(hu["merge_adjacent"]["grouping"]["paragraphs_dropped_tail"], 4)
        self.assertEqual(report["combined"]["paragraphs_recovered_below_filter"], 1209)
        self.assertEqual(hu["standard"]["leakage_recount"]["cross_split_hash_overlap"], 0)
        self.assertEqual(hu["merge_adjacent"]["leakage_recount"]
                         ["source_documents_in_multiple_splits"], 0)
        self.assertFalse(report["scope_confirmations"]["canonical_preparation_replaced"])
        self.assertFalse(report["scope_confirmations"]["experiment_is_default"])
        self.assertFalse(report["scope_confirmations"]["thresholds_changed"])

    def test_experiment_regenerates_byte_identical(self):
        regenerated = exp55.run_experiment(ROOT.parent)
        committed_json = (ROOT / "v1" / "preparation_experiment_55b.json").read_text(encoding="utf-8")
        self.assertEqual(json.dumps(regenerated, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
                         committed_json)
        committed_md = (ROOT / "v1" / "PREPARATION_EXPERIMENT_55B.md").read_text(encoding="utf-8")
        self.assertEqual(exp55.render_markdown(regenerated), committed_md)


class ProtectedCheckpointTests(unittest.TestCase):
    def test_protected_checkpoint_hashes_are_preserved(self):
        checked = 0
        for path in PROTECTED_CHECKPOINTS:
            if not path.is_file():
                continue
            checked += 1
            with self.subTest(checkpoint=path.name):
                self.assertEqual(sha256_hex(path.read_bytes()),
                                 PROTECTED_CHECKPOINT_SHA256[path.name])
        if not checked:
            self.skipTest("protected checkpoints are not present in this checkout")


if __name__ == "__main__":
    unittest.main()
