#!/usr/bin/env bash
set -euo pipefail
MODE="${1:-checks}"
MODEL="${MODEL:-gemini/gemini-3.5-flash}"
MAX_PARALLEL_TASKS="${MAX_PARALLEL_TASKS:-2}"
GEMINI_TRIALS="${GEMINI_TRIALS:-3}"
ROOT="$(cd "$(dirname "$0")" && pwd)"
TMP_TASKS="$(mktemp)"
find "$ROOT/samples" -maxdepth 1 -type d -name 'task-*' | sort > "$TMP_TASKS"
TASK_COUNT=$(wc -l < "$TMP_TASKS" | tr -d ' ')
echo "Real-data 3-dataset fan-out runner"
echo "  mode: $MODE"
echo "  model: $MODEL"
echo "  tasks: $TASK_COUNT"
echo "  max parallel tasks: $MAX_PARALLEL_TASKS"
echo "  gemini trials per task: $GEMINI_TRIALS"
run_one() {
  local task_path="$1"; local mode="$2"; local trial="$3"
  local task_name; task_name=$(basename "$task_path")
  local log_dir="$ROOT/logs/$task_name/command_logs"
  local work_dir="$ROOT/logs/$task_name/work/${mode}_trial_${trial}"
  mkdir -p "$log_dir" "$work_dir"
  local log_file="$log_dir/${mode}_trial_${trial}.log"
  echo "START task=$task_name mode=$mode trial=$trial"
  set +e
  if [[ "$mode" == "gemini" ]]; then
    (cd "$work_dir" && harbor run -p "$task_path" -a terminus-2 -m "$MODEL") > "$log_file" 2>&1
  elif [[ "$mode" == "quality" ]]; then
    (cd "$work_dir" && harbor check "$task_path") > "$log_file" 2>&1
  else
    (cd "$work_dir" && harbor run -p "$task_path" -a "$mode") > "$log_file" 2>&1
  fi
  local code=$?
  echo "$code" > "$log_dir/${mode}_trial_${trial}.exit"
  set -e
  if [[ "$code" -eq 0 ]]; then echo "DONE  task=$task_name mode=$mode trial=$trial"; else echo "FAIL  task=$task_name mode=$mode trial=$trial exit=$code -- see $log_file"; fi
  return 0
}
run_worker() {
  local task_path="$1"
  local task_name; task_name=$(basename "$task_path")
  echo "TASK-WORKER-START $task_name mode=$MODE"
  if [[ "$MODE" == "checks" ]]; then
    run_one "$task_path" oracle 1
    run_one "$task_path" nop 1
  elif [[ "$MODE" == "gemini" ]]; then
    local t
    for t in $(seq 1 "$GEMINI_TRIALS"); do run_one "$task_path" gemini "$t"; done
  elif [[ "$MODE" == "quality" || "$MODE" == "check" ]]; then
    run_one "$task_path" quality 1
  else
    echo "Unknown mode $MODE" >&2; return 1
  fi
  echo "TASK-WORKER-DONE $task_name mode=$MODE"
}
export -f run_one run_worker
export ROOT MODE MODEL GEMINI_TRIALS
cat "$TMP_TASKS" | xargs -I{} -P "$MAX_PARALLEL_TASKS" bash -c 'run_worker "$1"' _ {}
rm -f "$TMP_TASKS"
echo "All requested task workers completed."
