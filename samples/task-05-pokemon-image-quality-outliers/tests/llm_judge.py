#!/usr/bin/env python3
import json, os, glob
from pathlib import Path

outdir = Path('/logs/llm_judge')
outdir.mkdir(parents=True, exist_ok=True)
score_path = outdir / 'llm_judge_score.json'
rationale_path = outdir / 'judge_rationale.md'

if os.environ.get('ENABLE_LLM_JUDGE') != '1':
    score_path.write_text(json.dumps({"enabled": False, "score": None, "status": "skipped", "reason": "Set ENABLE_LLM_JUDGE=1 to run the independent LLM judge."}, indent=2))
    rationale_path.write_text('LLM judge skipped because ENABLE_LLM_JUDGE is not set.\n')
    raise SystemExit(0)

try:
    import litellm
except Exception as e:
    score_path.write_text(json.dumps({"enabled": True, "score": None, "status": "error", "reason": f"litellm import failed: {e}"}, indent=2))
    raise SystemExit(0)

model = os.environ.get('LLM_JUDGE_MODEL', os.environ.get('MODEL', 'gemini/gemini-3.5-flash'))
files = []
for pattern in ['/workspace/*.json','/workspace/*.csv','/workspace/*.md']:
    for f in sorted(glob.glob(pattern)):
        try:
            txt = Path(f).read_text(errors='ignore')[:4000]
            files.append(f'### {Path(f).name}\n```\n{txt}\n```')
        except Exception:
            pass
prompt = """You are an independent data-science evaluation judge. Grade the submitted artifacts for evidence grounding, completeness, and whether the written explanation is consistent with the generated tables. Return JSON with keys score (0-1), strengths, weaknesses, and pass_boolean. Do not change deterministic reward."""
content = '\n\n'.join(files)[:14000]
try:
    resp = litellm.completion(model=model, messages=[{"role":"system","content":prompt},{"role":"user","content":content}])
    text = resp.choices[0].message.content
    rationale_path.write_text(text)
    # Keep robust: store raw judge output even if not valid JSON.
    score_path.write_text(json.dumps({"enabled": True, "status": "completed", "model": model, "raw_output": text}, indent=2))
except Exception as e:
    score_path.write_text(json.dumps({"enabled": True, "score": None, "status": "error", "reason": str(e), "model": model}, indent=2))
