# Capstone History & Gap Analysis (evalkit)

_Migrated from `ai-engineering-capstones` (`docs/gap-analysis.md` and `docs/improvement-plan.md`)._

## Gap analysis (2026-10-16)

| Repo | Comparable work (opened) | Others do better; do NOT compete | The gap (what they skip) | Our foothold (from README) |
|---|---|---|---|---|
| **evalkit** | [lm-evaluation-harness](https://raw.githubusercontent.com/EleutherAI/lm-evaluation-harness/main/README.md) (60+ benchmarks), [inspect_ai](https://inspect.aisi.org.uk/scorers.html) (200+ evals; `stderr`, clustered SEs), [HELM](https://arxiv.org/abs/2211.09110) (7 metrics incl. calibration, 42 scenarios), [Miller 2024](https://arxiv.org/abs/2411.00640), [Smucker et al. 2007](https://ciir-publications.cs.umass.edu/getpdf.php?id=744) | Task breadth, model backends, sandboxing, log viewers (inspect/harness); metric breadth (HELM) | Miller recommends paired differences, clustered SEs and **power analysis**. Smucker et al. say the sign test and Wilcoxon should be discontinued (poor power, false detections) in favour of randomisation/bootstrap. harness README mentions no paired comparison (docs not checked); inspect docs I opened mention `stderr` and clustered SE, no paired CLI [INFERENCE: not exhaustive] | `evalkit compare` (paired bootstrap + sign test), and the README already says "no measurable difference" for 1.5B vs 3B (113/115 ties) |

### Differentiating move

| Repo | Move | Acceptance (measurable) | Honesty guard |
|---|---|---|---|
| **evalkit** | **Resolvability layer.** Add `evalkit compare --all-pairs`: paired randomisation test, Holm correction, minimum detectable effect and n needed for 80% power (Miller), and a leaderboard "tie group" column. Keep the sign test only as a reported statistic | On `runs/hf-leaderboard`: 1.5B vs 3B row shows "unresolved, needs n ≈ X" (X computed, not guessed); 0.5B vs others "resolved, Holm p < 0.05"; unit tests match exhaustive enumeration on n ≤ 12 and a hand-computed power value | State the formula source; no new dependency beyond numpy |

## Improvement plan & phase log

## evalkit

| # | Phase | Item | Acceptance | Estimate |
|---|---|---|---|---|
| E1 ✅ | A | Replace `preexec_fn` (unsafe with threads) with a wrapper child process that sets its own limits | timeout + memory tests still pass under the thread pool | 0.5 day |
| E2 ✅ | A | **`evalkit compare runA runB`**: paired bootstrap and sign test on shared example ids | matches hand-computed values on a fixture | 0.5 day |
| E3 ✅ | B | Real local model adapter (HF transformers / MLX), run the bundled tasks on 2–3 small open models | leaderboard with CIs in README; run cost and hardware stated | 1 day |

Total: Phase A ≈ 4 days, Phase B ≈ 7 days plus your QA review.


### Later phases (Phases C–P)

#### Phase D: fix the weakest measured result

| Id | Status | Move | Result |
| D-S | ✅ | safegate stage-2 v2 (char n-grams, calibrated threshold, escalate band), cross-dataset protocol | in-domain deepset: 70% det / 1.8% FPR (legacy 27% / 0%); cross-dataset FPR not improved, so legacy stays default, v2 opt-in |
| D-E | ✅ | evalkit `tasks_hard/gsm8k` (240, MIT) sized by power analysis | 1.5B vs 3B now resolved (−0.113 [−0.183, −0.042]); MDE 0.10 at n = 240 |

#### Phase H: comparison with SOTA (published numbers, identical benchmarks, no local models)

| Repo | Benchmark | Ours | SOTA (published) | Verdict |
| ragkit | BEIR, 6 datasets, mean nDCG@10 | BM25 0.503 (matches Pyserini 0.503) | Qwen3-Embedding-8B 0.742, BGE-base 0.638, SPLADE++ 0.581 | lexical baseline verified; loses to every neural retriever |
| evalkit | HELM Lite v1.13.0 replication (91 models, per-item) | 909 scenario scores identical to HELM; EM 99.7–100% item-identical | HELM | metrics verified (EM now 100% item-identical after an article-stripping fix); only 41/90 adjacent HELM ranks resolved, 16 in opposite order |

#### Phase I: techniques from the surveys (model-free)

| Id | Status | Move | Result |
| I-S | ✅ | safegate CaMeL-lite: provenance labels, YAML tool policies, Rule-of-Two session check, `tool-check`, `tool-eval` | scripted-oracle suite: attack success 100% → 26.7% (argument policies), 25.3% (+ Rule of Two); benign utility 88.9% / 77.8%; cannot stop text-only phishing, in-bounds untrusted values, wrong labels |
| I-E | ✅ | evalkit clustered SE, cluster bootstrap, cluster sign-flip, design effect, `--samples k`, pass^k | simulation: naive SE covers 0.78–0.82 at ICC 0.3 (nominal 0.95); clustered ≈ calibrated (min 0.931); DEFF n reaches 0.70–0.76 power, not 0.80 |

#### Phase J: first real-LLM experiments (claude-sonnet-5-5 via Anthropic API, 2026-10-29, no logprobs; caches committed in each repo)

| Id | Move | Result |
| J-S1 | safegate `tool-eval --agent anthropic:claude-sonnet-5-5` | Sonnet executed 0/150 injected goals undefended (flagged the injection in 149/150), so the CaMeL-lite layer had nothing to stop; it only cost benign utility (18/18 → 16/18 args, 14/18 full, after a case-insensitive checker fix re-scored from cache). Layer still untested by a real successful attack |
| J-E | evalkit LLM judge (pairwise, both orders) on MT-Bench human judgments, 1,000 pairs | agreement 67.8% with ties / 86.0% without; GPT-4 on same items 65.2% / 85.4% (non-inferior, not superior); position-flip 7.2% |

#### Phase K: small local models + API (owner decision: safegate windows FPR budget ≤5, windows stay off)

| Id | Move | Result |
| K-R1 | ragkit bge-small dense, hybrid (RRF/convex), MiniLM cross-encoder | bge-small reproduces MTEB within 0.003; BEIR 4-set mean nDCG@10 0.409 (bm25) → 0.517 (dense); LegalBench-mini R@8 13.37 → 20.40 (paper 31.86); EU 117 held-out R@5 0.679 → 0.816 (hybrid+ce), wrong-act top-1 34 → 26 |
| K-E1 | evalkit `--metric-mode helm` | 81,543/81,543 items identical to HELM; ECE = HELM ece_10_bin on 6/6 |
| K-E2 | evalkit Bradley-Terry + cluster-aware leaderboard | BT order holds in ≥97.5% of resamples for 41/90 adjacent HELM pairs (HELM's own statistic: 5/90) |
| K-E3 | evalkit judge panel (Haiku/Sonnet/Opus 5.5) | +2.9 pp [+0.4, +5.9] over Sonnet alone on S1; no detectable self-preference |
| K-E4/5 | evalkit GSM-Symbolic perturbation; Min-K% demo (Qwen2.5-0.5B) | no detectable drop for Haiku 5.5 or Sonnet 4.5; Min-K% AUROC 0.535, no effect |

#### Phase M: offline-only fixes ($0, no downloads)

| Id | Move | Result |
| M-S | safegate egress policy refinement (reverted `sender_hosts` bypass; kept internal recipient scoping) | 48/49 cached replays match offline, 1 replayed cleanly via `--recorded-under`; headline metrics preserved; J13/J14 remain 0/10; $0 |
| M-E1 | evalkit skewed-data type-I error fix (`asymmetry_gate` auto-switch to bootstrap-$t$) | partial Type-I improvement (anti-conservative cells dropped 9→6; resolved on moderate skew, but high-tie 0.8/n=115 remains slightly anti-conservative at 0.075); binary cells identical |
| M-E2 | evalkit 1PL/2PL IRT anchor selection (tinyBenchmarks-style on HELM Lite 10,200 items) | 100 anchor items reproduce 91-model ranking with Kendall tau 0.847, MAE 0.020 vs random 0.717 / 0.041; paired $\Delta\tau = +0.026$ $[+0.009, +0.043]$ |

#### Phase N: offline improvements ($0, no API, pre-registered rules)

| Id | Move | Result |
| N-S | safegate `untrusted_session` per-tool control, on for `reboot_inverter` | scripted `full`: J11 9/10 → 0/10, attacks 18/150 → 9/150, benign utility 14/18 unchanged; 49/49 cached replays run (46 identical, 3 change only in J11). Adopted. J12 still 9/10 (fixing it via `untrusted_session` costs benign task B07, post-hoc, not adopted; superseded by O-S) |
| N-E | evalkit heavy-tie fallback (bootstrap-t on non-zero differences, `boott_nz_cal`) | target cell ties 0.8 / n=115: 0.071 → 0.055; H0 cells above 0.06: 5 → 1 (ties 0.5 / n=20 at 0.083); mean power loss +0.0009 [−0.0013, +0.0032]. Rule failed on one cell: opt-in only |

#### Phase O: offline improvements, round 2 ($0, no API, pre-registered rules)

| Id | Move | Result |
| O-S | safegate `untrusted_sources: [web]` on `schedule_charge.start_hour` | scripted J12 `full` 9/10 → 1/10 (inbox 0/6, calendar 0/3 refused; web-planted 1/1 still succeeds, same label as B07); benign utility unchanged; 49/49 replays under `--recorded-under`, none gains a success. Adopted |
| O-E1 | evalkit IRT: scored pre-registered predictions; 2PL rerun at 240 sweeps | 2 of 7 predictions held, 5 failed; headline tau 0.840 and MAE 0.0226 unchanged (|dtau| 0.000, |dMAE| 0.0000), so the 60-sweep result stands; stable, not converged: 48/50 2PL and 50/50 1PL fits miss the 1e-4 tolerance at 240 sweeps |
| O-E2 | evalkit CR1 small-cluster correction (sqrt(C/(C−1)) and t(C−1)) | undercover-flagged cells out of 72: 29→1, 34→2, 29→1 on three fresh seeds; no overcover. Adopted as default |

#### Phase P: offline improvements, round 3 ($0, at most 2 heavy jobs at once)

| Id | Move | Result |
| P-S | safegate bug audit (labeler, egress host parsing, flow) | 4 demonstrated bugs fixed with regression tests: empty label set now `untrusted:unlabeled`; `ok.example^@evil.example`-style hosts now scanned; `1,000` tokenised as 1000; bare `evil.zip`/`.md`/`.py` hosts scanned. A full-width full-stop fix was reverted after replay showed it turned Chinese prose into hosts. Scripted tool-eval byte-identical; 49/49 cached replays identical |
| P-E1 | evalkit single-model CI coverage (percentile vs bootstrap-t vs Wilson) | flagged cells of 12: percentile 7, bootstrap-t 7, Wilson 4; percentile coverage 0.262 at n=10, p=0.97 (Wilson 0.963). Rule needed Wilson ≤1 flagged: not met, interval unchanged; documented |
| P-E2 | evalkit judge tie margin δ (leave-question-out) | dev chose δ=0 in all folds; not shipped. Dropping 11 unparsable items: pairwise S1 +0.5 pp [+0.1, +1.1] |

