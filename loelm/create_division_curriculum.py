"""Generate a strictly disjoint, step-by-step division curriculum for LoeLM.

Every example includes explicit intermediate reasoning steps, a final Answer:,
and a multiplication Check: verified with Python integer/Decimal arithmetic.

Stages:
  1. exact_small      - exact integer division (divisor 2..15, quotient 2..19)
  2. exact_large      - larger exact division (divisor 6..25, quotient 20..99)
  3. remainder        - integer division with non-zero remainder (b*q + r = a)
  4. decimal          - terminating decimal division (.5, .25, .75, .2, .4, .6, .8)
  5. word_problem     - everyday word problems (exact & remainder)
  6. verify_quotient  - check whether a proposed quotient is right or wrong

Train, validation, and test splits are strictly disjoint at the problem key level.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
from collections import Counter
from decimal import Decimal
from pathlib import Path


WORD_TEMPLATES_EXACT = (
    ("A bakery packs {a} muffins equally into {b} boxes. How many muffins go in each box?", "muffins"),
    ("You have {a} stickers to share equally among {b} friends. How many stickers does each friend get?", "stickers"),
    ("A teacher splits {a} pencils evenly into {b} cups. How many pencils are in each cup?", "pencils"),
    ("A reader finishes a {a}-page book in {b} days, reading the same number of pages each day. How many pages per day?", "pages"),
    ("An organizer arranges {a} chairs into {b} equal rows. How many chairs are in each row?", "chairs"),
    ("A cyclist rides {a} kilometers in {b} hours at a steady speed. How many kilometers per hour is that?", "km/h"),
    ("A group splits a {a}-dollar bill equally among {b} people. How many dollars does each person pay?", "dollars"),
    ("A tailor cuts a {a}-centimeter ribbon into {b} equal pieces. How long is each piece in centimeters?", "cm"),
)

WORD_TEMPLATES_REM = (
    ("You divide {a} apples equally into {b} baskets. How many apples are in each basket, and how many are left over?", "apples"),
    ("A librarian places {a} books into {b} equal stacks. How many books per stack, and how many remain?", "books"),
    ("A farmer puts {a} eggs into {b} cartons evenly. How many eggs go in each carton, and how many are left?", "eggs"),
    ("A coach puts {a} players into {b} equal teams. How many players per team, and how many sit out?", "players"),
)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _split_for_key(key: str, val_ratio: float = 0.1, test_ratio: float = 0.15) -> str:
    bucket = int(hashlib.sha256(key.encode("utf-8")).hexdigest()[:8], 16) / float(0x100000000)
    if bucket < test_ratio:
        return "test"
    if bucket < test_ratio + val_ratio:
        return "val"
    return "train"


def format_exact_steps(a: int, b: int, q: int) -> tuple[str, str]:
    assert b > 0 and b * q == a
    tens = (q // 10) * 10
    ones = q % 10
    if tens == 0:
        body = (
            f"Step 1: Find a number that multiplied by {b} gives {a}.\n"
            f"Step 2: Try {q}: {b} * {q} = {a}.\n"
            f"Answer: {a} / {b} = {q}\n"
            f"Check: {b} * {q} = {a}"
        )
    elif ones == 0:
        body = (
            f"Step 1: Find a number that multiplied by {b} gives {a}.\n"
            f"Step 2: {b} * {tens} = {b * tens}.\n"
            f"Answer: {a} / {b} = {q}\n"
            f"Check: {b} * {q} = {a}"
        )
    else:
        part1 = b * tens
        part2 = b * ones
        body = (
            f"Step 1: Find a number that multiplied by {b} gives {a}.\n"
            f"Step 2: {b} * {tens} = {part1}.\n"
            f"Step 3: {b} * {ones} = {part2}.\n"
            f"Step 4: {part1} + {part2} = {a}, and {tens} + {ones} = {q}.\n"
            f"Answer: {a} / {b} = {q}\n"
            f"Check: {b} * {q} = {a}"
        )
    return body, str(q)


def format_remainder_steps(a: int, b: int, q: int, r: int) -> tuple[str, str]:
    assert b > 0 and 0 < r < b and b * q + r == a
    prod = b * q
    tens = (q // 10) * 10
    ones = q % 10
    if tens > 0 and ones > 0:
        body = (
            f"Step 1: Find the largest multiple of {b} not greater than {a}.\n"
            f"Step 2: {b} * {tens} = {b * tens}; {b} * {ones} = {b * ones}; total {prod}.\n"
            f"Step 3: Remainder is {a} - {prod} = {r} (less than {b}).\n"
            f"Answer: {q} remainder {r}\n"
            f"Check: {b} * {q} + {r} = {prod} + {r} = {a}"
        )
    else:
        body = (
            f"Step 1: Find the largest multiple of {b} not greater than {a}.\n"
            f"Step 2: {b} * {q} = {prod}.\n"
            f"Step 3: Remainder is {a} - {prod} = {r} (less than {b}).\n"
            f"Answer: {q} remainder {r}\n"
            f"Check: {b} * {q} + {r} = {prod} + {r} = {a}"
        )
    return body, f"{q} remainder {r}"


def format_decimal_steps(a: int, b: int, q_dec: Decimal) -> tuple[str, str]:
    # Verify exact decimal multiplication.
    assert b * q_dec == Decimal(a)
    q_int = a // b
    r = a % b
    q_str = format(q_dec.normalize(), "f")
    if "." not in q_str:
        q_str += ".0"
    frac_dec = q_dec - Decimal(q_int)
    frac_str = format(frac_dec.normalize(), "f")
    body = (
        f"Step 1: Whole part of {a} / {b}: {b} * {q_int} = {b * q_int}.\n"
        f"Step 2: Remainder is {a} - {b * q_int} = {r}.\n"
        f"Step 3: Decimal part is {r} / {b} = {frac_str}.\n"
        f"Step 4: Combine whole and decimal parts: {q_int} + {frac_str} = {q_str}.\n"
        f"Answer: {a} / {b} = {q_str}\n"
        f"Check: {b} * {q_str} = {a}"
    )
    return body, q_str


def build_division_curriculum(output_dir: Path, seed: int = 42) -> dict:
    rng = random.Random(seed)
    output_dir.mkdir(parents=True, exist_ok=True)
    splits: dict[str, list[dict]] = {"train": [], "val": [], "test": []}
    split_keys: dict[str, set[str]] = {"train": set(), "val": set(), "test": set()}

    def add_item(key: str, stage: str, prompt: str, completion: str, answer: str,
                 check_expr: str, meta: dict) -> None:
        split = _split_for_key(key)
        assert key not in split_keys["train"] | split_keys["val"] | split_keys["test"] or key in split_keys[split]
        split_keys[split].add(key)
        splits[split].append({
            "task": "arithmetic",
            "operation": "/",
            "format": "division_curriculum",
            "stage": stage,
            "key": key,
            "prompt": prompt,
            "response": completion,
            "answer": answer,
            "check_expr": check_expr,
            **meta,
        })

    # Stage 1: exact_small (divisor 2..15, quotient 2..19)
    for b in range(2, 16):
        for q in range(2, 20):
            a = b * q
            body, ans = format_exact_steps(a, b, q)
            prompt = rng.choice([
                f"What is {a} divided by {b}?",
                f"Divide {a} by {b} and check your answer.",
                f"Calculate {a} / {b} step by step.",
            ])
            add_item(f"exact_small:{a}/{b}", "exact_small", prompt, body, ans,
                     f"{b} * {q} = {a}", {"dividend": a, "divisor": b, "quotient": q, "remainder": 0})

    # Stage 2: exact_large (divisor 6..25, quotient 20..99, sampled evenly)
    large_pairs: list[tuple[int, int]] = []
    for b in range(6, 26):
        for q in range(20, 100):
            large_pairs.append((b, q))
    rng.shuffle(large_pairs)
    for b, q in large_pairs[:420]:
        a = b * q
        body, ans = format_exact_steps(a, b, q)
        prompt = rng.choice([
            f"What is {a} divided by {b}?",
            f"Compute {a} / {b} and verify with multiplication.",
        ])
        add_item(f"exact_large:{a}/{b}", "exact_large", prompt, body, ans,
                 f"{b} * {q} = {a}", {"dividend": a, "divisor": b, "quotient": q, "remainder": 0})

    # Stage 3: remainder (divisor 3..20, quotient 2..35, non-zero remainder)
    rem_seen: set[tuple[int, int]] = set()
    attempts = 0
    while len(rem_seen) < 380 and attempts < 5000:
        attempts += 1
        b = rng.randint(3, 20)
        q = rng.randint(2, 35)
        r = rng.randint(1, b - 1)
        a = b * q + r
        if (a, b) in rem_seen:
            continue
        rem_seen.add((a, b))
        body, ans = format_remainder_steps(a, b, q, r)
        prompt = rng.choice([
            f"What is {a} divided by {b} with remainder?",
            f"Divide {a} by {b}. Give the quotient and remainder, and check.",
        ])
        add_item(f"remainder:{a}/{b}", "remainder", prompt, body, ans,
                 f"{b} * {q} + {r} = {a}", {"dividend": a, "divisor": b, "quotient": q, "remainder": r})

    # Stage 4: decimal (exact terminating decimals for divisors 2, 4, 5, 8, 10)
    dec_candidates: list[tuple[int, int, Decimal]] = []
    for b in (2, 4, 5, 8, 10):
        for a in range(b + 1, b * 35):
            if a % b == 0:
                continue
            q_dec = Decimal(a) / Decimal(b)
            # Keep clean short terminating decimals (at most 3 decimal places).
            norm = format(q_dec.normalize(), "f")
            if "." in norm and len(norm.split(".")[1]) <= 3 and Decimal(norm) * b == Decimal(a):
                dec_candidates.append((a, b, Decimal(norm)))
    rng.shuffle(dec_candidates)
    for a, b, q_dec in dec_candidates[:280]:
        body, ans = format_decimal_steps(a, b, q_dec)
        prompt = rng.choice([
            f"What is {a} divided by {b} as a decimal?",
            f"Divide {a} by {b} (decimal answer) and check.",
        ])
        add_item(f"decimal:{a}/{b}", "decimal", prompt, body, ans,
                 f"{b} * {ans} = {a}", {"dividend": a, "divisor": b})

    # Stage 5: word_problem (both exact & remainder)
    wp_exact_seen: set[tuple[int, int]] = set()
    while len(wp_exact_seen) < 160:
        b = rng.randint(2, 16)
        q = rng.randint(3, 28)
        a = b * q
        if (a, b) in wp_exact_seen:
            continue
        wp_exact_seen.add((a, b))
        tmpl, unit = rng.choice(WORD_TEMPLATES_EXACT)
        prompt = tmpl.format(a=a, b=b)
        steps, ans = format_exact_steps(a, b, q)
        completion = f"To find the answer, divide {a} by {b}.\n{steps} ({unit})"
        add_item(f"wp_exact:{a}/{b}", "word_problem", prompt, completion, ans,
                 f"{b} * {q} = {a}", {"dividend": a, "divisor": b, "quotient": q, "remainder": 0, "unit": unit})

    wp_rem_seen: set[tuple[int, int]] = set()
    while len(wp_rem_seen) < 100:
        b = rng.randint(3, 14)
        q = rng.randint(2, 20)
        r = rng.randint(1, b - 1)
        a = b * q + r
        if (a, b) in wp_rem_seen:
            continue
        wp_rem_seen.add((a, b))
        tmpl, unit = rng.choice(WORD_TEMPLATES_REM)
        prompt = tmpl.format(a=a, b=b)
        steps, ans = format_remainder_steps(a, b, q, r)
        completion = f"Divide {a} by {b} to share equally.\n{steps}"
        add_item(f"wp_rem:{a}/{b}", "word_problem", prompt, completion, ans,
                 f"{b} * {q} + {r} = {a}", {"dividend": a, "divisor": b, "quotient": q, "remainder": r, "unit": unit})

    # Stage 6: verify_quotient (half true, half false)
    vq_seen: set[tuple[int, int, int]] = set()
    while len(vq_seen) < 220:
        b = rng.randint(2, 18)
        q = rng.randint(3, 35)
        a = b * q
        is_correct = (len(vq_seen) % 2 == 0)
        proposed = q if is_correct else max(1, q + rng.choice([-3, -2, -1, 1, 2, 3]))
        if (a, b, proposed) in vq_seen:
            continue
        vq_seen.add((a, b, proposed))
        prompt = f"Is {a} divided by {b} equal to {proposed}? Check using multiplication."
        if is_correct:
            body = (
                f"Step 1: Multiply {b} by {proposed}.\n"
                f"Step 2: {b} * {proposed} = {b * proposed}.\n"
                f"Answer: Yes\n"
                f"Check: {b} * {q} = {a}"
            )
            ans = "Yes"
        else:
            body = (
                f"Step 1: Multiply {b} by {proposed}.\n"
                f"Step 2: {b} * {proposed} = {b * proposed}, which does not equal {a}.\n"
                f"Step 3: Try {q}: {b} * {q} = {a}.\n"
                f"Answer: No, {a} / {b} = {q}\n"
                f"Check: {b} * {q} = {a}"
            )
            ans = "No"
        add_item(f"verify:{a}/{b}:{proposed}", "verify_quotient", prompt, body, ans,
                 f"{b} * {q} = {a}", {"dividend": a, "divisor": b, "quotient": q, "proposed": proposed, "is_correct": is_correct})

    # Strict disjointness verification!
    assert split_keys["train"].isdisjoint(split_keys["val"])
    assert split_keys["train"].isdisjoint(split_keys["test"])
    assert split_keys["val"].isdisjoint(split_keys["test"])

    hashes: dict[str, str] = {}
    stage_counts: dict[str, dict[str, int]] = {}
    for split in ("train", "val", "test"):
        rng.shuffle(splits[split])
        out_path = output_dir / f"{split}.jsonl"
        with out_path.open("w", encoding="utf-8") as f:
            for row in splits[split]:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        hashes[split] = _sha256_file(out_path)
        stage_counts[split] = dict(Counter(r["stage"] for r in splits[split]))

    manifest = {
        "seed": seed,
        "counts": {s: len(splits[s]) for s in ("train", "val", "test")},
        "stage_counts": stage_counts,
        "sha256": hashes,
        "disjoint_keys_verified": True,
    }
    (output_dir / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("loelm/data/division-v1"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    print(json.dumps(build_division_curriculum(args.output_dir, args.seed), indent=2))


if __name__ == "__main__":
    main()
