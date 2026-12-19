import tempfile
import unittest
from pathlib import Path

from prepare_data import normalize_text, prepare_corpus


class PrepareDataTests(unittest.TestCase):
    def test_normalizes_bom_unicode_and_line_endings(self):
        self.assertEqual(
            normalize_text("\ufeffCafe\u0301  \r\n\r\n  Hello   \rWorld"),
            "Café\n\nHello\nWorld",
        )

    def test_removes_project_gutenberg_wrapper(self):
        source = (
            "Project header and license\\n"
            "*** START OF THE PROJECT GUTENBERG EBOOK SAMPLE ***\\n"
            "The actual book text.\\n"
            "*** END OF THE PROJECT GUTENBERG EBOOK SAMPLE ***\\n"
            "Trailing license text"
        )
        self.assertEqual(normalize_text(source), "The actual book text.")

    def test_keeps_text_when_gutenberg_markers_are_incomplete(self):
        source = "*** START OF THE PROJECT GUTENBERG EBOOK SAMPLE ***\\nKeep this"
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

            self.assertEqual(output.read_text(encoding="utf-8"), "Alpha\n\nBeta\n\nGamma\n")
            self.assertEqual(summary["duplicate_paragraphs_removed"], 1)
            self.assertEqual(summary["paragraphs_kept"], 3)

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
            self.assertEqual(output.read_text(encoding="utf-8"), "First\n\nSecond\n")

    def test_enforces_total_input_byte_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "source.txt"
            source.write_text("12345", encoding="utf-8")
            with self.assertRaises(ValueError):
                prepare_corpus([source], root / "output.txt", max_bytes=4)


if __name__ == "__main__":
    unittest.main()
