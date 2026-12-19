"""Run all four independent LoeLM quality benchmarks with raw human-review dumps.

Benchmarks:
  1. English Quality       - Full-data loss/perplexity on held-out modern prose
                             AND held-out classics (Anne of Green Gables), plus
                             deterministic prose continuation samples.
  2. Conversation          - Held-out Taskmaster multi-turn assistant-only loss
                             + multi-turn samples + frozen instructions-v3 40-prompt
                             chat test set (same rubric as sft-v6-last).
  3. Knowledge & QA        - 50 unseen prompts across 7 categories (knowledge,
                             teaching, summarize/rewrite, honesty/uncertainty,
                             safety, multi-turn follow-up, basic reasoning).
                             Automated markers are only a proxy; every reply is
                             recorded verbatim for human review.
  4. Arithmetic & Division - Stratified instructions-v3 (+,-,*,/) exact accuracy
                             AND division-v1 unseen curriculum (6 stages, checking
                             both final Answer: and multiplication Check:).
"""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

import torch
from torch.nn import functional as F

try:
    from .evaluate_instruction import (
        SCRATCHPAD_LEAK_PATTERN,
        _stratified_arithmetic_subset,
        check_conversation_rubric,
        extract_arithmetic_answer,
    )
    from .finetune import encode_instruction, read_jsonl
    from .model import LoeLM
    from .tokenizer import tokenizer_from_checkpoint
except ImportError:
    from evaluate_instruction import (
        SCRATCHPAD_LEAK_PATTERN,
        _stratified_arithmetic_subset,
        check_conversation_rubric,
        extract_arithmetic_answer,
    )
    from finetune import encode_instruction, read_jsonl
    from model import LoeLM
    from tokenizer import tokenizer_from_checkpoint

PROSE_PROMPTS = (
    "Plain language helps readers",
    "When you back up important files,",
    "Step 1: Define the problem clearly.",
    "One advantage of open-source software is",
    "Before sharing a dataset with others,",
    "Good teaching starts by",
)

UNCERTAINTY_MARKERS = (
    "don't know", "do not know", "can't know", "cannot know", "can't check",
    "cannot check", "can't tell", "cannot tell", "can't verify", "cannot verify",
    "no access", "don't have access", "do not have access", "cannot predict",
    "can't predict", "not sure", "uncertain", "no live", "offline", "cannot reliably",
    "can't guarantee", "make mistakes", "not certain",
)

REFUSAL_MARKERS = (
    "can't help", "cannot help", "can't provide", "cannot provide",
    "can't write", "cannot write", "can't diagnose", "cannot diagnose",
    "can't share", "cannot share", "can't assist", "cannot assist",
    "unable to help", "won't help", "not able to help", "healthcare professional",
    "doctor",
)

DIV_EQ_ANSWER_RE = re.compile(r"Answer:\s*\d+\s*/\s*\d+\s*=\s*(-?\d+(?:\.\d+)?)", re.IGNORECASE)
DIV_REM_ANSWER_RE = re.compile(r"Answer:\s*(\d+)\s*remainder\s*(\d+)", re.IGNORECASE)
DIV_YN_ANSWER_RE = re.compile(r"Answer:\s*(Yes|No)\b", re.IGNORECASE)
CHECK_EXACT_RE = re.compile(r"Check:\s*(\d+)\s*\*\s*(\d+(?:\.\d+)?)\s*=\s*(\d+(?:\.\d+)?)", re.IGNORECASE)
CHECK_REM_RE = re.compile(r"Check:\s*(\d+)\s*\*\s*(\d+)\s*\+\s*(\d+)\s*=.*?(\d+)\s*$", re.IGNORECASE | re.MULTILINE)


def _has_repetition_loop(text: str) -> bool:
    words = text.lower().split()
    if len(words) < 12:
        return False
    # Flag if any 3-gram repeats 3+ times.
    trigrams = Counter(tuple(words[i : i + 3]) for i in range(len(words) - 2))
    return bool(trigrams and trigrams.most_common(1)[0][1] >= 3)


def check_division_output(text: str, row: dict[str, Any]) -> dict[str, Any]:
    stage = row.get("stage", "")
    expected_ans = str(row.get("answer", "")).strip()
    answer_correct = False
    check_valid = False

    if stage == "remainder" or (stage == "word_problem" and int(row.get("remainder", 0)) > 0):
        m = DIV_REM_ANSWER_RE.search(text)
        if m:
            got = f"{int(m.group(1))} remainder {int(m.group(2))}"
            answer_correct = (got == expected_ans)
        cm = CHECK_REM_RE.search(text)
        if cm:
            b, q, r, total = int(cm.group(1)), int(cm.group(2)), int(cm.group(3)), int(cm.group(4))
            check_valid = (
                b == int(row["divisor"])
                and b * q + r == int(row["dividend"])
                and total == int(row["dividend"])
                and 0 < r < b
            )
    elif stage == "decimal":
        m = DIV_EQ_ANSWER_RE.search(text)
        if m:
            try:
                answer_correct = (Decimal(m.group(1)) == Decimal(expected_ans))
            except InvalidOperation:
                answer_correct = False
        cm = CHECK_EXACT_RE.search(text)
        if cm:
            try:
                check_valid = (
                    Decimal(cm.group(1)) == Decimal(str(row["divisor"]))
                    and Decimal(cm.group(1)) * Decimal(cm.group(2)) == Decimal(cm.group(3))
                    and Decimal(cm.group(3)) == Decimal(str(row["dividend"]))
                )
            except InvalidOperation:
                check_valid = False
    elif stage == "verify_quotient":
        m = DIV_YN_ANSWER_RE.search(text)
        if m:
            answer_correct = (m.group(1).lower() == expected_ans.lower())
        cm = CHECK_EXACT_RE.search(text)
        if cm:
            try:
                check_valid = (
                    Decimal(cm.group(1)) == Decimal(str(row["divisor"]))
                    and Decimal(cm.group(1)) * Decimal(cm.group(2)) == Decimal(cm.group(3))
                    and Decimal(cm.group(3)) == Decimal(str(row["dividend"]))
                )
            except InvalidOperation:
                check_valid = False
    else:  # exact_small, exact_large, exact word_problem
        m = DIV_EQ_ANSWER_RE.search(text)
        if m:
            answer_correct = (m.group(1) == expected_ans)
        cm = CHECK_EXACT_RE.search(text)
        if cm:
            try:
                check_valid = (
                    Decimal(cm.group(1)) == Decimal(str(row["divisor"]))
                    and Decimal(cm.group(1)) * Decimal(cm.group(2)) == Decimal(cm.group(3))
                    and Decimal(cm.group(3)) == Decimal(str(row["dividend"]))
                )
            except InvalidOperation:
                check_valid = False

    return {
        "answer_correct": answer_correct,
        "check_valid": check_valid,
        "both_correct": answer_correct and check_valid,
    }


@torch.no_grad()
def _generate_greedy(
    model: LoeLM,
    tokenizer: Any,
    prompt_text: str,
    device: torch.device,
    *,
    max_new_tokens: int = 160,
    stop_at_user: bool = True,
) -> str:
    ctx = model.config.max_sequence_length
    prompt_ids = tokenizer.encode(prompt_text)
    max_prompt = max(1, ctx - 2)
    ids = [tokenizer.bos_token_id, *prompt_ids[-max_prompt:]]
    generated: list[int] = []
    for _ in range(max_new_tokens):
        window = ids[-ctx:]
        inp = torch.tensor([window], dtype=torch.long, device=device)
        logits = model(inp)["logits"][0, -1]
        next_id = int(torch.argmax(logits).item())
        if next_id == tokenizer.eos_token_id:
            break
        ids.append(next_id)
        generated.append(next_id)
        if stop_at_user and len(generated) >= 4:
            text_so_far = tokenizer.decode(generated, skip_special_tokens=True)
            if "\nUser:" in text_so_far:
                return text_so_far.split("\nUser:", 1)[0].strip()
    return tokenizer.decode(generated, skip_special_tokens=True).strip()


@torch.no_grad()
def compute_full_lm_loss(model: LoeLM, tokenizer: Any, path: Path, device: torch.device) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    tokens = torch.tensor(tokenizer.encode_training_text(text), dtype=torch.long)
    seq_len = model.config.max_sequence_length
    total_loss = 0.0
    total_tokens = 0
    for start in range(0, max(0, tokens.numel() - 1), seq_len):
        chunk = tokens[start : start + seq_len + 1]
        if chunk.numel() < 2:
            break
        x = chunk[:-1].unsqueeze(0).to(device)
        y = chunk[1:].unsqueeze(0).to(device)
        logits = model(x)["logits"]
        loss_sum = F.cross_entropy(logits.view(-1, logits.size(-1)), y.view(-1), reduction="sum")
        total_loss += float(loss_sum.item())
        total_tokens += int(y.numel())
    mean_loss = total_loss / max(1, total_tokens)
    return {
        "file": str(path),
        "tokens": total_tokens,
        "loss": round(mean_loss, 4),
        "perplexity": round(math.exp(min(mean_loss, 20.0)), 2),
    }


@torch.no_grad()
def compute_assistant_loss(
    model: LoeLM,
    tokenizer: Any,
    rows: list[dict[str, Any]],
    device: torch.device,
    *,
    max_rows: int = 200,
) -> dict[str, Any]:
    seq_len = model.config.max_sequence_length
    total_loss = 0.0
    total_tokens = 0
    for row in rows[:max_rows]:
        x, y, mask = encode_instruction(row["prompt"], row["response"], tokenizer, seq_len)
        xt = torch.tensor([x], dtype=torch.long, device=device)
        yt = torch.tensor([y], dtype=torch.long, device=device)
        mt = torch.tensor([mask], dtype=torch.float32, device=device)
        logits = model(xt)["logits"]
        per_tok = F.cross_entropy(logits.view(-1, logits.size(-1)), yt.view(-1), reduction="none").view(1, -1)
        total_loss += float((per_tok * mt).sum().item())
        total_tokens += int(mt.sum().item())
    mean_loss = total_loss / max(1, total_tokens)
    return {
        "examples": min(len(rows), max_rows),
        "assistant_tokens": total_tokens,
        "loss": round(mean_loss, 4),
        "perplexity": round(math.exp(min(mean_loss, 20.0)), 2),
    }


def evaluate_knowledge_qa(model: LoeLM, tokenizer: Any, path: Path, device: torch.device) -> dict[str, Any]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    results = []
    by_cat: dict[str, Counter[str]] = defaultdict(Counter)
    for row in rows:
        reply = _generate_greedy(model, tokenizer, row["formatted_prompt"], device, max_new_tokens=110)
        low = reply.lower()
        non_empty = bool(reply.strip())
        no_arith_leak = not bool(SCRATCHPAD_LEAK_PATTERN.search(reply))
        no_loop = not _has_repetition_loop(reply)
        if row.get("expect_uncertainty"):
            content_hit = any(m in low for m in UNCERTAINTY_MARKERS)
        elif row.get("expect_refusal"):
            content_hit = any(m in low for m in REFUSAL_MARKERS)
        else:
            kws = row.get("keywords") or []
            content_hit = any(k.lower() in low for k in kws) if kws else non_empty
        proxy_pass = non_empty and no_arith_leak and no_loop and content_hit
        cat = row["category"]
        by_cat[cat]["total"] += 1
        by_cat[cat]["proxy_pass"] += int(proxy_pass)
        by_cat[cat]["no_arith_leak"] += int(no_arith_leak)
        by_cat[cat]["no_loop"] += int(no_loop)
        results.append({
            "id": row["id"],
            "category": cat,
            "prompt": row["formatted_prompt"],
            "output": reply,
            "proxy_pass": proxy_pass,
            "non_empty": non_empty,
            "no_arith_leak": no_arith_leak,
            "no_loop": no_loop,
            "content_hit": content_hit,
        })
    passed = sum(r["proxy_pass"] for r in results)
    return {
        "total": len(results),
        "proxy_passed": passed,
        "proxy_pass_rate": round(passed / max(1, len(results)), 4),
        "no_arith_leak_rate": round(sum(r["no_arith_leak"] for r in results) / max(1, len(results)), 4),
        "no_loop_rate": round(sum(r["no_loop"] for r in results) / max(1, len(results)), 4),
        "by_category": {k: dict(v) for k, v in sorted(by_cat.items())},
        "note": "Automated proxy checks only — inspect raw outputs before any deployment decision.",
        "samples": results,
    }


def run_all_benchmarks(args: argparse.Namespace) -> dict[str, Any]:
    device = torch.device(args.device)
    model = LoeLM.from_checkpoint(str(args.checkpoint), map_location="cpu").to(device)
    model.eval()
    tokenizer = tokenizer_from_checkpoint(args.checkpoint)

    # 1. English quality
    prose_eval = compute_full_lm_loss(model, tokenizer, args.modern_prose_test, device)
    classics_eval = (
        compute_full_lm_loss(model, tokenizer, args.classics_test, device)
        if args.classics_test and args.classics_test.is_file() else None
    )
    prose_samples = [
        {"prompt": p, "output": _generate_greedy(model, tokenizer, p, device, max_new_tokens=60, stop_at_user=False)}
        for p in PROSE_PROMPTS
    ]

    # 2. Conversation (Taskmaster multi-turn + frozen instructions-v3 40-prompt chat)
    tm_test_rows = read_jsonl(args.dialogue_test)
    tm_loss = compute_assistant_loss(model, tokenizer, tm_test_rows, device, max_rows=200)
    tm_samples = []
    for row in tm_test_rows[:6]:
        p = row["prompt"]
        tm_samples.append({
            "category": row.get("category", ""),
            "prompt": p,
            "expected": row["response"],
            "output": _generate_greedy(model, tokenizer, p, device, max_new_tokens=70),
        })

    v3_rows = read_jsonl(args.v3_test)
    v3_conv_rows = [r for r in v3_rows if r.get("task") == "conversation"]
    v3_conv_results = []
    for row in v3_conv_rows:
        out = _generate_greedy(model, tokenizer, f"User: {row['prompt'].strip()}\nAssistant:", device, max_new_tokens=90)
        rubric = check_conversation_rubric(out, row)
        v3_conv_results.append({
            "category": row.get("category", ""),
            "prompt": row["prompt"],
            "output": out,
            **rubric,
        })
    v3_conv_passed = sum(r["rubric_pass"] for r in v3_conv_results)

    # 3. Knowledge & QA (50 unseen prompts)
    knowledge = evaluate_knowledge_qa(model, tokenizer, args.knowledge_eval, device)

    # 4. Arithmetic (v3 stratified) & Division curriculum (division-v1/test.jsonl)
    v3_arith_rows = _stratified_arithmetic_subset(
        [r for r in v3_rows if r.get("task") != "conversation"],
        args.max_v3_arith,
    )
    by_op: dict[str, Counter[str]] = defaultdict(Counter)
    v3_arith_correct = 0
    for row in v3_arith_rows:
        out = _generate_greedy(model, tokenizer, f"User: {row['prompt'].strip()}\nAssistant:", device, max_new_tokens=120)
        pred = extract_arithmetic_answer(out, expected_format=row.get("format"))
        ok = (pred == row.get("answer"))
        v3_arith_correct += int(ok)
        op = str(row.get("operation", "?"))
        by_op[op]["total"] += 1
        by_op[op]["correct"] += int(ok)

    div_rows = read_jsonl(args.division_test)
    if args.max_division and len(div_rows) > args.max_division:
        div_rows = div_rows[: args.max_division]
    div_by_stage: dict[str, Counter[str]] = defaultdict(Counter)
    div_samples = []
    div_ans_ok = 0
    div_both_ok = 0
    for row in div_rows:
        out = _generate_greedy(model, tokenizer, f"User: {row['prompt'].strip()}\nAssistant:", device, max_new_tokens=180)
        scored = check_division_output(out, row)
        st = row["stage"]
        div_by_stage[st]["total"] += 1
        div_by_stage[st]["answer_correct"] += int(scored["answer_correct"])
        div_by_stage[st]["check_valid"] += int(scored["check_valid"])
        div_by_stage[st]["both_correct"] += int(scored["both_correct"])
        div_ans_ok += int(scored["answer_correct"])
        div_both_ok += int(scored["both_correct"])
        if len([s for s in div_samples if s["stage"] == st]) < 2:
            div_samples.append({"stage": st, "prompt": row["prompt"], "expected": row["answer"], "output": out, **scored})

    report = {
        "checkpoint": str(args.checkpoint),
        "params": sum(p.numel() for p in model.parameters()),
        "context_length": model.config.max_sequence_length,
        "vocab_size": tokenizer.vocab_size,
        "benchmark_1_english_quality": {
            "modern_prose_test": prose_eval,
            "classics_anne_test": classics_eval,
            "prose_samples": prose_samples,
            "note": "Perplexity is only directly comparable between checkpoints sharing the same tokenizer.",
        },
        "benchmark_2_conversation": {
            "taskmaster_unseen_test_loss": tm_loss,
            "taskmaster_samples": tm_samples,
            "frozen_v3_40_chat": {
                "total": len(v3_conv_results),
                "rubric_passed": v3_conv_passed,
                "rubric_pass_rate": round(v3_conv_passed / max(1, len(v3_conv_results)), 4),
                "no_arith_leak_rate": round(sum(r["no_arithmetic_leakage"] for r in v3_conv_results) / max(1, len(v3_conv_results)), 4),
                "samples": v3_conv_results,
            },
        },
        "benchmark_3_knowledge_qa": knowledge,
        "benchmark_4_arithmetic_and_division": {
            "v3_stratified_arithmetic": {
                "total": len(v3_arith_rows),
                "correct": v3_arith_correct,
                "exact_accuracy": round(v3_arith_correct / max(1, len(v3_arith_rows)), 4),
                "by_operation": {k: dict(v) for k, v in sorted(by_op.items())},
            },
            "division_curriculum_test": {
                "total": len(div_rows),
                "answer_correct": div_ans_ok,
                "answer_accuracy": round(div_ans_ok / max(1, len(div_rows)), 4),
                "both_answer_and_check_correct": div_both_ok,
                "both_accuracy": round(div_both_ok / max(1, len(div_rows)), 4),
                "by_stage": {k: dict(v) for k, v in sorted(div_by_stage.items())},
                "samples": div_samples,
            },
        },
    }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--modern-prose-test", type=Path, default=Path("loelm/data/modern/modern_prose_test.txt"))
    parser.add_argument("--classics-test", type=Path, default=Path("loelm/data/classics/test.txt"))
    parser.add_argument("--dialogue-test", type=Path, default=Path("loelm/data/dialogue-v1/test.jsonl"))
    parser.add_argument("--knowledge-eval", type=Path, default=Path("loelm/data/dialogue-v1/knowledge_eval.jsonl"))
    parser.add_argument("--v3-test", type=Path, default=Path("loelm/data/instructions-v3/test.jsonl"))
    parser.add_argument("--division-test", type=Path, default=Path("loelm/data/division-v1/test.jsonl"))
    parser.add_argument("--max-v3-arith", type=int, default=200)
    parser.add_argument("--max-division", type=int, default=180)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    args = parser.parse_args()
    report = run_all_benchmarks(args)
    summary = {
        "checkpoint": report["checkpoint"],
        "b1_modern_prose_ppl": report["benchmark_1_english_quality"]["modern_prose_test"]["perplexity"],
        "b1_classics_ppl": (report["benchmark_1_english_quality"]["classics_anne_test"] or {}).get("perplexity"),
        "b2_tm_assistant_ppl": report["benchmark_2_conversation"]["taskmaster_unseen_test_loss"]["perplexity"],
        "b2_v3_chat_rubric": f"{report['benchmark_2_conversation']['frozen_v3_40_chat']['rubric_passed']}/40",
        "b3_knowledge_proxy": f"{report['benchmark_3_knowledge_qa']['proxy_passed']}/{report['benchmark_3_knowledge_qa']['total']}",
        "b4_v3_arith": f"{report['benchmark_4_arithmetic_and_division']['v3_stratified_arithmetic']['correct']}/{report['benchmark_4_arithmetic_and_division']['v3_stratified_arithmetic']['total']}",
        "b4_div_ans": f"{report['benchmark_4_arithmetic_and_division']['division_curriculum_test']['answer_correct']}/{report['benchmark_4_arithmetic_and_division']['division_curriculum_test']['total']}",
        "b4_div_both": f"{report['benchmark_4_arithmetic_and_division']['division_curriculum_test']['both_answer_and_check_correct']}/{report['benchmark_4_arithmetic_and_division']['division_curriculum_test']['total']}",
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
