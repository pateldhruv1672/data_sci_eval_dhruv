#!/usr/bin/env python3
"""
Offline LLM-as-judge pass for completed Harbor runs.

This script does NOT modify deterministic verifier rewards. It reads existing Harbor logs
and asks an LLM judge to score each agent trial for evidence grounding, artifact-contract
compliance, reasoning completeness, and data-science validity.

Outputs:
  logs/<task>/llm_judge/gemini_trial_<n>/llm_judge_score.json
  logs/<task>/llm_judge/gemini_trial_<n>/judge_rationale.md
  report/llm_judge_scores.csv
  report/llm_judge_scores.json
  report/llm_judge_scores.md
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import glob
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path.cwd()

SYSTEM_PROMPT = """You are an independent LLM-as-judge for a Harbor data-science agent benchmark.
Your job is to grade the completed agent attempt using only the evidence provided:
- the task instruction,
- deterministic verifier reward and test output,
- available agent trajectory / terminal log excerpts.

Do NOT change the deterministic reward. Your score is an independent secondary signal.
Be strict about artifact contracts, exact schemas, evidence grounding, and data-science correctness.
If the deterministic verifier failed, you may still give partial credit for useful analysis, but artifact_compliance should be low when required outputs/schema are wrong.
If logs show API/runtime failure rather than an actual attempt, mark status as "invalid_run".
Return ONLY valid JSON. No markdown.
"""

USER_TEMPLATE = """Grade this completed Harbor trial.

Task name: {task}
Trial: {trial}
Deterministic reward: {reward}
Command exit status: {cmd_status}

TASK INSTRUCTION:
{instruction}

DETERMINISTIC VERIFIER OUTPUT:
{verifier_stdout}

AGENT TRAJECTORY / TERMINAL EVIDENCE:
{agent_evidence}

Return JSON with exactly these keys:
{{
  "status": "completed" | "invalid_run",
  "overall_score": number between 0 and 1,
  "pass_boolean": boolean,
  "artifact_compliance": number between 0 and 1,
  "numeric_correctness": number between 0 and 1,
  "evidence_grounding": number between 0 and 1,
  "reasoning_completeness": number between 0 and 1,
  "data_science_validity": number between 0 and 1,
  "primary_failure_mode": string,
  "strengths": [string, ...],
  "weaknesses": [string, ...],
  "rationale": string
}}

Scoring guidance:
- 0.90-1.00: fully correct or near-perfect.
- 0.70-0.89: mostly correct but minor issues.
- 0.40-0.69: partial analysis; important artifact/numeric issues remain.
- 0.10-0.39: weak attempt; major missing outputs or incorrect computations.
- 0.00-0.09: no meaningful attempt or invalid run.
pass_boolean should be true only if overall_score >= {pass_threshold}.
"""


def read_text(path: Path, max_chars: int = 20000) -> str:
    if not path or not path.exists() or path.name.startswith("._"):
        return ""
    try:
        text = path.read_text(errors="ignore")
    except Exception as e:
        return f"[Could not read {path}: {e}]"
    if len(text) > max_chars:
        return text[: max_chars // 2] + "\n\n[...TRUNCATED...]\n\n" + text[-max_chars // 2 :]
    return text


def latest_file(pattern: str) -> Optional[Path]:
    files = [Path(p) for p in glob.glob(pattern, recursive=True) if not Path(p).name.startswith("._")]
    files = [p for p in files if p.is_file()]
    if not files:
        return None
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0]


def read_reward(task: str, mode: str, trial: int) -> str:
    p = latest_file(str(ROOT / "logs" / task / "work" / f"{mode}_trial_{trial}" / "jobs" / "**" / "verifier" / "reward.txt"))
    if not p:
        return "missing"
    txt = read_text(p, 100).strip()
    return txt if txt in {"0", "1"} else (txt or "missing")


def read_cmd_status(task: str, mode: str, trial: int) -> str:
    p = ROOT / "logs" / task / "command_logs" / f"{mode}_trial_{trial}.exit"
    if p.exists():
        return read_text(p, 100).strip()
    return "unknown"


def collect_trial_context(task: str, trial: int, evidence_chars: int) -> Dict[str, Any]:
    task_dir = ROOT / "samples" / task
    instruction = read_text(task_dir / "instruction.md", 12000)

    verifier_stdout_path = latest_file(str(ROOT / "logs" / task / "work" / f"gemini_trial_{trial}" / "jobs" / "**" / "verifier" / "test-stdout.txt"))
    verifier_stdout = read_text(verifier_stdout_path, 18000) if verifier_stdout_path else "[No verifier test-stdout.txt found]"

    # Prefer terminal pane and trajectory; include command log tail too.
    pane_path = latest_file(str(ROOT / "logs" / task / "work" / f"gemini_trial_{trial}" / "jobs" / "**" / "agent" / "terminus_2.pane"))
    traj_path = latest_file(str(ROOT / "logs" / task / "work" / f"gemini_trial_{trial}" / "jobs" / "**" / "agent" / "trajectory.json"))
    cmd_log_path = ROOT / "logs" / task / "command_logs" / f"gemini_trial_{trial}.log"

    parts = []
    if pane_path:
        parts.append(f"### terminus_2.pane\n{read_text(pane_path, evidence_chars // 2)}")
    if traj_path:
        parts.append(f"### trajectory.json\n{read_text(traj_path, evidence_chars // 2)}")
    if cmd_log_path.exists():
        parts.append(f"### command log\n{read_text(cmd_log_path, evidence_chars // 2)}")
    agent_evidence = "\n\n".join(parts) if parts else "[No agent evidence found]"

    return {
        "instruction": instruction,
        "verifier_stdout": verifier_stdout,
        "agent_evidence": agent_evidence[:evidence_chars],
        "reward": read_reward(task, "gemini", trial),
        "cmd_status": read_cmd_status(task, "gemini", trial),
        "verifier_stdout_path": str(verifier_stdout_path) if verifier_stdout_path else None,
        "pane_path": str(pane_path) if pane_path else None,
        "trajectory_path": str(traj_path) if traj_path else None,
    }


def parse_json_from_text(text: str) -> Dict[str, Any]:
    text = text.strip()
    # Strip fences if present
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    try:
        return json.loads(text)
    except Exception:
        pass
    # Try first JSON object
    m = re.search(r"\{.*\}", text, flags=re.S)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    return {
        "status": "parse_error",
        "overall_score": None,
        "pass_boolean": False,
        "artifact_compliance": None,
        "numeric_correctness": None,
        "evidence_grounding": None,
        "reasoning_completeness": None,
        "data_science_validity": None,
        "primary_failure_mode": "judge_output_parse_error",
        "strengths": [],
        "weaknesses": ["Judge response was not valid JSON."],
        "rationale": text[:2000],
    }


def clamp01(x: Any) -> Optional[float]:
    try:
        v = float(x)
    except Exception:
        return None
    return max(0.0, min(1.0, v))


def normalize_judge(obj: Dict[str, Any], pass_threshold: float, raw: str) -> Dict[str, Any]:
    score_fields = [
        "overall_score",
        "artifact_compliance",
        "numeric_correctness",
        "evidence_grounding",
        "reasoning_completeness",
        "data_science_validity",
    ]
    for f in score_fields:
        obj[f] = clamp01(obj.get(f))
    if obj.get("overall_score") is None:
        vals = [obj.get(f) for f in score_fields[1:] if obj.get(f) is not None]
        obj["overall_score"] = round(sum(vals) / len(vals), 4) if vals else None
    obj["pass_boolean"] = bool(obj.get("overall_score") is not None and obj["overall_score"] >= pass_threshold)
    obj.setdefault("status", "completed")
    obj.setdefault("primary_failure_mode", "unknown")
    obj.setdefault("strengths", [])
    obj.setdefault("weaknesses", [])
    obj.setdefault("rationale", "")
    obj["raw_output"] = raw
    return obj


def call_litellm(model: str, user_prompt: str, temperature: float, timeout: int) -> str:
    try:
        import litellm  # type: ignore
    except Exception as e:
        raise RuntimeError(f"litellm is not installed/importable: {e}. Try: python3 -m pip install litellm")

    resp = litellm.completion(
        model=model,
        messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": user_prompt}],
        temperature=temperature,
        timeout=timeout,
    )
    return resp.choices[0].message.content or ""


def discover_tasks() -> List[str]:
    d = ROOT / "samples"
    tasks = [p.name for p in d.iterdir() if p.is_dir() and not p.name.startswith("._")]
    return sorted(tasks)


def write_markdown_summary(rows: List[Dict[str, Any]], trials: int, model: str) -> None:
    report = ROOT / "report"
    report.mkdir(exist_ok=True)
    scores = [r["overall_score"] for r in rows if isinstance(r.get("overall_score"), (int, float))]
    n_pass = sum(1 for r in rows if r.get("judge_pass") is True)
    mean_score = statistics.mean(scores) if scores else 0.0
    med_score = statistics.median(scores) if scores else 0.0

    md = []
    md.append("# LLM-as-Judge Score Summary\n")
    md.append(f"Generated: {dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')}\n")
    md.append(f"Judge model: `{model}`\n")
    md.append(f"Trials expected per task: **{trials}**\n")
    md.append("\n## Aggregate\n")
    md.append(f"- Judged trials: **{len(rows)}**\n")
    md.append(f"- Judge pass count: **{n_pass} / {len(rows)}**\n")
    md.append(f"- Mean overall score: **{mean_score:.3f}**\n")
    md.append(f"- Median overall score: **{med_score:.3f}**\n")
    md.append("\n## Per-trial judge scores\n")
    md.append("| Task | Trial | Det Reward | Judge Score | Judge Pass | Primary failure mode |\n")
    md.append("|---|---:|---:|---:|---:|---|\n")
    for r in rows:
        score = r.get("overall_score")
        score_s = "" if score is None else f"{float(score):.3f}"
        md.append(f"| {r['task']} | {r['trial']} | {r['deterministic_reward']} | {score_s} | {int(bool(r.get('judge_pass')))} | {str(r.get('primary_failure_mode','')).replace('|','/')} |\n")
    md.append("\nThe LLM judge is a secondary evaluation channel. It does not modify Harbor deterministic `reward.txt` or pass@k.\n")
    (report / "llm_judge_scores.md").write_text("".join(md))


def write_outputs(rows: List[Dict[str, Any]], trials: int, model: str) -> None:
    report = ROOT / "report"
    report.mkdir(exist_ok=True)
    (report / "llm_judge_scores.json").write_text(json.dumps({"model": model, "trials": trials, "rows": rows}, indent=2))
    with (report / "llm_judge_scores.csv").open("w", newline="") as f:
        fieldnames = ["task", "trial", "deterministic_reward", "cmd_status", "overall_score", "judge_pass", "artifact_compliance", "numeric_correctness", "evidence_grounding", "reasoning_completeness", "data_science_validity", "primary_failure_mode", "judge_path"]
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k) for k in fieldnames})
    write_markdown_summary(rows, trials, model)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", type=int, default=3)
    ap.add_argument("--model", default=os.environ.get("LLM_JUDGE_MODEL", "gemini/gemini-3.5-flash"))
    ap.add_argument("--pass-threshold", type=float, default=0.70)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--timeout", type=int, default=120)
    ap.add_argument("--sleep", type=float, default=0.5, help="Delay between judge calls to avoid rate limits.")
    ap.add_argument("--evidence-chars", type=int, default=20000)
    ap.add_argument("--tasks", nargs="*", default=None)
    ap.add_argument("--dry-run", action="store_true", help="Create prompt preview files without calling the model.")
    ap.add_argument("--overwrite", action="store_true")
    args = ap.parse_args()

    tasks = args.tasks or discover_tasks()
    if not tasks:
        print("No tasks found under samples/", file=sys.stderr)
        return 2

    rows: List[Dict[str, Any]] = []
    total = len(tasks) * args.trials
    count = 0
    for task in tasks:
        for trial in range(1, args.trials + 1):
            count += 1
            outdir = ROOT / "logs" / task / "llm_judge" / f"gemini_trial_{trial}"
            outdir.mkdir(parents=True, exist_ok=True)
            score_path = outdir / "llm_judge_score.json"
            rationale_path = outdir / "judge_rationale.md"
            prompt_path = outdir / "judge_prompt.txt"
            if score_path.exists() and not args.overwrite:
                try:
                    existing = json.loads(score_path.read_text())
                    rows.append(existing.get("summary_row", existing))
                    print(f"SKIP existing judge score: {task} trial {trial}")
                    continue
                except Exception:
                    pass

            ctx = collect_trial_context(task, trial, args.evidence_chars)
            user_prompt = USER_TEMPLATE.format(
                task=task,
                trial=trial,
                reward=ctx["reward"],
                cmd_status=ctx["cmd_status"],
                instruction=ctx["instruction"],
                verifier_stdout=ctx["verifier_stdout"],
                agent_evidence=ctx["agent_evidence"],
                pass_threshold=args.pass_threshold,
            )
            prompt_path.write_text(user_prompt)
            print(f"JUDGE {count}/{total}: {task} trial {trial}")
            if args.dry_run:
                judge_obj = {
                    "status": "dry_run",
                    "overall_score": None,
                    "pass_boolean": False,
                    "artifact_compliance": None,
                    "numeric_correctness": None,
                    "evidence_grounding": None,
                    "reasoning_completeness": None,
                    "data_science_validity": None,
                    "primary_failure_mode": "dry_run",
                    "strengths": [],
                    "weaknesses": [],
                    "rationale": "Dry run only; no model call made.",
                    "raw_output": "",
                }
            else:
                try:
                    raw = call_litellm(args.model, user_prompt, args.temperature, args.timeout)
                    judge_obj = normalize_judge(parse_json_from_text(raw), args.pass_threshold, raw)
                except Exception as e:
                    raw = f"ERROR: {type(e).__name__}: {e}"
                    judge_obj = {
                        "status": "error",
                        "overall_score": None,
                        "pass_boolean": False,
                        "artifact_compliance": None,
                        "numeric_correctness": None,
                        "evidence_grounding": None,
                        "reasoning_completeness": None,
                        "data_science_validity": None,
                        "primary_failure_mode": "judge_call_error",
                        "strengths": [],
                        "weaknesses": [raw],
                        "rationale": raw,
                        "raw_output": raw,
                    }

            summary_row = {
                "task": task,
                "trial": trial,
                "deterministic_reward": ctx["reward"],
                "cmd_status": ctx["cmd_status"],
                "overall_score": judge_obj.get("overall_score"),
                "judge_pass": judge_obj.get("pass_boolean"),
                "artifact_compliance": judge_obj.get("artifact_compliance"),
                "numeric_correctness": judge_obj.get("numeric_correctness"),
                "evidence_grounding": judge_obj.get("evidence_grounding"),
                "reasoning_completeness": judge_obj.get("reasoning_completeness"),
                "data_science_validity": judge_obj.get("data_science_validity"),
                "primary_failure_mode": judge_obj.get("primary_failure_mode"),
                "judge_path": str(score_path),
            }
            judge_obj["model"] = args.model
            judge_obj["task"] = task
            judge_obj["trial"] = trial
            judge_obj["deterministic_reward"] = ctx["reward"]
            judge_obj["context_paths"] = {k: v for k, v in ctx.items() if k.endswith("_path")}
            judge_obj["summary_row"] = summary_row
            score_path.write_text(json.dumps(judge_obj, indent=2))
            rationale_path.write_text(str(judge_obj.get("rationale", "")) + "\n\n## Raw judge output\n\n" + str(judge_obj.get("raw_output", "")))
            rows.append(summary_row)
            time.sleep(args.sleep)

    write_outputs(rows, args.trials, args.model)
    print("\nWrote:")
    print("  report/llm_judge_scores.csv")
    print("  report/llm_judge_scores.json")
    print("  report/llm_judge_scores.md")
    print("  logs/<task>/llm_judge/gemini_trial_<n>/llm_judge_score.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
