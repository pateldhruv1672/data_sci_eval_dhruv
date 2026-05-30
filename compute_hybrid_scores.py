#!/usr/bin/env python3
"""
Compute a hybrid semantic score for Harbor DS-agent eval runs.

This does NOT modify Harbor deterministic reward.txt. It creates a secondary
hybrid report that asks: if we ignore mostly cosmetic schema/path/key mismatches,
did the agent return substantively correct data-science results?

Inputs expected in package root:
  report/llm_judge_scores.csv
  report/eval_scores.csv  (optional; deterministic_reward is also in judge CSV)

Outputs:
  report/hybrid_scores.csv
  report/hybrid_scores.json
  report/hybrid_scores.md

Default hybrid pass rule:
  pass if deterministic_reward == 1, OR if the LLM judge indicates high semantic
  correctness even when the primary failure is schema/path/format/artifact related.

Recommended use:
  python3 compute_hybrid_scores.py --trials 3

You can tune thresholds:
  python3 compute_hybrid_scores.py --trials 3 --numeric 0.70 --ds-validity 0.70 --evidence 0.60 --reasoning 0.55
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
import re
from pathlib import Path
from statistics import mean, median
from typing import Any, Dict, List, Optional

SCHEMA_LIKE_RE = re.compile(
    r"schema|json|column|key|field|format|artifact|path|prefix|relative_path|"
    r"missing_required_fields|rounding|precision|sha256|file.?name",
    re.IGNORECASE,
)

REAL_DS_ERROR_RE = re.compile(
    r"wrong_dataset|wrong split|split|numeric.*mismatch|metric_definition|"
    r"incorrect aggregation|calculation error|data leakage|wrong denominator|"
    r"wrong row|row set|subset selection|brightness calculation|alpha channel",
    re.IGNORECASE,
)


def to_float(x: Any, default: float = 0.0) -> float:
    try:
        if x is None or x == "":
            return default
        return float(x)
    except Exception:
        return default


def to_int_reward(x: Any) -> Optional[int]:
    if x is None:
        return None
    s = str(x).strip().lower()
    if s in {"1", "1.0", "true", "pass"}:
        return 1
    if s in {"0", "0.0", "false", "fail"}:
        return 0
    return None


def read_csv(path: Path) -> List[Dict[str, str]]:
    if not path.exists():
        raise FileNotFoundError(f"Missing required input: {path}")
    with path.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def row_get(row: Dict[str, str], *names: str, default: str = "") -> str:
    for name in names:
        if name in row and row[name] not in (None, ""):
            return row[name]
    return default


def is_schema_like_failure(mode: str) -> bool:
    return bool(SCHEMA_LIKE_RE.search(mode or ""))


def is_real_ds_failure(mode: str) -> bool:
    return bool(REAL_DS_ERROR_RE.search(mode or ""))


def hybrid_decision(row: Dict[str, str], args: argparse.Namespace) -> Dict[str, Any]:
    det = to_int_reward(row_get(row, "deterministic_reward", "Det Reward", default="0"))
    overall = to_float(row_get(row, "overall_score", "Judge Score"))
    artifact = to_float(row_get(row, "artifact_compliance"), default=-1.0)
    numeric = to_float(row_get(row, "numeric_correctness"), default=-1.0)
    evidence = to_float(row_get(row, "evidence_grounding"), default=-1.0)
    reasoning = to_float(row_get(row, "reasoning_completeness"), default=-1.0)
    ds_validity = to_float(row_get(row, "data_science_validity"), default=-1.0)
    failure = row_get(row, "primary_failure_mode", "Primary failure mode", default="")

    reasons: List[str] = []

    if det == 1:
        return {
            "hybrid_pass": 1,
            "hybrid_reason": "deterministic_reward_pass",
            "semantic_only_pass": 0,
            "schema_like_failure": is_schema_like_failure(failure),
            "real_ds_failure_flag": is_real_ds_failure(failure),
        }

    # If detailed judge dimensions are unavailable, fall back conservatively to overall.
    has_dims = min(numeric, evidence, reasoning, ds_validity) >= 0
    schema_like = is_schema_like_failure(failure)
    real_ds_flag = is_real_ds_failure(failure)

    if has_dims:
        semantic_ok = (
            numeric >= args.numeric
            and ds_validity >= args.ds_validity
            and evidence >= args.evidence
            and reasoning >= args.reasoning
        )
        reasons.append(
            f"dims(numeric={numeric:.2f}, ds={ds_validity:.2f}, evidence={evidence:.2f}, reasoning={reasoning:.2f})"
        )
    else:
        semantic_ok = overall >= args.overall
        reasons.append(f"overall_only={overall:.2f}")

    # Hybrid pass is intended to ignore cosmetic schema/path/format mismatch, not real DS errors.
    if semantic_ok and (schema_like or overall >= args.strong_overall) and not (real_ds_flag and numeric < args.strong_numeric):
        return {
            "hybrid_pass": 1,
            "hybrid_reason": "semantic_correctness_despite_schema_or_format_failure; " + "; ".join(reasons),
            "semantic_only_pass": 1,
            "schema_like_failure": schema_like,
            "real_ds_failure_flag": real_ds_flag,
        }

    return {
        "hybrid_pass": 0,
        "hybrid_reason": "semantic_threshold_not_met; " + "; ".join(reasons),
        "semantic_only_pass": 0,
        "schema_like_failure": schema_like,
        "real_ds_failure_flag": real_ds_flag,
    }


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--root", default=".", help="Package root containing report/ and logs/")
    p.add_argument("--trials", type=int, default=3)
    p.add_argument("--numeric", type=float, default=0.70)
    p.add_argument("--ds-validity", type=float, default=0.70)
    p.add_argument("--evidence", type=float, default=0.60)
    p.add_argument("--reasoning", type=float, default=0.55)
    p.add_argument("--overall", type=float, default=0.72, help="Fallback overall threshold if detailed dimensions are missing")
    p.add_argument("--strong-overall", type=float, default=0.80, help="Strong overall can pass even when failure mode text is not schema-like")
    p.add_argument("--strong-numeric", type=float, default=0.80, help="If failure mode is real DS error, require this numeric score to rescue")
    args = p.parse_args()

    root = Path(args.root)
    report = root / "report"
    rows = read_csv(report / "llm_judge_scores.csv")

    out_rows: List[Dict[str, Any]] = []
    for row in rows:
        task = row_get(row, "task", "Task")
        trial = int(float(row_get(row, "trial", "Trial", default="0")))
        det = to_int_reward(row_get(row, "deterministic_reward", "Det Reward", default="0"))
        decision = hybrid_decision(row, args)
        out = {
            "task": task,
            "trial": trial,
            "deterministic_reward": det if det is not None else "missing",
            "overall_score": to_float(row_get(row, "overall_score", "Judge Score")),
            "artifact_compliance": row_get(row, "artifact_compliance"),
            "numeric_correctness": row_get(row, "numeric_correctness"),
            "evidence_grounding": row_get(row, "evidence_grounding"),
            "reasoning_completeness": row_get(row, "reasoning_completeness"),
            "data_science_validity": row_get(row, "data_science_validity"),
            "primary_failure_mode": row_get(row, "primary_failure_mode", "Primary failure mode"),
            **decision,
        }
        out_rows.append(out)

    tasks = sorted({r["task"] for r in out_rows})
    by_task = {t: [r for r in out_rows if r["task"] == t] for t in tasks}

    def task_pass_at_1(rs: List[Dict[str, Any]]) -> int:
        trial1 = next((r for r in rs if int(r["trial"]) == 1), None)
        return int(bool(trial1 and int(trial1["hybrid_pass"]) == 1))

    def task_pass_at_3(rs: List[Dict[str, Any]]) -> int:
        return int(any(int(r["hybrid_pass"]) == 1 for r in rs if 1 <= int(r["trial"]) <= args.trials))

    hybrid_trial_pass = sum(int(r["hybrid_pass"]) for r in out_rows)
    det_trial_pass = sum(1 for r in out_rows if r["deterministic_reward"] == 1)
    pass1 = sum(task_pass_at_1(rs) for rs in by_task.values())
    pass3 = sum(task_pass_at_3(rs) for rs in by_task.values())
    total_tasks = len(tasks)
    scores = [float(r["overall_score"]) for r in out_rows]

    report.mkdir(parents=True, exist_ok=True)
    csv_path = report / "hybrid_scores.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(out_rows[0].keys()))
        writer.writeheader()
        writer.writerows(out_rows)

    summary = {
        "generated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "trials_expected_per_task": args.trials,
        "n_tasks": total_tasks,
        "n_trials": len(out_rows),
        "deterministic_trial_passes": det_trial_pass,
        "hybrid_trial_passes": hybrid_trial_pass,
        "hybrid_pass_at_1_tasks": pass1,
        "hybrid_pass_at_3_tasks": pass3,
        "hybrid_pass_at_1_rate": pass1 / total_tasks if total_tasks else 0,
        "hybrid_pass_at_3_rate": pass3 / total_tasks if total_tasks else 0,
        "mean_llm_judge_score": mean(scores) if scores else 0,
        "median_llm_judge_score": median(scores) if scores else 0,
        "thresholds": vars(args),
    }
    (report / "hybrid_scores.json").write_text(json.dumps({"summary": summary, "rows": out_rows}, indent=2), encoding="utf-8")

    lines = []
    lines.append("# Hybrid Semantic Score Summary\n")
    lines.append(f"Generated: {summary['generated_at']}\n")
    lines.append("\n## Rule\n")
    lines.append("Hybrid pass = deterministic reward pass OR semantic pass despite schema/path/format issues.\n")
    lines.append("Semantic pass uses LLM-judge dimensions and ignores cosmetic schema mismatch only when numeric/data-science correctness is high.\n")
    lines.append("\n## Aggregate\n")
    lines.append(f"- Tasks: **{total_tasks}**\n")
    lines.append(f"- Judged trials: **{len(out_rows)}**\n")
    lines.append(f"- Deterministic trial passes: **{det_trial_pass} / {len(out_rows)}**\n")
    lines.append(f"- Hybrid trial passes: **{hybrid_trial_pass} / {len(out_rows)}**\n")
    lines.append(f"- Hybrid pass@1: **{pass1} / {total_tasks} = {100*summary['hybrid_pass_at_1_rate']:.1f}%**\n")
    lines.append(f"- Hybrid pass@3: **{pass3} / {total_tasks} = {100*summary['hybrid_pass_at_3_rate']:.1f}%**\n")
    lines.append(f"- Mean LLM judge score: **{summary['mean_llm_judge_score']:.3f}**\n")
    lines.append(f"- Median LLM judge score: **{summary['median_llm_judge_score']:.3f}**\n")
    lines.append("\n## Per-task hybrid results\n")
    lines.append("| Task | t1 | t2 | t3 | hybrid pass@1 | hybrid pass@3 |\n")
    lines.append("|---|---:|---:|---:|---:|---:|\n")
    for t in tasks:
        rs = by_task[t]
        vals = {int(r["trial"]): int(r["hybrid_pass"]) for r in rs}
        lines.append(f"| {t} | {vals.get(1, 'missing')} | {vals.get(2, 'missing')} | {vals.get(3, 'missing')} | {task_pass_at_1(rs)} | {task_pass_at_3(rs)} |\n")
    lines.append("\n## Notes\n")
    lines.append("This is a secondary semantic analysis. It does not modify Harbor reward.txt or deterministic pass@k.\n")
    lines.append("Use it to discuss how many deterministic failures were mainly artifact-contract issues versus substantive DS errors.\n")
    (report / "hybrid_scores.md").write_text("".join(lines), encoding="utf-8")

    print((report / "hybrid_scores.md").read_text(encoding="utf-8"))
    print("\nWrote report/hybrid_scores.csv, report/hybrid_scores.json, report/hybrid_scores.md")


if __name__ == "__main__":
    main()
