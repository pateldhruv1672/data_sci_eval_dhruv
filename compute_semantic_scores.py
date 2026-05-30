#!/usr/bin/env python3
"""
Compute a semantic / data-correctness score from verifier component_scores.json.

This is intentionally NOT an LLM-judge heuristic. It reads the task verifier's
component scores, which are produced by comparing the agent's generated output
artifacts against values recomputed from the real dataset.

The goal is to answer: ignoring cosmetic schema/key/path mismatches, did the
agent return substantively correct data?
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path.cwd()


def read_text(path: Path) -> Optional[str]:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except Exception:
        return None


def parse_reward(text: Optional[str]) -> str:
    if text is None:
        return "missing"
    s = text.strip().splitlines()[0] if text.strip() else ""
    if s in {"0", "1"}:
        return s
    try:
        return "1" if float(s) >= 1.0 else "0"
    except Exception:
        return "invalid"


def latest(paths: List[Path]) -> Optional[Path]:
    if not paths:
        return None
    return max(paths, key=lambda p: p.stat().st_mtime)


def find_reward(task: str, mode: str) -> Tuple[str, Optional[Path]]:
    base = ROOT / "logs" / task / "work" / mode
    paths = list(base.glob("jobs/**/verifier/reward.txt"))
    p = latest(paths)
    if p is None:
        return "missing", None
    return parse_reward(read_text(p)), p


def find_components(task: str, mode: str) -> Tuple[Dict[str, Any], Optional[Path]]:
    base = ROOT / "logs" / task / "work" / mode
    paths = list(base.glob("jobs/**/verifier/component_scores.json"))
    p = latest(paths)
    if p is None:
        return {}, None
    try:
        return json.loads(p.read_text(encoding="utf-8", errors="replace")), p
    except Exception:
        return {}, p


def fval(obj: Dict[str, Any], key: str) -> Optional[float]:
    if key not in obj:
        return None
    try:
        return float(obj[key])
    except Exception:
        return None


def mean(xs: List[float]) -> float:
    return sum(xs) / len(xs) if xs else 0.0


def pass_component(value: Optional[float], threshold: float, *, ignore_missing: bool = True) -> bool:
    if value is None:
        return ignore_missing
    return value >= threshold


def semantic_pass_from_components(comp: Dict[str, Any], reward: str, args: argparse.Namespace) -> Tuple[bool, str]:
    """Return semantic pass and explanation.

    This ignores schema_coverage by design. It does not ignore wrong data:
    row_set_correctness, numeric_correctness, categorical_correctness, and
    semantic_correctness are checked from the verifier's actual comparisons.
    """
    if reward == "1":
        return True, "deterministic_pass"
    if not comp:
        return False, "missing_component_scores"

    artifacts = fval(comp, "artifacts_present")
    row_set = fval(comp, "row_set_correctness")
    numeric = fval(comp, "numeric_correctness")
    categorical = fval(comp, "categorical_correctness")
    semantic = fval(comp, "semantic_correctness")
    overall = fval(comp, "overall")

    checks = []
    checks.append(("artifacts_present", artifacts, args.min_artifacts, False))
    checks.append(("row_set_correctness", row_set, args.min_row_set, True))
    checks.append(("numeric_correctness", numeric, args.min_numeric, True))
    checks.append(("categorical_correctness", categorical, args.min_categorical, True))
    checks.append(("semantic_correctness", semantic, args.min_semantic, True))
    checks.append(("overall", overall, args.min_overall, True))

    failed = []
    for name, val, thresh, ignore_missing in checks:
        if not pass_component(val, thresh, ignore_missing=ignore_missing):
            failed.append(f"{name}={val}<{thresh}")

    if failed:
        return False, "; ".join(failed)
    return True, "semantic_data_pass_ignoring_schema"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--min-artifacts", type=float, default=0.95)
    ap.add_argument("--min-row-set", type=float, default=0.80)
    ap.add_argument("--min-numeric", type=float, default=0.80)
    ap.add_argument("--min-categorical", type=float, default=0.70)
    ap.add_argument("--min-semantic", type=float, default=0.70)
    ap.add_argument("--min-overall", type=float, default=0.65)
    args = ap.parse_args()

    logs_dir = ROOT / "logs"
    report_dir = ROOT / "report"
    report_dir.mkdir(exist_ok=True)
    tasks = sorted([p.name for p in logs_dir.iterdir() if p.is_dir() and p.name.startswith("task-")]) if logs_dir.exists() else []

    rows: List[Dict[str, Any]] = []
    for task in tasks:
        oracle, _ = find_reward(task, "oracle_trial_1")
        nop, _ = find_reward(task, "nop_trial_1")
        for trial in range(1, args.trials + 1):
            mode = f"gemini_trial_{trial}"
            reward, reward_path = find_reward(task, mode)
            comp, comp_path = find_components(task, mode)
            spass, reason = semantic_pass_from_components(comp, reward, args)
            failures = comp.get("failures", []) if isinstance(comp, dict) else []
            if isinstance(failures, list):
                failure_preview = " | ".join(str(x) for x in failures[:3])
            else:
                failure_preview = str(failures)
            rows.append({
                "task": task,
                "trial": trial,
                "oracle": oracle,
                "nop": nop,
                "deterministic_reward": reward,
                "semantic_pass": int(spass),
                "semantic_reason": reason,
                "artifacts_present": fval(comp, "artifacts_present"),
                "schema_coverage_ignored": fval(comp, "schema_coverage"),
                "row_set_correctness": fval(comp, "row_set_correctness"),
                "numeric_correctness": fval(comp, "numeric_correctness"),
                "categorical_correctness": fval(comp, "categorical_correctness"),
                "semantic_correctness": fval(comp, "semantic_correctness"),
                "overall_component_score": fval(comp, "overall"),
                "failure_preview": failure_preview,
                "component_scores_path": str(comp_path) if comp_path else "",
                "reward_path": str(reward_path) if reward_path else "",
            })

    # Aggregate per task.
    task_rows: List[Dict[str, Any]] = []
    for task in tasks:
        trs = [r for r in rows if r["task"] == task]
        det_t1 = trs[0]["deterministic_reward"] if trs else "missing"
        sem_t1 = trs[0]["semantic_pass"] if trs else 0
        det_pass3 = any(r["deterministic_reward"] == "1" for r in trs)
        sem_pass3 = any(int(r["semantic_pass"]) == 1 for r in trs)
        task_rows.append({
            "task": task,
            "oracle": trs[0]["oracle"] if trs else "missing",
            "nop": trs[0]["nop"] if trs else "missing",
            "det_pass@1": int(det_t1 == "1"),
            "det_pass@3": int(det_pass3),
            "semantic_pass@1": int(sem_t1),
            "semantic_pass@3": int(sem_pass3),
        })

    # Write CSV.
    csv_path = report_dir / "semantic_scores.csv"
    fieldnames = list(rows[0].keys()) if rows else ["task"]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader(); w.writerows(rows)

    json_path = report_dir / "semantic_scores.json"
    json_path.write_text(json.dumps({"rows": rows, "tasks": task_rows}, indent=2), encoding="utf-8")

    n_tasks = len(tasks)
    det_pass1 = sum(t["det_pass@1"] for t in task_rows)
    det_pass3 = sum(t["det_pass@3"] for t in task_rows)
    sem_pass1 = sum(t["semantic_pass@1"] for t in task_rows)
    sem_pass3 = sum(t["semantic_pass@3"] for t in task_rows)
    observed = [r for r in rows if r["deterministic_reward"] not in {"missing", "invalid"}]
    sem_trial_success = sum(int(r["semantic_pass"]) for r in observed)
    det_trial_success = sum(1 for r in observed if r["deterministic_reward"] == "1")
    comp_scores = [r["overall_component_score"] for r in rows if isinstance(r["overall_component_score"], (int, float))]

    md = []
    md.append("# Semantic Data-Correctness Score Summary\n")
    md.append(f"Generated: {dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}\n")
    md.append("\nThis diagnostic score is computed from `component_scores.json` generated by each task verifier. It ignores cosmetic `schema_coverage` mismatches and checks whether the produced output data was substantively correct. It is separate from Harbor deterministic reward.\n")
    md.append("\n## Aggregate\n")
    md.append(f"- Tasks: **{n_tasks}**\n")
    md.append(f"- Trials expected per task: **{args.trials}**\n")
    md.append(f"- Deterministic pass@1: **{det_pass1} / {n_tasks} = {(det_pass1/max(1,n_tasks))*100:.1f}%**\n")
    md.append(f"- Deterministic pass@3: **{det_pass3} / {n_tasks} = {(det_pass3/max(1,n_tasks))*100:.1f}%**\n")
    md.append(f"- Semantic pass@1 ignoring schema: **{sem_pass1} / {n_tasks} = {(sem_pass1/max(1,n_tasks))*100:.1f}%**\n")
    md.append(f"- Semantic pass@3 ignoring schema: **{sem_pass3} / {n_tasks} = {(sem_pass3/max(1,n_tasks))*100:.1f}%**\n")
    md.append(f"- Trial-level deterministic success: **{det_trial_success} / {len(observed)} = {(det_trial_success/max(1,len(observed)))*100:.1f}%**\n")
    md.append(f"- Trial-level semantic success ignoring schema: **{sem_trial_success} / {len(observed)} = {(sem_trial_success/max(1,len(observed)))*100:.1f}%**\n")
    if comp_scores:
        md.append(f"- Mean component overall score: **{mean([float(x) for x in comp_scores]):.3f}**\n")
    md.append("\n## Per-task results\n\n")
    md.append("| Task | Oracle | Nop | Det pass@1 | Det pass@3 | Semantic pass@1 | Semantic pass@3 |\n")
    md.append("|---|---:|---:|---:|---:|---:|---:|\n")
    for t in task_rows:
        md.append(f"| {t['task']} | {t['oracle']} | {t['nop']} | {t['det_pass@1']} | {t['det_pass@3']} | {t['semantic_pass@1']} | {t['semantic_pass@3']} |\n")
    md.append("\n## Per-trial component scores\n\n")
    md.append("| Task | Trial | Det reward | Sem pass | Numeric | Row set | Categorical | Semantic | Overall | Reason |\n")
    md.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---|\n")
    for r in rows:
        md.append(
            f"| {r['task']} | {r['trial']} | {r['deterministic_reward']} | {r['semantic_pass']} | "
            f"{r['numeric_correctness']} | {r['row_set_correctness']} | {r['categorical_correctness']} | "
            f"{r['semantic_correctness']} | {r['overall_component_score']} | {str(r['semantic_reason']).replace('|','/')} |\n"
        )
    md_path = report_dir / "semantic_scores.md"
    md_path.write_text("".join(md), encoding="utf-8")

    print(f"Wrote {csv_path}")
    print(f"Wrote {json_path}")
    print(f"Wrote {md_path}")


if __name__ == "__main__":
    main()
