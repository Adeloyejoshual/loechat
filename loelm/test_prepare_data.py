import tempfile
import unittest
from pathlib import Path

from data_isolation import EXPERIMENTAL_DATA_ROOT
from prepare_data import normalize_text, prepare_corpus


class PrepareDataTests(unittest.TestCase):
    def test_normalizes_bom_unicode_and_line_endings(self):
        self.assertEqual(
            normalize_text("\ufeffCafe\u0301  \r\n\r\n  Hello   \rWorld"),
            "Café\n\nHello\nWorld",
        )

    def test_removes_project_gutenberg_wrapper(self):
        source = (
            "Project header and license\n"
            "*** START OF THE PROJECT GUTENBERG EBOOK SAMPLE ***\n"
            "The actual book text.\n"
            "*** END OF THE PROJECT GUTENBERG EBOOK SAMPLE ***\n"
            "Trailing license text"
        )
        self.assertEqual(normalize_text(source), "The actual book text.")

    def test_keeps_text_when_gutenberg_markers_are_incomplete(self):
        source = "*** START OF THE PROJECT GUTENBERG EBOOK SAMPLE ***\nKeep this"
        self.assertIn("Keep this", normalize_text(source))

    def test_removes_duplicate_paragraphs_and_preserves_order(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first = root / "first.txt"
            second = root / "second.txt"
            output = root / "corpus.txt"
            first.write_text("Alpha\n\nBeta", encoding="utf-8")
            second.write_text("Beta\n\nGamma", encoding="utf-8")

            summary = prepare_corpus([first, second], output)

            prepared = output.read_text(encoding="utf-8")
            self.assertIn("Alpha\n\nBeta", prepared)
            self.assertIn("Gamma", prepared)
            self.assertEqual(prepared.count("<|document id="), 2)
            self.assertEqual(summary["duplicate_paragraphs_removed"], 1)
            self.assertEqual(summary["paragraphs_kept"], 3)
            self.assertEqual(summary["documents_kept"], 2)
            self.assertEqual(len(summary["output_sha256"]), 64)

    def test_deduplicates_normalized_documents_and_keeps_document_boundary(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            first, duplicate = root / "first.txt", root / "duplicate.txt"
            output = root / "corpus.txt"
            first.write_text("A complete document.\n\nSecond paragraph.", encoding="utf-8")
            duplicate.write_text("  A complete document.  \n\nSecond paragraph.  ", encoding="utf-8")
            summary = prepare_corpus([first, duplicate], output)
            text = output.read_text(encoding="utf-8")
            self.assertEqual(summary["documents_kept"], 1)
            self.assertEqual(summary["duplicate_documents_removed"], 1)
            self.assertEqual(text.count("<|document id="), 1)

    def test_does_not_overwrite_an_input_file(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "source.txt"
            source.write_text("Keep this text", encoding="utf-8")
            with self.assertRaises(ValueError):
                prepare_corpus([source], source)
            self.assertEqual(source.read_text(encoding="utf-8"), "Keep this text")

    def test_directory_scan_finds_nested_text_files_and_skips_other_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            nested = root / "nested"
            nested.mkdir()
            (root / "a.txt").write_text("First", encoding="utf-8")
            (nested / "b.txt").write_text("Second", encoding="utf-8")
            (nested / "ignore.md").write_text("Not included", encoding="utf-8")
            output = root / "out" / "corpus.txt"

            summary = prepare_corpus([root], output)

            self.assertEqual(summary["input_files"], 2)
            prepared = output.read_text(encoding="utf-8")
            self.assertIn("First", prepared)
            self.assertIn("Second", prepared)
            self.assertEqual(prepared.count("<|document id="), 2)

    def test_refuses_experimental_directory_during_production_preparation(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "prepared.txt"
            with self.assertRaisesRegex(ValueError, "experimental-only directory"):
                prepare_corpus([EXPERIMENTAL_DATA_ROOT], output)
            self.assertFalse(output.exists())

    def test_enforces_total_input_byte_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.txt"
            source.write_text("12345", encoding="utf-8")
            with self.assertRaises(ValueError):
                prepare_corpus([source], root / "output.txt", max_bytes=4)


if __name__ == "__main__":
    unittest.main()
