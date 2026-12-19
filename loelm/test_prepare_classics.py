import json
import tempfile
import unittest
from pathlib import Path

from prepare_classics import build_corpora


class PrepareClassicsTests(unittest.TestCase):
    def _corpus(self, root: Path):
        (root / "books" / "en-AU" / "Writer").mkdir(parents=True)
        (root / "books" / "en-CA" / "Writer").mkdir(parents=True)
        (root / "books" / "en-GB" / "Writer").mkdir(parents=True)
        (root / "LICENSE-CONTENT.md").write_text(
            "CC0 1.0. Every work is public domain in the United States.", encoding="utf-8"
        )
        books = []
        for locale, title, content in (
            ("en-AU", "Train One", "First novel text."),
            ("en-CA", "Anne of Green Gables", "Held-out book text."),
            ("en-GB", "Train Two", "Second novel text."),
        ):
            path = Path("books") / locale / "Writer" / f"{title}.md"
            absolute = root / path
            absolute.parent.mkdir(parents=True, exist_ok=True)
            absolute.write_text(
                f"---\ntitle: {title}\nauthor: Writer\nlanguage: {locale}\n---\n{content}\n",
                encoding="utf-8",
            )
            books.append({"locale": locale, "title": title, "author": "Writer",
                          "year": 1900, "path": path.as_posix()})
        (root / "manifest.json").write_text(json.dumps({"books": books}), encoding="utf-8")

    def test_splits_entire_work_and_writes_provenance_and_hashes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "source"
            root.mkdir()
            self._corpus(root)
            output = Path(directory) / "out"
            report = build_corpora(root, output)
            self.assertIn("First novel text.", (output / "training.txt").read_text())
            self.assertIn("Second novel text.", (output / "training.txt").read_text())
            self.assertNotIn("Held-out book text.", (output / "training.txt").read_text())
            self.assertEqual((output / "test.txt").read_text().strip(), "Held-out book text.")
            self.assertEqual(report["test"]["input_files"], 1)
            saved = json.loads((output / "corpus_report.json").read_text())
            self.assertEqual(len(saved["training_sha256"]), 64)
            self.assertEqual(len(saved["test_sha256"]), 64)

    def test_rejects_unreviewed_license(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            self._corpus(root)
            (root / "LICENSE-CONTENT.md").write_text("All rights reserved", encoding="utf-8")
            with self.assertRaises(ValueError):
                build_corpora(root, root / "out")


if __name__ == "__main__":
    unittest.main()
