# SOTA ceiling audit (read-only, web only, read 2026-10-30)

Budget: zero API calls, zero model downloads. No repo was edited.
Legend: † = MTEB `trainedOn=True` flag (leaderboard-declared overlap). "open" = weights on HF. "≤1 GB" = MTEB `memoryUsageMb` ≤ 1024.
Every link below was opened by me on 2026-10-30.

Our own numbers use our protocol (ragkit, safegate, evalkit READMEs and `docs/*`). The "called SOTA" column is what those docs label as best published.

---

## 4. LLM-as-judge agreement on MT-Bench human judgments

| benchmark | our number | number we called SOTA | actual best found | verdict |
|---|---|---|---|---|
| MT-Bench human agreement, S1 (ties + inconsistent counted as tie) / S2 (non-tie only) | 67.8% / 86.0% (1,000 test items; GPT-4 verdicts on the same items 65.2% / 85.4%; human-human 66.8% / 84.2%) | GPT-4 pairwise vs human 66% / 85% (Zheng et al. 2023 Table 5, turn 1 and 2; human-human 63% / 81% and 67% / 82%) | Zheng et al. Table 5 verified: https://arxiv.org/html/2306.05685v4. No judge in anything I opened beats GPT-4 under the same S1/S2 definition with published numbers. **Prometheus 2** Table 4 (https://arxiv.org/html/2405.01535, MT Bench Human Judg., w/ tie / w/o tie): Prometheus-2-8x7B 55.07 / 71.96, GPT-4-1106 60.38 / 79.90, Claude-3-Opus 55.35 / 77.65. Prometheus 2 is below GPT-4 and uses its own tie handling. **Self-Taught Evaluator** (arXiv 2408.02666, https://arxiv.org/html/2408.02666): 78.9 / majority vote 79.5 vs GPT4-0125 79.1 on non-tie examples averaged over both orders, so it is not S2. **D3** (arXiv 2410.04663, https://arxiv.org/html/2410.04663v4): "accuracy" 86.3% (SAMRE), 85.1% (MORE) on MT-Bench, but single-judge baseline there is 72.5% on a 120-question set, so the protocol is not S1/S2. **PoLL** (arXiv 2404.18796): no MT-Bench human-judgment evaluation (KILT/multi-hop QA/Chatbot Arena Hard). **JudgeLM / Auto-J**: not checked on this metric | **our reference was the best** (Zheng GPT-4 66/85). Numbers ≥ 86% exist (D3) but are not comparable. Note our judge's 67.8 / 86.0 is within noise of 65.2 / 85.4 GPT-4 on the same items, so we cannot claim "above GPT-4" |
| Chatbot Arena (for completeness) | n/a | GPT-4 vs human 66% / 87% (Zheng Table 6) | same table | not our benchmark |

---

## 5. HELM Lite

| benchmark | our number | number we called SOTA | actual best found | verdict |
|---|---|---|---|---|
| HELM Lite mean win rate, v1.13.0 | compared against 91 models, 10 scenarios | v1.13.0, summary.json dated 2025-01-10; top GPT-4o (2024-05-13) 0.938, GPT-4o (2024-08-06) 0.928, DeepSeek v3 0.908 | Bucket listing https://storage.googleapis.com/storage/v1/b/crfm-helm-public/o?prefix=lite/benchmark_output/releases/&delimiter=/ shows 14 releases, v1.0.0 to **v1.13.0 (latest)**. `releases/v1.13.0/summary.json` = release v1.13.0, 2025-01-10. Re-reading `groups/core_scenarios.json`: GPT-4o (2024-05-13) 0.938, GPT-4o (2024-08-06) 0.928, DeepSeek v3 0.908, Claude 3.5 Sonnet 20240620 0.885, Amazon Nova Pro 0.885, GPT-4 (0613) 0.867, GPT-4 Turbo 0.864, Llama 3.1 405B 0.854 (91 rows). The v1.13.0 objects were re-uploaded 2026-06-10, content unchanged. HELM README (https://raw.githubusercontent.com/stanford-crfm/helm/main/README.md): "HELM entered maintenance mode on June 1, 2026". crfm-helm releases: v0.5.16 on 2026-04-30 (GitHub API) | **our reference was the best**: v1.13.0 is the latest Lite release, so ranks are unchanged. Caveat: Lite stopped at Jan 2025 models. HELM Capabilities has newer releases (v1.15.0 listed), a different benchmark, so it is not a Lite replacement |

---

## Doc lines that must be corrected

evalkit
9. `README.md` ~L706 and `docs/sota-review.md`: keep GPT-4 66% / 85% as the reference, but add that D3 reports 86.3% on a different protocol, and that Prometheus 2 (71.96 w/o tie) and Self-Taught Evaluator (78.9 non-tie, order-averaged) are not on S1/S2. Do not claim "above GPT-4": 67.8 / 86.0 vs GPT-4 65.2 / 85.4 on the same items is within noise.
10. `README.md` ~L800 and `docs/sota-review.md` HELM: add "v1.13.0 is the latest Lite release (14 releases, last dated 2025-01-10); no newer Lite release exists, ranks unchanged". Keep the "HELM entered maintenance mode on June 1, 2026" line (verified in the HELM README).
