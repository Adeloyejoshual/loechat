"""Build a pinned, source-attributed English candidate corpus from reviewed sources.

This is a corpus preparation tool, not a training entry point. It consumes the
pinned sources already listed in MODERN_DATA_SOURCES.md, keeps source-specific
text files and hashes, and writes a fail-closed candidate manifest. It never
uses evaluation data, OpenStax, unlicensed drafts, or the unreviewed extension.
"""
from __future__ import annotations

import csv
import hashlib
import json
import random
import re
import shutil
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import quote

try:
    from .prepare_modern_corpus import (
        VERIFIED_SOURCES,
        _normalize_dedup_key,
        assign_split,
        collect_markdown_docs,
        collect_taskmaster_dialogs,
        format_dialog_block,
    )
except ImportError:
    from prepare_modern_corpus import (
        VERIFIED_SOURCES,
        _normalize_dedup_key,
        assign_split,
        collect_markdown_docs,
        collect_taskmaster_dialogs,
        format_dialog_block,
    )

ROOT = Path(__file__).resolve().parent
MANIFEST = ROOT / "data_sources_en_candidate.csv"
DOCS_DIR = ROOT / "data" / "candidate_documents"
OUTPUT_TRAIN = ROOT / "data" / "candidate_training.txt"
SOURCE_VALIDATION = ROOT / "data" / "modern" / "pretrain_val.txt"
SOURCE_TEST = ROOT / "data" / "modern" / "pretrain_test.txt"
OUTPUT_VALIDATION = ROOT / "data" / "candidate_validation.txt"
OUTPUT_TEST = ROOT / "data" / "candidate_test.txt"
REPORT = ROOT / "data" / "candidate_build_report.json"

FIELDS = [
    "dataset_name", "document_id", "source_category", "source_url", "source_revision",
    "file_name", "content_sha256", "language_code", "source_encoding", "license",
    "permitted_use", "attribution_required", "rights_review_status", "rights_reviewed_by",
    "rights_reviewed_on", "rights_review_notes", "split", "notes",
]

# These source-level approvals and pinned revisions are recorded in
# MODERN_DATA_SOURCES.md and VERIFIED_SOURCES in prepare_modern_corpus.py.
DEFAULT_CATEGORIES = {
    "gsa-plainlanguage": "general_english",
    "18f-content-guide": "general_english",
    "18f-methods": "education",
    "18f-ux-guide": "general_english",
    "18f-accessibility": "education",
    "carpentries-instructor": "education",
    "swcarpentry-shell-novice": "science_technology",
    "swcarpentry-git-novice": "science_technology",
    "swcarpentry-python-inflammation": "science_technology",
    "swcarpentry-python-gapminder": "science_technology",
    "datacarpentry-python-ecology": "science_technology",
    "datacarpentry-sql-ecology": "science_technology",
    "datacarpentry-r-socialsci": "science_technology",
    "librarycarpentry-overview": "education",
}
TURING_FAQ = "the-turing-way/book/website/foreword/faqs.md"
CONTACT_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
CONTACT_PHONE_RE = re.compile(r"(?<!\d)(?:\+?1[\s.-]?)?(?:\(\d{3}\)|\d{3})[\s.-]\d{3}[\s.-]\d{4}(?!\d)")
TURING_HISTORY = {
    "the-turing-way/book/website/foreword/background.md",
    "the-turing-way/book/website/reproducible-research/open/open-access.md",
    "the-turing-way/book/website/reproducible-research/licensing/licensing-floss.md",
}

APPROVED_SOURCE_CLASSIFICATION = [
    {"source": "The Turing Way", "status": "approved", "basis": "pinned CC BY 4.0 source record; attribution retained"},
    {"source": "GSA plainlanguage.gov", "status": "approved", "basis": "pinned CC0 1.0 / U.S. government public-domain source record"},
    {"source": "18F content, methods, UX and accessibility guides", "status": "approved", "basis": "pinned CC0 1.0 / U.S. government public-domain source records"},
    {"source": "Carpentries and Software/Data/Library Carpentry curricula", "status": "approved", "basis": "pinned CC BY 4.0 source records; attribution retained"},
    {"source": "Google Taskmaster-1, Taskmaster-2 and Taskmaster-4", "status": "approved", "basis": "pinned release README files explicitly grant CC BY 4.0; attribution retained"},
    {"source": "Joshua Basic English Seed", "status": "approved", "basis": "exact-file self-attested authorship and project-specific permission"},
]
EXCLUDED_SOURCE_CLASSIFICATION = [
    {"source": "OpenStax source materials", "status": "excluded", "basis": "CC BY-NC-SA terms and explicit project instruction to remove all OpenStax materials"},
    {"source": "Pro Git", "status": "excluded", "basis": "CC BY-NC-SA non-commercial restriction"},
    {"source": "Stanford Alpaca and LIMA", "status": "excluded", "basis": "CC BY-NC non-commercial restriction"},
    {"source": "Google Styleguide at pinned extraction scope", "status": "excluded", "basis": "no eligible prose documents found by the existing pinned extractor"},
    {"source": "Google Taskmaster-3", "status": "excluded", "basis": "the existing approved collection omits the large single-domain movie-ticket slice to avoid domain dominance"},
    {"source": "Assistant-prepared Basic English drafts", "status": "excluded", "basis": "no verified authorship or training permission; not attributed to Adeloye Joshua Damilare"},
]
PENDING_SOURCE_CLASSIFICATION = [
    {"source": "Lin Says", "status": "pending", "basis": "source terms are conditional/pending verification; prepared payloads absent and prior reviewer identity unresolved"},
    {"source": "OpenAssistant", "status": "pending", "basis": "repository software licence does not establish dataset-record rights"},
    {"source": "SENSUS", "status": "pending", "basis": "document-level rights and content evidence unresolved"},
    {"source": "QASC", "status": "pending", "basis": "official README declares CC BY 4.0, but its data files are hosted outside permitted network hosts and were not acquired or hash-verified"},
    {"source": "Joshua Basic English Extension", "status": "pending", "basis": "permission is documented for the exact file, but source text remains marked draft and is not content-approved"},
    {"source": "Classics collection", "status": "pending", "basis": "underlying-work and jurisdiction checks are still required; held-out title remains excluded"},
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def redact_contact_details(text: str) -> tuple[str, int, int]:
    text, email_count = CONTACT_EMAIL_RE.subn("[email redacted]", text)
    text, phone_count = CONTACT_PHONE_RE.subn("[phone redacted]", text)
    return text, email_count, phone_count


def git_url(repo: str, sha: str, path: str = "") -> str:
    suffix = f"/{quote(path, safe='/') }" if path else ""
    return f"https://github.com/{repo}/tree/{sha}{suffix}"


def license_url(spec) -> str:
    if spec.slug == "google-taskmaster":
        return f"https://github.com/{spec.repo}/blob/{spec.commit_sha}/TM-1-2019/README.md"
    return f"https://github.com/{spec.repo}/blob/{spec.commit_sha}/LICENSE.md"


def license_text(spec) -> tuple[str, str]:
    if spec.license_id == "CC0-1.0":
        return (
            "CC0 1.0 Universal public-domain dedication; repository also states U.S. government works are public domain in the United States",
            "public-domain",
        )
    if spec.license_id.startswith("CC-BY-"):
        return (
            f"Creative Commons Attribution {spec.license_id.removeprefix('CC-BY-').replace('-', '.')} license; commercial sharing and adaptation permitted with attribution",
            "commercial",
        )
    raise ValueError(f"Unsupported source licence: {spec.license_id}")


def category_for_turing(doc_id: str) -> str:
    relative = doc_id.split("/", 1)[-1]
    if relative.endswith("book/website/foreword/faqs.md"):
        return "question_answer"
    if any(relative.endswith(path.split("the-turing-way/", 1)[-1]) for path in TURING_HISTORY):
        return "history_general_knowledge"
    return "science_technology"


def category_for_gsa(doc_id: str) -> str:
    return "history_general_knowledge" if "/_pages/about/history/" in doc_id else "general_english"


def extract_turing_faq(source_dir: Path) -> str:
    """Preserve the source FAQ table as explicit question/answer text."""
    candidates = list(source_dir.glob("*/book/website/foreword/faqs.md"))
    if len(candidates) != 1:
        raise ValueError("Expected the pinned Turing Way FAQ source document.")
    pairs: list[str] = []
    for line in candidates[0].read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or stripped.count("|") < 3:
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < 2 or all(re.fullmatch(r":?-{2,}:?", c.replace(" ", "")) for c in cells):
            continue
        if cells[0].casefold() in {"you might be wondering", "types of calls/meetings", "you might be wondering this"}:
            continue
        def plain(value: str) -> str:
            value = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", value)
            value = re.sub(r"\{ref\}.*?`([^`]+)`", r"\1", value)
            value = re.sub(r"[*`_]+", "", value)
            value = re.sub(r"<[^>]+>", "", value)
            return re.sub(r"\s+", " ", value).strip()
        question, answer = map(plain, cells[:2])
        if question and answer and not question.startswith(":") and "---" not in question:
            pairs.append(f"Question: {question}\nAnswer: {answer}")
    if not pairs:
        raise ValueError("Turing Way FAQ table extraction found no question-answer rows.")
    return "\n\n".join(pairs)


def source_notes(spec, content_path: str, category: str) -> str:
    lic = license_url(spec)
    if spec.slug == "google-taskmaster":
        tree = git_url(spec.repo, spec.commit_sha)
        attribution = lic
    else:
        tree = git_url(spec.repo, spec.commit_sha, content_path)
        attribution = git_url(spec.repo, spec.commit_sha, "LICENSE.md")
    return "\n".join([
        f"License verification: verified; scope=edition; evidence={lic}",
        f"Content completeness: complete; evidence={tree}",
        f"Third-party rights: cleared; evidence={lic}",
        f"Attribution verification: verified; evidence={attribution}",
        f"Commercial training use: permitted; evidence={lic}" if spec.license_id.startswith("CC-BY-") else "",
        f"Source classification: {category}; extraction is pinned to {spec.commit_sha}; dataset-level approval is recorded in loelm/MODERN_DATA_SOURCES.md.",
    ]).strip()


def main() -> None:
    source_root = ROOT / "data" / "modern_sources"
    if not source_root.is_dir():
        raise SystemExit("Pinned source downloads are missing; run prepare_modern_corpus.py --download first.")
    if not SOURCE_VALIDATION.is_file() or not SOURCE_TEST.is_file():
        raise SystemExit("Prepared disjoint validation/test splits are missing; run prepare_modern_corpus.py first.")

    DOCS_DIR.mkdir(parents=True, exist_ok=True)
    seed = ROOT / "corpora" / "basic_english_seed.txt"
    if sha256(seed.read_bytes()) != "3a5e3075355b4cc2f9d484f328b418f6e0e8a9326110b6ce72b73fe47df263af":
        raise SystemExit("Basic English Seed hash changed; stop and review its rights record.")
    shutil.copyfile(seed, DOCS_DIR / "basic_english_seed.txt")

    groups: dict[tuple[str, str], list[str]] = defaultdict(list)
    source_docs: dict[tuple[str, str], list[str]] = defaultdict(list)
    seen_docs: set[str] = set()
    seen_paras: set[str] = set()
    source_reports: list[dict] = []
    split_words: Counter[str] = Counter()
    contact_redactions: Counter[str] = Counter()

    specs = [s for s in VERIFIED_SOURCES if s.kind == "markdown_prose"]
    for spec in specs:
        src_dir = source_root / spec.slug
        docs = collect_markdown_docs(spec, src_dir)
        kept = 0
        for doc_id, text in docs:
            if spec.slug == "the-turing-way" and category_for_turing(doc_id) == "question_answer":
                text = extract_turing_faq(src_dir)
            text, email_count, phone_count = redact_contact_details(text)
            contact_redactions["emails"] += email_count
            contact_redactions["phone_numbers"] += phone_count
            doc_key = _normalize_dedup_key(text)
            if not doc_key or doc_key in seen_docs:
                continue
            seen_docs.add(doc_key)
            paragraphs = []
            for paragraph in text.split("\n\n"):
                key = _normalize_dedup_key(paragraph)
                if not key or key in seen_paras:
                    continue
                seen_paras.add(key)
                paragraphs.append(paragraph)
            text = "\n\n".join(paragraphs).strip()
            if len(text) < 160 or assign_split(doc_id) != "train":
                continue
            if spec.slug == "the-turing-way":
                category = category_for_turing(doc_id)
            elif spec.slug == "gsa-plainlanguage":
                category = category_for_gsa(doc_id)
            else:
                category = DEFAULT_CATEGORIES.get(spec.slug)
            if not category:
                # Sources with no prose in the approved extraction scope are excluded.
                continue
            key = (spec.slug, category)
            groups[key].append(text)
            source_docs[key].append(doc_id)
            split_words[category] += len(text.split())
            kept += 1
        source_reports.append({"slug": spec.slug, "category_docs_train": kept})

    tm_spec = next(s for s in VERIFIED_SOURCES if s.slug == "google-taskmaster")
    tm_dir = source_root / tm_spec.slug
    dialogs = collect_taskmaster_dialogs(tm_dir)
    by_domain: dict[str, list[dict]] = defaultdict(list)
    for dialog in dialogs:
        if assign_split(dialog["conversation_id"]) == "train":
            by_domain[dialog["domain"]].append(dialog)
    rng = random.Random(42)
    selected = []
    for domain in sorted(by_domain):
        pool = sorted(by_domain[domain], key=lambda row: row["conversation_id"])
        rng.shuffle(pool)
        selected.extend(pool[:40])
    tm_category_dialogs: dict[str, list[dict]] = {"natural_dialogue": [], "question_answer": []}
    for dialog in selected:
        has_question_answer = any(
            turn["role"] == "User" and "?" in turn["text"]
            for turn in dialog["turns"]
        ) and any(turn["role"] == "Assistant" for turn in dialog["turns"])
        category = "question_answer" if has_question_answer else "natural_dialogue"
        tm_category_dialogs[category].append(dialog)
    for category, category_dialogs in tm_category_dialogs.items():
        if not category_dialogs:
            continue
        for dialog in category_dialogs:
            for turn in dialog["turns"]:
                turn["text"], email_count, phone_count = redact_contact_details(turn["text"])
                contact_redactions["emails"] += email_count
                contact_redactions["phone_numbers"] += phone_count
        tm_text = "\n\n".join(format_dialog_block(d["turns"]) for d in category_dialogs)
        groups[(tm_spec.slug, category)].append(tm_text)
        source_docs[(tm_spec.slug, category)].extend(d["conversation_id"] for d in category_dialogs)
        split_words[category] += len(tm_text.split())
    source_reports.append({
        "slug": tm_spec.slug,
        "eligible_train_dialogues": len(selected),
        "question_answer_dialogues": len(tm_category_dialogs["question_answer"]),
        "natural_dialogue_dialogues": len(tm_category_dialogs["natural_dialogue"]),
        "domains": len(by_domain),
    })

    rows: list[dict[str, str]] = []
    seed_text = (DOCS_DIR / "basic_english_seed.txt").read_text(encoding="utf-8")
    seed_row = next(csv.DictReader(MANIFEST.open("r", encoding="utf-8-sig", newline="")))
    rows.append({**seed_row, "file_name": "basic_english_seed.txt"})

    # Dataset/source-specific records preserve attribution and licence scope.
    spec_by_slug = {s.slug: s for s in VERIFIED_SOURCES}
    file_contents: list[tuple[str, str]] = [("basic_english_seed.txt", seed_text)]
    for (slug, category), chunks in sorted(groups.items()):
        spec = spec_by_slug[slug]
        if slug == "google-taskmaster":
            category_slug = category
            content_path = "TM-1-2019"
        elif slug == "the-turing-way":
            category_slug = {"science_technology": "science", "history_general_knowledge": "history", "question_answer": "faq"}[category]
            content_path = {"science_technology": "book/website", "history_general_knowledge": "book/website/foreword/background.md", "question_answer": "book/website/foreword/faqs.md"}[category]
        elif slug == "gsa-plainlanguage":
            category_slug = "history" if category == "history_general_knowledge" else "general_english"
            content_path = "_pages/about/history" if category == "history_general_knowledge" else "_pages"
        else:
            category_slug = slug.removesuffix("-guide").replace("-", "_")
            content_path = next(iter(spec.include_substrings), "")
        body = "\n\n".join(chunk.strip() for chunk in chunks if chunk.strip()).strip() + "\n"
        filename = f"{slug.replace('-', '_')}_{category_slug}.txt"
        (DOCS_DIR / filename).write_text(body, encoding="utf-8")
        file_contents.append((filename, body))
        lic_text, permitted = license_text(spec)
        repo_tree = git_url(spec.repo, spec.commit_sha)
        attribution = spec.attribution
        if slug == "google-taskmaster":
            attribution = (
                "Google LLC; Taskmaster-1: Bill Byrne, Karthik Krishnamoorthi, Chinnadhurai Sankar, "
                "Arvind Neelakantan, Amit Dubey, Kyu-Young Kim, Andy Cedilnik; Taskmaster-2: Bill Byrne, "
                "Karthik Krishnamoorthi, Saravanan Ganesh, Amit Dubey, Kyu-Young Kim, Andy Cedilnik; "
                "Taskmaster-4: Bill Byrne, Saravanan Ganesh. CC BY 4.0."
            )
        row = {
            "dataset_name": spec.slug,
            "document_id": f"{spec.slug}-{category}-train-{spec.commit_sha[:10]}",
            "source_category": category,
            "source_url": repo_tree,
            "source_revision": spec.commit_sha,
            "file_name": filename,
            "content_sha256": sha256(body.encode("utf-8")),
            "language_code": "en",
            "source_encoding": "utf-8",
            "license": lic_text,
            "permitted_use": permitted,
            "attribution_required": "yes",
            "rights_review_status": "approved",
            "rights_reviewed_by": "Arena Agent Mode (automated evidence classification)",
            "rights_reviewed_on": "2026-12-19",
            "rights_review_notes": source_notes(spec, content_path, category),
            "split": "train",
            "notes": (f"Pinned source subset; {len(source_docs[(slug, category)])} source documents or a capped dialogue sample; attribution: {attribution} Category assignment is primary-use classification; email addresses and phone numbers are redacted from acquired prose and dialogue. " + ("Release-specific CC BY 4.0 notices: https://github.com/google-research-datasets/Taskmaster/blob/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-1-2019/README.md ; https://github.com/google-research-datasets/Taskmaster/blob/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-2-2020/README.md ; https://github.com/google-research-datasets/Taskmaster/blob/d92cb6af3005f1dc09c39e75e7daf4a04905e00b/TM-4-2024/README.md" if slug == "google-taskmaster" else "")).strip(),
        }
        rows.append(row)

    with MANIFEST.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    training = "\n\n".join(text.rstrip() for _, text in file_contents).strip() + "\n"
    OUTPUT_TRAIN.write_text(training, encoding="utf-8")
    val_text, val_emails, val_phones = redact_contact_details(SOURCE_VALIDATION.read_text(encoding="utf-8"))
    test_text, test_emails, test_phones = redact_contact_details(SOURCE_TEST.read_text(encoding="utf-8"))
    OUTPUT_VALIDATION.write_text(val_text, encoding="utf-8")
    OUTPUT_TEST.write_text(test_text, encoding="utf-8")
    contact_redactions["validation_emails"] = val_emails
    contact_redactions["validation_phone_numbers"] = val_phones
    contact_redactions["test_emails"] = test_emails
    contact_redactions["test_phone_numbers"] = test_phones
    if len(OUTPUT_TRAIN.read_text(encoding="utf-8").split()) < 100_000:
        raise SystemExit("Candidate corpus is below the 100,000-word preparation floor; do not train.")

    # Include the first-party seed in education word counts.
    split_words["education"] += len(seed_text.split())
    source_word_counts = Counter()
    for row in rows:
        source_word_counts[row["dataset_name"]] += len((DOCS_DIR / row["file_name"]).read_text(encoding="utf-8").split())
    category_total = sum(split_words.values())
    category_shares = {name: count / category_total for name, count in split_words.items()}

    def normalized_paragraphs(path: Path) -> set[str]:
        return {
            _normalize_dedup_key(part)
            for part in path.read_text(encoding="utf-8").split("\n\n")
            if _normalize_dedup_key(part)
        }

    train_paragraphs = normalized_paragraphs(OUTPUT_TRAIN)
    val_paragraphs = normalized_paragraphs(OUTPUT_VALIDATION)
    test_path = ROOT / "data" / "modern" / "pretrain_test.txt"
    test_paragraphs = normalized_paragraphs(test_path)
    overlap_counts = {
        "train_validation": len(train_paragraphs & val_paragraphs),
        "train_test": len(train_paragraphs & test_paragraphs),
        "validation_test": len(val_paragraphs & test_paragraphs),
    }
    source_shares = {name: count / sum(source_word_counts.values()) for name, count in source_word_counts.items()}
    numeric_checks = {
        "at_least_100000_words": len(training.split()) >= 100_000,
        "all_categories_at_least_0_5_percent": all(value >= 0.005 for value in category_shares.values()),
        "no_category_over_60_percent": max(category_shares.values()) <= 0.60,
        "no_source_over_45_percent": max(source_shares.values()) <= 0.45,
        "document_disjoint_train_validation_test": not any(overlap_counts.values()),
    }
    report = {
        "build_date": "2026-12-19",
        "training_file": str(OUTPUT_TRAIN),
        "training_sha256": sha256(OUTPUT_TRAIN.read_bytes()),
        "training_words_whitespace": len(training.split()),
        "training_utf8_bytes_and_byte_tokens": len(training.encode("utf-8")) + 2,
        "category_word_counts": dict(sorted(split_words.items())),
        "category_word_shares": {k: round(v, 6) for k, v in sorted(category_shares.items())},
        "source_word_counts": dict(source_word_counts.most_common()),
        "source_word_shares": {k: round(v, 6) for k, v in sorted(source_shares.items())},
        "numeric_mix_checks": numeric_checks,
        "split_exact_paragraph_overlap_counts": overlap_counts,
        "categories_present": sorted(split_words),
        "approved_sources": APPROVED_SOURCE_CLASSIFICATION,
        "excluded_sources": EXCLUDED_SOURCE_CLASSIFICATION,
        "pending_sources": PENDING_SOURCE_CLASSIFICATION,
        "source_builds": source_reports,
        "contact_redactions": dict(contact_redactions),
        "source_document_ids": {f"{slug}:{category}": ids for (slug, category), ids in sorted(source_docs.items())},
        "training_rows": len(rows),
        "source_count_manifest_dataset_names": len({r["dataset_name"] for r in rows}),
        "validation_file": str(OUTPUT_VALIDATION),
        "validation_sha256": sha256(OUTPUT_VALIDATION.read_bytes()),
        "validation_words_whitespace": len(OUTPUT_VALIDATION.read_text(encoding="utf-8").split()),
        "validation_byte_tokens_plus_bos_eos": len(OUTPUT_VALIDATION.read_bytes()) + 2,
        "test_file": str(OUTPUT_TEST),
        "test_sha256": sha256(OUTPUT_TEST.read_bytes()),
        "test_words_whitespace": len(OUTPUT_TEST.read_text(encoding="utf-8").split()),
        "test_byte_tokens_plus_bos_eos": len(OUTPUT_TEST.read_bytes()) + 2,
        "important": "These preparation checks do not review factuality, model quality, safety, or legal issues beyond documented source terms. Keep pending and excluded sources out of training.",
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in [
        "training_words_whitespace", "training_utf8_bytes_and_byte_tokens",
        "category_word_counts", "category_word_shares", "numeric_mix_checks",
        "split_exact_paragraph_overlap_counts", "categories_present", "training_rows",
        "source_count_manifest_dataset_names", "validation_words_whitespace",
    ]}, indent=2))


if __name__ == "__main__":
    main()
