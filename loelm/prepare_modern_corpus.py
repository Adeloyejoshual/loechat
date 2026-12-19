"""Prepare a licensed, deduplicated modern English pretraining corpus for LoeLM.

All sources are pinned to verified GitHub commit SHAs with checked licenses
(CC0-1.0 / US Public Domain, CC-BY-4.0, or CC-BY-3.0) permitting commercial reuse
with attribution. Non-commercial datasets (e.g., OpenStax CC BY-NC-SA, Pro Git,
Alpaca, LIMA) are intentionally excluded.

Splits are strictly document-level (for prose) and conversation_id-level (for
Taskmaster dialogs) so no document or conversation ever leaks across train,
validation, and test sets.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
import subprocess
import unicodedata
import zipfile
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class SourceSpec:
    slug: str
    repo: str
    branch: str
    commit_sha: str
    license_id: str
    attribution: str
    kind: str  # "markdown_prose" | "taskmaster_json"
    include_substrings: tuple[str, ...] = ()
    exclude_substrings: tuple[str, ...] = ()
    commercial_use: bool = True


GLOBAL_EXCLUDE_SUBSTRINGS = (
    "/.github/", "pull_request_template", "issue_template", "contributing",
    "code_of_conduct", "code-of-conduct", "license", "changelog", "404",
    "search.md", "redirect", "security.md", "maintainers",
)

VERIFIED_SOURCES: tuple[SourceSpec, ...] = (
    SourceSpec(
        slug="the-turing-way",
        repo="the-turing-way/the-turing-way",
        branch="main",
        commit_sha="abfcc286b9b66694695a81002b88ae1a7b574f39",
        license_id="CC-BY-4.0",
        attribution="The Turing Way Community (CC BY 4.0).",
        kind="markdown_prose",
        include_substrings=("book/website/",),
        exclude_substrings=(
            "/translation/", "/_build/", "/templates/", "/contributors/",
            "all-contributors", "bibliography", "collaborators", "glossary",
            "license.md", "code-of-conduct", "changelog", "style-guide",
        ),
    ),
    SourceSpec(
        slug="gsa-plainlanguage",
        repo="GSA/plainlanguage.gov",
        branch="main",
        commit_sha="fd7694740f19c0ed20ed71c2dd1dc92699e920fa",
        license_id="CC0-1.0",
        attribution="U.S. General Services Administration, plainlanguage.gov (Public Domain / CC0 1.0).",
        kind="markdown_prose",
        include_substrings=("_pages/",),
        exclude_substrings=("404.md", "search.md", "redirect", "license"),
    ),
    SourceSpec(
        slug="18f-content-guide",
        repo="18F/content-guide",
        branch="18f-pages",
        commit_sha="1b1723d3d5b8f91d92c16487c88b56265dc0ec3a",
        license_id="CC0-1.0",
        attribution="18F / U.S. General Services Administration (Public Domain / CC0 1.0).",
        kind="markdown_prose",
        exclude_substrings=("license", "contributing", "code_of_conduct", "404", "readme.md"),
    ),
    SourceSpec(
        slug="18f-methods",
        repo="18F/methods",
        branch="main",
        commit_sha="6628c6f090ff20ad32ae81e25f2743d33e82292d",
        license_id="CC0-1.0",
        attribution="18F Methods / U.S. GSA (Public Domain / CC0 1.0).",
        kind="markdown_prose",
        exclude_substrings=("license", "contributing", "code_of_conduct", "readme.md"),
    ),
    SourceSpec(
        slug="18f-ux-guide",
        repo="18F/ux-guide",
        branch="main",
        commit_sha="e6698db059b46f84bc97e600935e334a945b2cc5",
        license_id="CC0-1.0",
        attribution="18F UX Guide / U.S. GSA (Public Domain / CC0 1.0).",
        kind="markdown_prose",
        exclude_substrings=("license", "contributing", "code_of_conduct", "readme.md"),
    ),
    SourceSpec(
        slug="18f-accessibility",
        repo="18F/accessibility",
        branch="18f-pages",
        commit_sha="481ba7ff8101e2b48b4de8b31345212215aa1589",
        license_id="CC0-1.0",
        attribution="18F Accessibility Guide / U.S. GSA (Public Domain / CC0 1.0).",
        kind="markdown_prose",
        exclude_substrings=("license", "contributing", "code_of_conduct", "readme.md"),
    ),
    SourceSpec(
        slug="carpentries-instructor",
        repo="carpentries/instructor-training",
        branch="main",
        commit_sha="de88d17a318fe936be9ddadd5d070b496c110f30",
        license_id="CC-BY-4.0",
        attribution="The Carpentries Instructor Training (CC BY 4.0).",
        kind="markdown_prose",
        include_substrings=("episodes/", "learners/", "instructors/"),
        exclude_substrings=("license", "reference.md", "setup.md"),
    ),
    SourceSpec(
        slug="swcarpentry-shell-novice",
        repo="swcarpentry/shell-novice",
        branch="main",
        commit_sha="d9a25b64b8e71ea4ddfb962eebb60659d2719625",
        license_id="CC-BY-4.0",
        attribution="Software Carpentry shell-novice (CC BY 4.0).",
        kind="markdown_prose",
        include_substrings=("episodes/", "learners/"),
        exclude_substrings=("license", "reference.md", "setup.md"),
    ),
    SourceSpec(
        slug="swcarpentry-git-novice",
        repo="swcarpentry/git-novice",
        branch="main",
        commit_sha="13568b4aa711cc24ee1373075d0b8a00abf0b453",
        license_id="CC-BY-4.0",
        attribution="Software Carpentry git-novice (CC BY 4.0).",
        kind="markdown_prose",
        include_substrings=("episodes/", "learners/"),
        exclude_substrings=("license", "reference.md", "setup.md"),
    ),
    SourceSpec(
        slug="swcarpentry-python-inflammation",
        repo="swcarpentry/python-novice-inflammation",
        branch="main",
        commit_sha="c3708dae3c6db02d0a6b59c8edd8548737413aa2",
        license_id="CC-BY-4.0",
        attribution="Software Carpentry python-novice-inflammation (CC BY 4.0).",
        kind="markdown_prose",
        include_substrings=("episodes/", "learners/"),
        exclude_substrings=("license", "reference.md", "setup.md"),
    ),
    SourceSpec(
        slug="swcarpentry-python-gapminder",
        repo="swcarpentry/python-novice-gapminder",
        branch="main",
        commit_sha="f0a25e447b0eb90672fc63f56ccc06b6f718dee8",
        license_id="CC-BY-4.0",
        attribution="Software Carpentry python-novice-gapminder (CC BY 4.0).",
        kind="markdown_prose",
        include_substrings=("episodes/", "learners/"),
        exclude_substrings=("license", "reference.md", "setup.md"),
    ),
    SourceSpec(
        slug="datacarpentry-python-ecology",
        repo="datacarpentry/python-ecology-lesson",
        branch="main",
        commit_sha="535175e8d5e9dc94a2b75bc3f95fcd0e1aeae313",
        license_id="CC-BY-4.0",
        attribution="Data Carpentry python-ecology-lesson (CC BY 4.0).",
        kind="markdown_prose",
        include_substrings=("episodes/", "learners/"),
        exclude_substrings=("license", "reference.md", "setup.md"),
    ),
    SourceSpec(
        slug="datacarpentry-sql-ecology",
        repo="datacarpentry/sql-ecology-lesson",
        branch="main",
        commit_sha="f04d588e3f2c2bb2169b1b1b3473cd6daaadb317",
        license_id="CC-BY-4.0",
        attribution="Data Carpentry sql-ecology-lesson (CC BY 4.0).",
        kind="markdown_prose",
        include_substrings=("episodes/", "learners/"),
        exclude_substrings=("license", "reference.md", "setup.md"),
    ),
    SourceSpec(
        slug="datacarpentry-r-socialsci",
        repo="datacarpentry/r-socialsci",
        branch="main",
        commit_sha="6631734216e6d6d80daf55dcf37de57a7a3c40f5",
        license_id="CC-BY-4.0",
        attribution="Data Carpentry r-socialsci (CC BY 4.0).",
        kind="markdown_prose",
        include_substrings=("episodes/", "learners/"),
        exclude_substrings=("license", "reference.md", "setup.md"),
    ),
    SourceSpec(
        slug="librarycarpentry-overview",
        repo="librarycarpentry/lc-overview",
        branch="main",
        commit_sha="2d0ac2f105e8d41f8569d3b0cdb76e8ed560c2b4",
        license_id="CC-BY-4.0",
        attribution="Library Carpentry lc-overview (CC BY 4.0).",
        kind="markdown_prose",
        include_substrings=("episodes/", "learners/"),
        exclude_substrings=("license", "reference.md", "setup.md"),
    ),
    SourceSpec(
        slug="google-styleguide",
        repo="google/styleguide",
        branch="gh-pages",
        commit_sha="c0dac57f2c52b7ddd228d5ffdf4040436f4d8880",
        license_id="CC-BY-3.0",
        attribution="Google Style Guides (CC BY 3.0).",
        kind="markdown_prose",
        include_substrings=("docguide/",),
        exclude_substrings=("license", "readme.md"),
    ),
    SourceSpec(
        slug="google-taskmaster",
        repo="google-research-datasets/Taskmaster",
        branch="master",
        commit_sha="d92cb6af3005f1dc09c39e75e7daf4a04905e00b",
        license_id="CC-BY-4.0",
        attribution="Google LLC Taskmaster-1, Taskmaster-2, Taskmaster-4 (CC BY 4.0).",
        kind="taskmaster_json",
    ),
)

FRONTMATTER_RE = re.compile(r"^---\s*\n.*?\n---\s*\n", re.DOTALL)
FENCED_CODE_RE = re.compile(r"```.*?```|~~~.*?~~~", re.DOTALL)
HTML_COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
LIQUID_RE = re.compile(r"\{%.*?%\}|\{\{.*?\}\}", re.DOTALL)
MYST_DIRECTIVE_RE = re.compile(r"^\s*:::+.*$", re.MULTILINE)
ATTR_LIST_RE = re.compile(r"\{[:.#][^}\n]{1,80}\}")
IMG_RE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]*\)")
REF_LINK_RE = re.compile(r"\[([^\]]+)\]\[[^\]]*\]")
REF_DEF_RE = re.compile(r"^\s*\[[^\]]+\]:\s*\S+.*$", re.MULTILINE)
MYST_ROLE_RE = re.compile(r"\{(?:ref|doc|term|cite|numref|eq|sub|sup)\}`([^`]+)`")
URL_RE = re.compile(r"https?://\S+")
HTML_TAG_RE = re.compile(r"<[^>]+>")
HEADING_HASH_RE = re.compile(r"^#{1,6}\s+", re.MULTILINE)
BLOCKQUOTE_RE = re.compile(r"^>+\s?", re.MULTILINE)
TABLE_ROW_RE = re.compile(r"^\s*\|.*\|\s*$")
BADGE_LINE_RE = re.compile(r"^\s*[\[\]!#*_-]{3,}\s*$")
MULTI_SPACE_RE = re.compile(r"[ \t]+")
MULTI_NEWLINE_RE = re.compile(r"\n{3,}")

ASCII_TRANSLATIONS = str.maketrans({
    "\u2018": "'",
    "\u2019": "'",
    "\u201c": '"',
    "\u201d": '"',
    "\u2013": "-",
    "\u2014": " - ",
    "\u2026": "...",
    "\u00a0": " ",
    "\u200b": "",
    "\ufeff": "",
})

REJECTED_SOURCES_SUMMARY = (
    {"repo": "openstax/osbooks-*", "license": "CC-BY-NC-SA-4.0", "reason": "Non-commercial restriction"},
    {"repo": "progit/progit2", "license": "CC-BY-NC-SA-3.0", "reason": "Non-commercial restriction"},
    {"repo": "facebookresearch/LIMA", "license": "CC-BY-NC-SA-4.0", "reason": "Non-commercial restriction"},
    {"repo": "tatsu-lab/stanford_alpaca", "license": "CC-BY-NC-4.0", "reason": "Non-commercial restriction"},
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def assign_split(key: str, val_ratio: float = 0.075, test_ratio: float = 0.075) -> str:
    """Deterministic whole-document/conversation hash split."""
    if not (0.0 < val_ratio < 0.4 and 0.0 < test_ratio < 0.4 and val_ratio + test_ratio < 0.5):
        raise ValueError("Invalid split ratios.")
    bucket = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16) / float(0x100000000)
    if bucket < test_ratio:
        return "test"
    if bucket < test_ratio + val_ratio:
        return "val"
    return "train"


def normalize_ascii(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).translate(ASCII_TRANSLATIONS)
    return text.replace("\r\n", "\n").replace("\r", "\n")


def clean_markdown_prose(raw: str) -> str:
    """Convert markdown/RMarkdown prose into clean, natural English paragraphs."""
    text = normalize_ascii(raw)
    text = FRONTMATTER_RE.sub("", text)
    text = HTML_COMMENT_RE.sub(" ", text)
    text = FENCED_CODE_RE.sub("\n\n", text)
    text = LIQUID_RE.sub(" ", text)
    text = MYST_DIRECTIVE_RE.sub("", text)
    text = IMG_RE.sub("", text)
    text = REF_DEF_RE.sub("", text)
    text = MYST_ROLE_RE.sub(lambda m: m.group(1).split("<")[0].strip(), text)
    text = LINK_RE.sub(r"\1", text)
    text = REF_LINK_RE.sub(r"\1", text)
    text = URL_RE.sub("", text)
    text = re.sub(r"\(\s*\)", "", text)
    text = HTML_TAG_RE.sub(" ", text)
    text = ATTR_LIST_RE.sub("", text)
    text = HEADING_HASH_RE.sub("", text)
    text = BLOCKQUOTE_RE.sub("", text)
    # Remove inline markdown emphasis, escaped punctuation, and backticks while keeping words.
    text = re.sub(r"\\([.*_#\-()[\]])", r"\1", text)
    text = re.sub(r"(?<!\w)_([^_\n]{1,60})_(?!\w)", r"\1", text)
    text = text.replace("`", "").replace("**", "").replace("__", "")

    paragraphs: list[str] = []
    current: list[str] = []

    def flush() -> None:
        if not current:
            return
        joined = " ".join(current)
        joined = MULTI_SPACE_RE.sub(" ", joined).strip()
        if _is_clean_prose_paragraph(joined):
            paragraphs.append(joined)
        current.clear()

    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            flush()
            continue
        if TABLE_ROW_RE.match(stripped) or BADGE_LINE_RE.match(stripped):
            flush()
            continue
        # Drop pure directive/YAML option lines like ":name: foo" or "{: .solution}".
        if stripped.startswith(":") and stripped.count(":") >= 2 and len(stripped) < 90:
            continue
        if re.match(r"^(?:layout|title|permalink|redirect_from|teaching|exercises|questions|objectives|keypoints)\s*:", stripped):
            continue
        # Convert bullet prefix to clean sentence line boundary.
        if re.match(r"^[-*+]\s+", stripped):
            flush()
            stripped = re.sub(r"^[-*+]\s+", "- ", stripped)
        elif re.match(r"^\d+\.\s+", stripped):
            flush()
        current.append(stripped)
    flush()

    cleaned = "\n\n".join(paragraphs)
    return MULTI_NEWLINE_RE.sub("\n\n", cleaned).strip()


def _is_clean_prose_paragraph(paragraph: str) -> bool:
    if len(paragraph) < 35:
        return False
    # Filter overly symbol-dense code/markup fragments.
    alpha = sum(ch.isalpha() for ch in paragraph)
    if alpha / max(len(paragraph), 1) < 0.62:
        return False
    if paragraph.count("{") + paragraph.count("}") >= 3:
        return False
    words = paragraph.split()
    if len(words) < 6:
        return False
    # Reject raw bibliography/citation lines and repository PR templates.
    low = paragraph.lower()
    if low.startswith(("please cite", "doi:", "isbn:", "@article", "@inproceedings", "reminders (delete")):
        return False
    if "before submitting your pull request" in low or "submitting a pull request" in low:
        return False
    return True


def _normalize_dedup_key(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def download_source(spec: SourceSpec, sources_dir: Path) -> Path:
    extract_dir = sources_dir / spec.slug
    if extract_dir.exists():
        return extract_dir
    sources_dir.mkdir(parents=True, exist_ok=True)
    zip_path = sources_dir / f"{spec.slug}.zip"
    url = f"https://codeload.github.com/{spec.repo}/zip/{spec.commit_sha}"
    subprocess.run(
        ["curl", "--fail", "--location", "--silent", "--show-error", "--retry", "3", url, "--output", str(zip_path)],
        check=True,
    )
    keep_exts = {".md", ".rmd", ".txt", ".json"}
    with zipfile.ZipFile(zip_path) as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            ext = Path(member.filename).suffix.lower()
            base = Path(member.filename).name.lower()
            if ext in keep_exts or base in ("license", "license.md", "readme.md"):
                zf.extract(member, extract_dir)
    zip_path.unlink()
    return extract_dir


def collect_markdown_docs(spec: SourceSpec, source_dir: Path) -> list[tuple[str, str]]:
    docs: list[tuple[str, str]] = []
    for path in sorted(source_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".md", ".rmd"}:
            continue
        rel = str(path.relative_to(source_dir)).replace("\\", "/")
        low = rel.lower()
        if spec.include_substrings and not any(sub in low for sub in spec.include_substrings):
            continue
        if any(sub in low for sub in GLOBAL_EXCLUDE_SUBSTRINGS) or any(sub in low for sub in spec.exclude_substrings):
            continue
        raw = path.read_text(encoding="utf-8", errors="replace")
        cleaned = clean_markdown_prose(raw)
        if len(cleaned) < 200:
            continue
        docs.append((f"{spec.slug}/{rel}", cleaned))
    return docs


def _clean_utterance(text: str) -> str:
    text = normalize_ascii(text)
    text = MULTI_SPACE_RE.sub(" ", text.replace("\n", " ")).strip()
    return text


def _domain_from_tm1(instruction_id: str) -> str:
    low = (instruction_id or "").lower()
    for prefix in ("pizza", "auto", "restaurant", "coffee", "movie", "uber", "lyft", "ride"):
        if prefix in low:
            return "ride-share" if prefix in ("uber", "lyft", "ride") else prefix
    return low.split("-")[0] if low else "general"


def collect_taskmaster_dialogs(source_dir: Path) -> list[dict]:
    """Load verified CC-BY-4.0 Taskmaster-1 and Taskmaster-2 dialogs cleanly.

    TM-3 (single-domain movie tickets, 23k) is omitted so movie ticketing does
    not overwhelm everyday domain diversity; TM-4 (coffee, CC-BY-4.0) is sampled
    lightly alongside TM-1/TM-2 domains.
    """
    dialogs: list[dict] = []
    tm_root_candidates = list(source_dir.glob("Taskmaster-*"))
    if not tm_root_candidates:
        raise FileNotFoundError(f"Taskmaster archive root not found under {source_dir}")
    tm_root = tm_root_candidates[0]

    json_specs: list[tuple[Path, str, str | None]] = [
        (tm_root / "TM-1-2019" / "self-dialogs.json", "tm1-self", None),
        (tm_root / "TM-1-2019" / "woz-dialogs.json", "tm1-woz", None),
    ]
    tm2_dir = tm_root / "TM-2-2020" / "data"
    if tm2_dir.is_dir():
        for path in sorted(tm2_dir.glob("*.json")):
            json_specs.append((path, "tm2", path.stem))
    tm4_file = tm_root / "TM-4-2024" / "data" / "data_00.json"
    if tm4_file.is_file():
        json_specs.append((tm4_file, "tm4", "coffee-order"))

    seen_ids: set[str] = set()
    seen_texts: set[str] = set()
    for path, release, fixed_domain in json_specs:
        if not path.is_file():
            continue
        rows = json.loads(path.read_text(encoding="utf-8", errors="replace"))
        for row in rows:
            cid = str(row.get("conversation_id", "")).strip()
            if not cid:
                continue
            unique_id = f"{release}:{cid}"
            if unique_id in seen_ids:
                continue
            turns: list[dict[str, str]] = []
            for utt in row.get("utterances", []):
                speaker_raw = str(utt.get("speaker", "")).upper()
                if speaker_raw not in ("USER", "ASSISTANT"):
                    continue
                text = _clean_utterance(str(utt.get("text", "")))
                if not text or len(text) > 500:
                    continue
                role = "User" if speaker_raw == "USER" else "Assistant"
                # Merge consecutive same-speaker utterances cleanly.
                if turns and turns[-1]["role"] == role:
                    turns[-1]["text"] = f"{turns[-1]['text']} {text}".strip()
                else:
                    turns.append({"role": role, "text": text})
            # Ensure starts with User and has >= 2 turns (at least one exchange).
            while turns and turns[0]["role"] != "User":
                turns.pop(0)
            if len(turns) < 2 or not any(t["role"] == "Assistant" for t in turns):
                continue
            if len(turns) > 16:
                turns = turns[:16]
            canonical = " | ".join(f"{t['role']}:{t['text']}" for t in turns)
            dedup_key = _normalize_dedup_key(canonical)
            if len(dedup_key) < 20 or dedup_key in seen_texts:
                continue
            seen_ids.add(unique_id)
            seen_texts.add(dedup_key)
            domain = fixed_domain or _domain_from_tm1(str(row.get("instruction_id", "")))
            dialogs.append({
                "conversation_id": unique_id,
                "source": "google-taskmaster",
                "release": release,
                "domain": domain,
                "license": "CC-BY-4.0",
                "turns": turns,
            })
    return dialogs


def format_dialog_block(turns: Iterable[dict[str, str]]) -> str:
    return "\n".join(f"{t['role']}: {t['text']}" for t in turns)


def build_modern_corpus(
    sources_dir: Path,
    output_dir: Path,
    classics_train_path: Path | None,
    *,
    download: bool = False,
    max_tm_pretrain_per_domain: int = 450,
    classics_max_chars: int = 600_000,
    seed: int = 42,
) -> dict:
    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    tm_split_dir = output_dir / "taskmaster_splits"
    tm_split_dir.mkdir(parents=True, exist_ok=True)

    prose_splits: dict[str, list[str]] = {"train": [], "val": [], "test": []}
    seen_doc_hashes: set[str] = set()
    seen_para_hashes: set[str] = set()
    source_reports: list[dict] = []

    duplicate_docs = 0
    duplicate_paras = 0

    for spec in VERIFIED_SOURCES:
        if spec.kind != "markdown_prose":
            continue
        source_dir = download_source(spec, sources_dir) if download else sources_dir / spec.slug
        if not source_dir.exists():
            raise FileNotFoundError(f"Missing local source directory {source_dir}; rerun with --download.")
        raw_docs = collect_markdown_docs(spec, source_dir)
        kept_docs = 0
        kept_chars = 0
        split_counts: Counter[str] = Counter()
        for doc_id, text in raw_docs:
            doc_key = _normalize_dedup_key(text)
            if not doc_key or doc_key in seen_doc_hashes:
                duplicate_docs += 1
                continue
            seen_doc_hashes.add(doc_key)
            # Paragraph-level dedup prevents repeated site notices/footers from leaking across splits.
            unique_paras: list[str] = []
            for para in text.split("\n\n"):
                p_key = _normalize_dedup_key(para)
                if not p_key:
                    continue
                if p_key in seen_para_hashes:
                    duplicate_paras += 1
                    continue
                seen_para_hashes.add(p_key)
                unique_paras.append(para)
            if not unique_paras:
                continue
            deduped = "\n\n".join(unique_paras)
            if len(deduped) < 160:
                continue
            split = assign_split(doc_id)
            prose_splits[split].append(deduped)
            split_counts[split] += 1
            kept_docs += 1
            kept_chars += len(deduped)
        source_reports.append({
            **asdict(spec),
            "raw_docs": len(raw_docs),
            "kept_docs": kept_docs,
            "kept_chars": kept_chars,
            "splits": dict(split_counts),
        })

    # Write pure modern prose splits (used for Benchmark 1: English Quality).
    prose_hashes: dict[str, str] = {}
    prose_chars: dict[str, int] = {}
    for split in ("train", "val", "test"):
        rng.shuffle(prose_splits[split])
        out_path = output_dir / f"modern_prose_{split}.txt"
        body = "\n\n".join(prose_splits[split]).strip() + "\n"
        out_path.write_text(body, encoding="utf-8")
        prose_hashes[split] = sha256_file(out_path)
        prose_chars[split] = len(body)

    # Taskmaster dialogs: strictly split by conversation_id BEFORE pretraining mix.
    tm_spec = next(s for s in VERIFIED_SOURCES if s.slug == "google-taskmaster")
    tm_dir = download_source(tm_spec, sources_dir) if download else sources_dir / tm_spec.slug
    dialogs = collect_taskmaster_dialogs(tm_dir)
    tm_splits: dict[str, list[dict]] = {"train": [], "val": [], "test": []}
    tm_domain_counts: dict[str, Counter[str]] = {s: Counter() for s in ("train", "val", "test")}
    for dlg in dialogs:
        split = assign_split(dlg["conversation_id"])
        tm_splits[split].append(dlg)
        tm_domain_counts[split][dlg["domain"]] += 1

    tm_hashes: dict[str, str] = {}
    for split in ("train", "val", "test"):
        out_path = tm_split_dir / f"{split}.jsonl"
        with out_path.open("w", encoding="utf-8") as handle:
            for row in tm_splits[split]:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        tm_hashes[split] = sha256_file(out_path)

    source_reports.append({
        **asdict(tm_spec),
        "kept_dialogs": len(dialogs),
        "splits": {s: len(tm_splits[s]) for s in ("train", "val", "test")},
        "domains_train": dict(tm_domain_counts["train"]),
    })

    # Build balanced pretraining mix (~70% modern prose, ~25% Taskmaster everyday dialogue,
    # ~5% classics training slice for narrative fluency; classics test.txt stays strictly untouched).
    def sample_tm_blocks(split: str, cap_per_domain: int) -> list[str]:
        by_domain: dict[str, list[dict]] = defaultdict(list)
        for d in tm_splits[split]:
            by_domain[d["domain"]].append(d)
        selected: list[str] = []
        for domain in sorted(by_domain):
            pool = by_domain[domain]
            rng.shuffle(pool)
            for row in pool[:cap_per_domain]:
                selected.append(format_dialog_block(row["turns"]))
        return selected

    tm_pretrain_train = sample_tm_blocks("train", max_tm_pretrain_per_domain)
    tm_pretrain_val = sample_tm_blocks("val", max(30, max_tm_pretrain_per_domain // 10))
    tm_pretrain_test = sample_tm_blocks("test", max(30, max_tm_pretrain_per_domain // 10))

    # Optional small slice of classics training.txt (NEVER touches classics/test.txt!).
    classics_slice = ""
    if classics_train_path and classics_train_path.is_file() and classics_max_chars > 0:
        full_classics = normalize_ascii(classics_train_path.read_text(encoding="utf-8", errors="replace"))
        # Sample whole paragraphs from evenly spaced positions across the training file.
        paras = [p.strip() for p in full_classics.split("\n\n") if len(p.strip()) >= 80]
        if paras:
            rng.shuffle(paras)
            picked: list[str] = []
            total = 0
            for para in paras:
                if total + len(para) > classics_max_chars:
                    break
                picked.append(para)
                total += len(para) + 2
            classics_slice = "\n\n".join(picked)

    pretrain_blocks = {
        "train": list(prose_splits["train"]) + tm_pretrain_train + ([classics_slice] if classics_slice else []),
        "val": list(prose_splits["val"]) + tm_pretrain_val,
        "test": list(prose_splits["test"]) + tm_pretrain_test,
    }
    pretrain_hashes: dict[str, str] = {}
    pretrain_chars: dict[str, int] = {}
    for split, blocks in pretrain_blocks.items():
        rng.shuffle(blocks)
        body = "\n\n".join(b.strip() for b in blocks if b.strip()).strip() + "\n"
        out_path = output_dir / f"pretrain_{split}.txt"
        out_path.write_text(body, encoding="utf-8")
        pretrain_hashes[split] = sha256_file(out_path)
        pretrain_chars[split] = len(body)

    # Confirm exact Taskmaster conversation_id disjointness across splits.
    tm_ids = {s: {r["conversation_id"] for r in tm_splits[s]} for s in ("train", "val", "test")}
    assert tm_ids["train"].isdisjoint(tm_ids["val"])
    assert tm_ids["train"].isdisjoint(tm_ids["test"])
    assert tm_ids["val"].isdisjoint(tm_ids["test"])

    tm_pretrain_train_chars = sum(len(b) for b in tm_pretrain_train)
    manifest = {
        "seed": seed,
        "duplicate_docs_removed": duplicate_docs,
        "duplicate_paragraphs_removed": duplicate_paras,
        "prose_chars": prose_chars,
        "prose_sha256": prose_hashes,
        "taskmaster_split_counts": {s: len(tm_splits[s]) for s in ("train", "val", "test")},
        "taskmaster_split_sha256": tm_hashes,
        "pretrain_mix_train_chars": {
            "modern_prose": prose_chars["train"],
            "taskmaster_dialogue": tm_pretrain_train_chars,
            "classics_training_slice": len(classics_slice),
        },
        "pretrain_mix_train_shares": {
            "modern_prose": round(prose_chars["train"] / max(pretrain_chars["train"], 1), 4),
            "taskmaster_dialogue": round(tm_pretrain_train_chars / max(pretrain_chars["train"], 1), 4),
            "classics_training_slice": round(len(classics_slice) / max(pretrain_chars["train"], 1), 4),
        },
        "pretrain_chars": pretrain_chars,
        "pretrain_sha256": pretrain_hashes,
        "sources": source_reports,
        "rejected_non_commercial_sources": list(REJECTED_SOURCES_SUMMARY),
        "optional_ci_sources_not_fetched_locally": [
            {"id": "databricks/databricks-dolly-15k", "license": "CC-BY-SA-3.0", "host": "huggingface.co"},
            {"id": "OpenAssistant/oasst1", "license": "Apache-2.0", "host": "huggingface.co"},
        ],
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sources-dir", type=Path, default=Path("loelm/data/modern_sources"))
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/data/modern"))
    parser.add_argument("--classics-train", type=Path, default=Path("loelm/data/classics/training.txt"))
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--max-tm-pretrain-per-domain", type=int, default=120)
    parser.add_argument("--classics-max-chars", type=int, default=600_000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    manifest = build_modern_corpus(
        args.sources_dir,
        args.output_dir,
        args.classics_train,
        download=args.download,
        max_tm_pretrain_per_domain=args.max_tm_pretrain_per_domain,
        classics_max_chars=args.classics_max_chars,
        seed=args.seed,
    )
    print(json.dumps({
        "prose_chars": manifest["prose_chars"],
        "pretrain_chars": manifest["pretrain_chars"],
        "pretrain_mix_train_shares": manifest["pretrain_mix_train_shares"],
        "taskmaster_split_counts": manifest["taskmaster_split_counts"],
        "duplicate_docs_removed": manifest["duplicate_docs_removed"],
        "duplicate_paragraphs_removed": manifest["duplicate_paragraphs_removed"],
    }, indent=2))


if __name__ == "__main__":
    main()
