# Mini Eval for Real-Data Data-Science Agents

**Author:** Dhruvkumar Patel  
**Target model:** `gemini/gemini-3.5-flash`  
**Framework:** Harbor  
**Final task count:** 10  
**Primary result:** deterministic pass@3 = **2 / 10 = 20.0%**, below the required <30% difficulty bar.

## Background

This take-home asks for a mini evaluation suite for data-science agents. I scoped the eval around a practical failure mode: **LLM data-science agents can often write plausible analysis, but still fail to deliver reliable, reproducible, production-consumable DS artifacts**. In industry, a data scientist is often not just asked to train a model. They must inspect messy files, preserve business definitions, reconcile text/table/image evidence, produce exact CSV/JSON artifacts, and answer multiple follow-up questions without drifting from the original definitions.

I used Harbor because it provides the same structure that makes terminal-agent benchmarks useful: an instruction, a sandboxed environment, an agent, a trajectory, and a verifier. The tasks can be run in fan-out mode across multiple workers, while retries/trials for a single task run sequentially inside that task's worker. The final submission contains `samples/`, `logs/`, and `report/`, with three Gemini trials per task captured in the logs.

## Glossary

- **Harbor** - open-source framework used here to author tasks, run agents against them, and capture trajectories. See Harbor getting-started docs: https://www.harborframework.com/docs/getting-started.
- **Task** - a single verifiable problem with an instruction, an environment, and a verifier.
- **Environment** - the sandboxed world the agent acts in: container image, available tools, files on disk, and package dependencies.
- **Agent** - the LLM-plus-scaffolding under test, here `terminus-2` with `gemini/gemini-3.5-flash`.
- **Verifier** - code that inspects the final post-execution state and emits reward. In these Harbor tasks this is driven by `tests/test.sh` and `tests/test_outputs.py`.
- **Reward** - scalar score used for official pass/fail. The deterministic reward is the official pass@k signal.
- **Trajectory** - the captured execution trace: messages, tool calls, observations, actions, and final output. Harbor stores these under each `jobs/<job>/<trial>/agent/trajectory.json` directory.
- **Headroom** - the gap between current model performance and achievable performance. The final set targets enough headroom for post-training or RL data to improve agents.
- **pass@k** - fraction of tasks where at least one of k attempts passes the verifier. This eval uses pass@3 as the difficulty bar.

## The Ask and How This Submission Addresses It

The assignment asks for 5-10 Harbor-format data-science tasks that come from a real distribution and leave sufficient headroom against Gemini 3.5 Flash. This submission includes exactly **10** fully built tasks. Each task has a Harbor-style directory with instructions, Docker environment, tests, and a reference solution. Each task was run with oracle, nop, and at least three Gemini trials. The final package includes:

- `samples/` - 10 Harbor-format DS tasks.
- `logs/` - oracle, nop, and 3 Gemini trials per task.
- `report/` - this report plus result summaries.

I deliberately used **three real Kaggle datasets** rather than creating synthetic data. One dataset, Hotel Booking Demand, is relatively common and useful because it resembles operational analytics work. The other two datasets, Women's E-Commerce Clothing Reviews and Pokemon Images, are less common in agent benchmarks and add text+tabular and image/file-system modalities. I avoided derived train/test splits and generated no synthetic rows, labels, images, or charts.

## Why This Slice of Data Science?

Most Kaggle examples emphasize traditional exploratory data analysis, model training, leaderboard submissions, or fine-tuning. Those are important, but they do not fully represent the day-to-day work that data scientists perform in companies. Real DS work often involves token-heavy, manual, multi-turn interactions: clarifying business definitions, recomputing KPIs, checking data quality, reconciling text with structured columns, validating image/file inventories, and packaging results for downstream systems.

This eval therefore focuses on **insight-oriented operational DS workflows** rather than model leaderboard tasks. The failure mode is not simply "can the model write pandas code?" The benchmark asks whether the agent can:

1. correctly interpret task-specific business definitions,
2. compute row sets, groups, metrics, and outliers from real files,
3. handle multiple modalities such as tables, text, and images,
4. maintain definitions across multi-query workflows,
5. produce complete artifacts that downstream systems can verify.

## Dataset Distribution

The tasks use a compact real-data distribution designed to run on a MacBook-class machine while still exposing realistic DS failures.

| Dataset | Why included | Role in eval |
|---|---|---|
| Hotel Booking Demand | Common Kaggle dataset | Operational hotel analytics, cancellation risk, data quality, multi-query KPI workflows |
| Women's E-Commerce Clothing Reviews | Less common for agent evals | Text+tabular contradictions, keyword-conditioned product insights, merchandising workflows |
| Pokemon Images Dataset | Less common for DS-agent evals | Image inventory, file-path normalization, visual-quality outlier detection |

## Task Distribution and Purpose

The task mix follows the assignment hint to push beyond clean text and standard EDA. It contains 3 tabular tasks, 2 image/multimodal tasks, 2 text+tabular tasks, and 3 multi-query workflows.

| Task name | Why this task was created | How agents are benchmarked | How it helps improve LLM agents |
|---|---|---|---|
| Hotel cancellation segment audit | Measure whether an agent can identify cancellation segments rather than do generic hotel EDA. | A DS agent must compute row sets, segment groups, and cancellation statistics from real operational data. | Improves agents by training them to turn business definitions into exact groupby workflows and stable artifacts. |
| Hotel lead-time revenue risk | Measure risk analysis across lead-time bands and hotel types. | Benchmarks binning, rate calculations, and top-risk identification, which are common in revenue operations. | Teaches agents to preserve analyst-defined bins and connect statistics to operational risk. |
| Hotel data-quality contract | Measure production-readiness profiling rather than model fitting. | Benchmarks null counting, duplicate checks, categorical profiling, and contract generation. | Improves agents that will be used in ETL or data-observability settings. |
| Pokemon image inventory audit | Measure multimodal/file-system perception on an uncommon image dataset. | Benchmarks file enumeration, path normalization, image dimensions, and checksums. | Improves agents that must audit image corpora before model training or labeling. |
| Pokemon image quality outliers | Measure visual data QA, not classification. | Benchmarks brightness/size outlier detection and image-statistic computation. | Improves agents by exposing failures in image preprocessing and data-cleaning workflows. |
| Clothing review contradiction audit | Measure text+tabular contradiction detection. | Benchmarks alignment between review text, rating, recommendation, and catalog fields. | Improves agents that must reconcile qualitative evidence with structured product metadata. |
| Clothing keyword rating gap | Measure text-conditioned aggregate analysis. | Benchmarks keyword filtering, rating gaps, review-length calculations, and category comparisons. | Improves agents used for token-heavy manual merchandising analysis. |
| Hotel multi-query cancellation workflow | Measure cumulative analysis over several dependent business questions. | Benchmarks whether the agent keeps definitions consistent across multiple outputs. | Improves long-horizon DS agents that must maintain state across iterative questions. |
| Clothing merchandising workflow | Measure multi-step merchandising insights from review text and metadata. | Benchmarks category ranking, negative-signal detection, and artifact completeness. | Improves agents that support product analytics teams with repeated exploratory queries. |
| Cross-dataset readiness workflow | Measure cross-dataset ingestion and readiness auditing. | Benchmarks whether the agent can inventory different modalities and produce a readiness summary. | Improves agents that prepare heterogeneous datasets for downstream training/evaluation. |

## Verifier Design

I used three complementary scoring views.

### 1. Deterministic Harbor reward

This is the official pass@k metric. A task passes only when the final artifacts satisfy the verifier. The verifier checks row sets, numeric values, categorical values, metric definitions, path normalization, and required artifacts. This is the production-valid score: would a downstream system accept the agent's output?

### 2. Semantic component scoring

Each verifier also writes `component_scores.json`. This diagnostic score ignores purely cosmetic schema/key naming differences and checks whether the returned data is substantively correct. It separates true data-science failures from harmless naming mismatches.

### 3. LLM-as-judge

A separate offline judge scores artifact compliance, numeric correctness, evidence grounding, reasoning completeness, and data-science validity. It does **not** change the Harbor reward. I used it as a secondary lens to compare strict production correctness with qualitative partial credit.

This combination directly addresses the assignment's request to experiment with deterministic vs LLM-as-judge and binary vs fractional reward. Deterministic reward is used for pass@k; semantic and LLM-judge scores diagnose why attempts failed.

## Difficulty Profile

| Metric | Result | Interpretation |
|---|---|---|
| Oracle solvability | 10 / 10 | All tasks were solvable by the reference solution. |
| Nop sanity check | 10 / 10 reward 0 | No task passed by doing nothing. |
| Gemini deterministic pass@1 | 2 / 10 = 20.0% | Strict production-artifact reward. |
| Gemini deterministic pass@3 | 2 / 10 = 20.0% | Meets the target of <30% pass@3. |
| Trial-level deterministic success | 4 / 30 = 13.3% | Thirty completed Gemini trials, four strict passes. |
| Semantic pass@3 ignoring cosmetic schema | 4 / 10 = 40.0% | Diagnostic score: substantive data correctness when schema/path aliases are tolerated. |
| LLM-as-judge pass count | 5 / 30 | Secondary qualitative channel; it does not alter Harbor reward. |

### Per-task pass profile

| Task name | Dataset | Det pass@1 | Det pass@3 | Semantic pass@1 | Semantic pass@3 |
|---|---|---|---|---|---|
| Hotel cancellation segment audit | Hotel Booking Demand | 1 | 1 | 1 | 1 |
| Hotel lead-time revenue risk | Hotel Booking Demand | 0 | 0 | 0 | 0 |
| Hotel data-quality contract | Hotel Booking Demand | 1 | 1 | 1 | 1 |
| Pokemon image inventory audit | Pokemon Images Dataset | 0 | 0 | 0 | 0 |
| Pokemon image quality outliers | Pokemon Images Dataset | 0 | 0 | 0 | 1 |
| Clothing review contradiction audit | Women E-Commerce Clothing Reviews | 0 | 0 | 0 | 0 |
| Clothing keyword rating gap | Women E-Commerce Clothing Reviews | 0 | 0 | 1 | 1 |
| Hotel multi-query cancellation workflow | Hotel Booking Demand | 0 | 0 | 0 | 0 |
| Clothing merchandising workflow | Women E-Commerce Clothing Reviews | 0 | 0 | 0 | 0 |
| Cross-dataset readiness workflow | All three datasets | 0 | 0 | 0 | 0 |

### Difficulty curve

The official deterministic pass@3 is 20%, meeting the required <30% headroom target. The semantic pass@3 is higher at 40%, which is a useful diagnostic: some Gemini attempts got the substance right but still failed production-verifier requirements.

Text plot summary: deterministic pass@3 passes Hotel cancellation segment audit and Hotel data-quality contract only; semantic pass@3 additionally credits Pokemon image quality outliers and Clothing keyword rating gap. Visual charts for these curves are included as PNG files under report/plots.

![Per-task pass@3 comparison](report/plots/pass3_comparison.png)

![Aggregate success rates](report/plots/aggregate_rates.png)

## What the Results Mean

The model did **not** fail every task. It passed the deterministic verifier on two task families: Hotel cancellation segment audit and Hotel data-quality contract. It also achieved semantic passes on Pokemon image quality outliers and Clothing keyword rating gap. This matters because it shows the eval is not impossible or broken.

The gap between deterministic pass@3 (20%) and semantic pass@3 (40%) is the central finding. Gemini sometimes finds substantively correct data but remains unreliable at producing complete, production-valid artifacts across task definitions, row sets, numeric checks, and multi-step workflows. This is a realistic failure mode for data-science agents: a nearly correct analysis is not enough if it cannot be consumed by a downstream pipeline or audited reliably.

## Failure Analysis

| Task name | Outcome | Diagnosis |
|---|---|---|
| Hotel lead-time revenue risk | 0 / 3 strict, 0 / 3 semantic | The model missed expected lead-time bands and top-risk values. Component scores show row-set correctness 0.556 and categorical correctness 0.5, indicating wrong bin/row selection rather than only formatting. |
| Hotel multi-query cancellation workflow | 0 / 3 strict, 0 / 3 semantic | The model preserved some row structure but failed numeric definitions; trial 1 numeric correctness was 0.038. This suggests the agent drifted from the KPI definitions across the multi-query workflow. |
| Cross-dataset readiness workflow | 0 / 3 strict, 0 / 3 semantic | The model failed to inventory expected datasets, file counts, image counts, and column profiles. This is a real cross-modal ingestion failure, not merely a JSON naming issue. |
| Clothing contradiction audit | 0 / 3 strict, 0 / 3 semantic | The agent produced artifacts, but row-set correctness was 0.0 for all trials: it summarized a different contradiction concept than the specified one. |
| Pokemon image quality outliers | 0 / 3 strict, 2 / 3 semantic | This task reveals the useful verifier distinction: Gemini often found substantively plausible image outliers but missed production artifact requirements. It is a partial success semantically, not a total failure. |

Across failures, the dominant patterns were:

- wrong row set or grouping definition,
- incorrect metric or aggregation in multi-query workflows,
- incomplete cross-dataset inventory,
- image/file path or outlier-method mistakes,
- partial analysis that did not become a complete production artifact.

Importantly, the semantic scorer helped avoid over-claiming. Some deterministic failures were largely artifact-compliance failures; others, especially the multi-query and cross-dataset tasks, were genuine data-correctness failures.

## Trajectory Drill-Down

Harbor trajectories are the main debugging surface for understanding why a task failed because they show the exact sequence of file inspections, tool calls, intermediate outputs, and final artifacts. Reading the traces across all 10 tasks shows that the failures were not random; they clustered around a few repeatable breakdowns.

Task-by-task drill-down:

1. **Hotel cancellation segment audit** - mostly successful, with 2/3 deterministic passes. The traces show the agent generally kept the correct grouping and rounding behavior, but one trial serialized the top-risk segment in the wrong JSON shape, so this was a schema miss rather than a computation miss.
2. **Hotel lead-time revenue risk** - hard fail across all 3 trials. The trajectories show plausible-looking aggregation, but every run drifted on the JSON summary contract, with missing or misnested fields instead of the expected artifact structure.
3. **Hotel data-quality contract** - mostly successful, with 2/3 deterministic passes. The single miss was a narrow schema issue (`column_names` vs `columns`), which makes this a near-miss rather than a substantive data problem.
4. **Pokemon image inventory audit** - hard fail across all 3 trials. The agent repeatedly worked through image processing and path normalization, but the verifier rejected the outputs for numeric brightness and categorical issues as well as relative-path formatting.
5. **Pokemon image quality outliers** - deterministic fail in all 3 trials (0/3 strict), with semantic near-misses in trials 2 and 3. The strict verifier rewards are all zero, and the best trial is only a secondary (non-deterministic) success signal.
6. **Clothing review contradiction audit** - hard fail across all 3 trials. The agents correctly identified contradiction-like examples, but the summary artifact schema was wrong in every trace, including an incorrect aggregation shape in one run.
7. **Clothing keyword rating gap** - hard fail across all 3 trials. This is the clearest numeric-correctness failure: the files were produced, but the verifier consistently rejected the metric calculations, which points to a definition mismatch rather than a file-writing issue.
8. **Hotel multi-query cancellation workflow** - hard fail across all 3 trials. The traces show the right high-level workflow, but the contract was violated by schema and formatting mistakes such as not combining `arrival_year_month` and missing required columns.
9. **Clothing multiquery merchandising workflow** - hard fail across all 3 trials. The workflow was executed, but the runs drifted into schema mismatches, column-name errors, and one trial that failed to produce the required artifacts at all.
10. **Cross-dataset readiness workflow** - hard fail across all 3 trials. The main issue was incomplete or incorrect inventory schema, plus one trace that hardcoded image-profile attributes instead of reading them from the data.

Across the suite, the dominant failure modes were:

- schema drift, especially wrong nesting, wrong keys, and missing required fields,
- semantic near-misses where the analysis was plausible but the artifact contract was wrong,
- incomplete artifact sets or outputs that stopped before verifier-complete state,
- formatting and normalization errors such as path prefixes, combined date fields, and exact column names,
- image-task sensitivity to preprocessing details like brightness handling and relative-path normalization,
- overconfidence after file generation, where the agent declared success before the verifier-equivalent checks were actually satisfied.

The useful debugging question for each failed task is not just "did it fail?" but "where did the trace diverge from the task contract?" In practice that means checking whether the agent inspected the right surface, preserved the right metric definition, and emitted the right schema. Once a failure is tagged that way, the trajectory becomes reusable for repair or training instead of being just a dead-end log.

Concrete trace moments from this run bundle:

- Task 05 strict failure evidence: logs/task-05-pokemon-image-quality-outliers/work/gemini_trial_1/jobs/2026-05-29__19-44-13/task-05-pokemon-image-quality-ou__wphzYHK/verifier/reward.txt = 0, logs/task-05-pokemon-image-quality-outliers/work/gemini_trial_2/jobs/2026-05-29__19-47-47/task-05-pokemon-image-quality-ou__Pg4RzPC/verifier/reward.txt = 0, logs/task-05-pokemon-image-quality-outliers/work/gemini_trial_3/jobs/2026-05-29__19-51-22/task-05-pokemon-image-quality-ou__yab8Fm7/verifier/reward.txt = 0.
- Task 08 trial 1 trace and failure mode: logs/task-08-hotel-multiquery-cancellation-workflow/work/gemini_trial_1/jobs/2026-05-29__19-50-00/task-08-hotel-multiquery-cancell__8yXZ3Sd/agent/trajectory.json with judge note in report/llm_judge_scores.md: "Schema mismatch and incorrect aggregation/formatting (e.g., missing YYYY-MM format for arrival_year_month in Q1)."
- Task 09 trial 3 trace and artifact failure: logs/task-09-clothing-multiquery-merchandising-workflow/work/gemini_trial_3/jobs/2026-05-29__20-04-02/task-09-clothing-multiquery-merc__sipu2SZ/agent/trajectory.json with judge note in report/llm_judge_scores.md: "missing_artifacts".
- Task 04 trial 3 trace and path-format failure: logs/task-04-pokemon-image-inventory-audit/work/gemini_trial_3/jobs/2026-05-29__19-47-27/task-04-pokemon-image-inventory__i6id2wp/agent/trajectory.json with judge note in report/llm_judge_scores.md: "Incorrect path formatting / prefix in relative_path column".

## Research Awareness

This benchmark was designed by adapting ideas from recent agent-evaluation work.

- **Harbor / Terminal-Bench style task execution.** Harbor defines tasks as instructions, container environments, and test scripts, and `harbor run` executes agents and produces trajectories. Terminal-Bench emphasizes hard, realistic terminal tasks with human-written solutions and comprehensive tests.
- **MLGym.** MLGym highlights that ML/data agents should be evaluated on processing data, implementing methods, running experiments, analyzing results, and iterating. I used that idea but focused on production DS insights instead of heavy model training.
- **MLE-bench.** MLE-bench grounds evaluation in Kaggle-style ML engineering. This submission borrows the real-data grounding, while avoiding leaderboard-only tasks and avoiding synthetic or derived train/test splits.
- **DSAEval.** DSAEval motivated the multimodal, multi-query, and multi-dimensional evaluation design. This submission mirrors that direction with tabular, image, text+tabular, and multi-query workflows plus deterministic, semantic, and LLM-judge scoring.
- **Harbor dataset/task hub direction.** I used the Harbor task structure and quality principles: oracle solvability, nop failure, reproducible verifier, and trajectory inspection.

## Scope and Non-Scope

In scope:

- real Kaggle datasets,
- operational analytics and data-quality tasks,
- text+tabular analysis,
- image/file-system data auditing,
- multi-query workflows,
- deterministic, semantic, and LLM-as-judge verification.

Out of scope:

- UI/deployment tasks,
- large multi-GB datasets,
- GPU-heavy training,
- synthetic rows or labels,
- derived train/test splits,
- leaderboard-style model fine-tuning.

## Scale Plan: 10 to 1,000 Tasks

To scale this distribution and use Harbor at its true potential, I would build a task-generation and QA pipeline around public data sources, real workflow templates, and Oddish-style trajectory analysis for task synthesis, validation, and failure triage.

1. **Data source expansion.** Use Kaggle, UCI, OpenML, government open-data portals, Hugging Face datasets, and public document/image datasets. Favor datasets with multiple files, metadata, text fields, images, or time columns.
2. **Workflow templates.** Expand templates for cancellation/risk analysis, data-quality contracts, text+tabular contradiction audits, image inventory audits, multi-query KPI workflows, and cross-dataset readiness checks.
3. **No synthetic labels by default.** Expected answers should be recomputed directly from public source files or official labels, with deterministic provenance and hashes.
4. **Verifier generation.** Each task should generate deterministic checks plus component scores for row set, numeric correctness, categorical correctness, artifact presence, and semantic correctness.
5. **Pilot and curate.** Run oracle, nop, and two frontier agents on candidate tasks. Drop tasks that are ambiguous, too easy, impossible, or dominated by superficial formatting.
6. **Failure taxonomy loop.** Use trajectories to tag failures: row-set error, metric-definition error, tool-use error, multimodal perception error, artifact-compliance error, or instruction drift.
7. **Human QA.** Review a stratified sample of tasks and failed trajectories, especially where semantic and deterministic scores disagree.
8. **Training-data conversion.** High-quality failed trajectories can become RL/post-training data by pairing states with verifier feedback and corrected solution traces.

## Reproduction Summary

Core commands used:

```bash
MAX_PARALLEL_TASKS=4 ./run_all_parallel.sh checks
MAX_PARALLEL_TASKS=2 GEMINI_TRIALS=3 ./run_all_parallel.sh gemini
python3 compute_scores.py --trials 3
python3 compute_semantic_scores.py --trials 3
LLM_JUDGE_MODEL="gemini/gemini-3.5-flash" python3 run_llm_judge_offline.py --trials 3 --overwrite
```

The final logs include oracle, nop, and three Gemini trials for each task. The report uses deterministic reward for official pass@k and uses semantic/LLM-judge outputs only for analysis.

## Conclusion

This mini eval isolates a concrete data-science-agent failure mode: **Gemini 3.5 Flash can sometimes compute plausible or even substantively correct answers, but still struggles to reliably complete real-data, multi-artifact DS workflows under production-style verification.** The strict deterministic result leaves headroom (20% pass@3), while the semantic score shows that some failures are partial rather than total. That distinction is important for using the benchmark as training data: models need both better analytical reasoning and better artifact-contract reliability.

## Artifacts

- Trajectories: individual trial traces under `logs/task-*/work/gemini_trial_*/jobs/*/*/agent/trajectory.json`
- Logs: [logs/](logs/)
- Harbor check log addresses (when checks mode is run): logs/task-*/command_logs/check_trial_1.log and logs/task-*/command_logs/check_trial_1.exit
- Metrics: [report/eval_scores.md](report/eval_scores.md), [report/semantic_scores.md](report/semantic_scores.md), [report/llm_judge_scores.md](report/llm_judge_scores.md), [report/hybrid_scores.md](report/hybrid_scores.md)
- Plots: [plots/pass3_comparison.png](report/plots/pass3_comparison.png), [plots/aggregate_rates.png](report/plots/aggregate_rates.png)

## References

1. Harbor documentation, Getting Started. https://www.harborframework.com/docs/getting-started
2. Harbor documentation, Core Concepts. https://www.harborframework.com/docs/core-concepts
3. Merrill et al. *Terminal-Bench: Benchmarking Agents on Hard, Realistic Tasks in Command Line Interfaces*. arXiv:2601.11868. https://arxiv.org/abs/2601.11868
4. Nathani et al. *MLGym: A New Framework and Benchmark for Advancing AI Research Agents*. arXiv:2502.14499. https://arxiv.org/abs/2502.14499
5. OpenAI. *MLE-bench*. https://openai.com/index/mle-bench/
6. Sun et al. *DSAEval: Evaluating Data Science Agents on a Wide Range of Real-World Data Science Problems*. arXiv:2601.13591. https://arxiv.org/abs/2601.13591
7. Kaggle dataset: Hotel Booking Demand. https://www.kaggle.com/datasets/jessemostipak/hotel-booking-demand
8. Kaggle dataset: Women's E-Commerce Clothing Reviews. https://www.kaggle.com/datasets/nicapotato/womens-ecommerce-clothing-reviews
9. Kaggle dataset: Pokemon Images Dataset. https://www.kaggle.com/datasets/kvpratama/pokemon-images-dataset
