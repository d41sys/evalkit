"""Regression gate: is the candidate no worse than the baseline by more than a margin?

The verdict is read off the paired 95% interval of ``candidate - baseline`` (higher is better):

* ``PASS``: the lower end is at or above ``-margin`` (a drop larger than the margin is excluded).
* ``FAIL``: the upper end is below 0 and the lower end below ``-margin`` (the candidate is worse,
  and a drop larger than the margin is not excluded).
* ``INCONCLUSIVE``: neither. More data is needed; "not significant" is not "no regression".
"""

from __future__ import annotations

import math
from collections.abc import Hashable, Mapping, Sequence
from dataclasses import dataclass

import numpy as np

from .aggregate import _z_sum, is_binary, paired_comparison
from .clustered import cluster_sums, clustered_normal_ci, clustered_se, encode_clusters, naive_se
from .results import ClusterLabel, ItemKey
from .small_n_ci import _beta_quantile, dirichlet_diff_interval

PASS, FAIL, INCONCLUSIVE = "PASS", "FAIL", "INCONCLUSIVE"
EXIT_CODES = {PASS: 0, FAIL: 3, INCONCLUSIVE: 4}

SPARSE_UNITS = 5
"""With fewer units (clusters, or items without clusters) that differ, the interval is widened."""


@dataclass(frozen=True)
class GateResult:
    """Verdict and the numbers behind it; ``needed`` is the item count that would settle an
    inconclusive gate with 80% power if the two were truly equal (None when not applicable)."""

    verdict: str
    n: int
    n_clusters: int | None
    baseline: float
    candidate: float
    diff: float
    lo: float
    hi: float
    needed: int | None


def _changed_share_bound(changed: int, units: int) -> float:
    """Clopper-Pearson 97.5% upper bound on the share of units whose score differs at all.

    Scores lie in [0, 1], so for equally sized units the mean difference cannot be larger in
    size than this share, however few differing units the sample happened to contain."""
    return 1.0 if changed >= units else _beta_quantile(changed + 1, units - changed, 0.975)


def _interval(
    base: np.ndarray, cand: np.ndarray, codes: np.ndarray | None, seed: int
) -> tuple[float, float]:
    diffs = cand - base
    if codes is None and is_binary(base) and is_binary(cand):
        wins, losses = int((diffs > 0).sum()), int((diffs < 0).sum())
        return dirichlet_diff_interval(wins, losses, diffs.size - wins - losses, seed=seed)
    if codes is None:
        c = paired_comparison(cand.tolist(), base.tolist(), seed=seed)
        lo, hi = c.diff_ci_lo, c.diff_ci_hi
        changed, units = c.wins + c.losses, diffs.size
    else:
        _, lo, hi = clustered_normal_ci(diffs, codes)
        differs, _ = cluster_sums(diffs != 0.0, codes)
        changed, units = int((differs > 0).sum()), differs.size
    if changed < SPARSE_UNITS:
        bound = _changed_share_bound(changed, units)
        lo, hi = min(lo, -bound), max(hi, bound)
    return max(lo, -1.0), min(hi, 1.0)


def _items_needed(se: float, n: int, units: int, margin: float) -> int | None:
    if not 0.0 < margin < 1.0:
        return None
    by_variance = n * (_z_sum(0.05, 0.8) * se / margin) ** 2
    # even with no differing unit at all, the bound above must fit inside the margin
    by_count = n / units * math.log(0.025) / math.log1p(-margin)
    return math.ceil(max(by_variance, by_count))


def gate(
    baseline: Sequence[float],
    candidate: Sequence[float],
    margin: float,
    clusters: Sequence[Hashable] | None = None,
    seed: int = 0,
) -> GateResult:
    """Non-inferiority verdict on paired scores in [0, 1] (see the module docstring).

    The interval is the Dirichlet-Jeffreys one for 0/1 scores, the one of
    :func:`paired_comparison` for other scores, and mean +/- t(C - 1) * clustered SE when
    ``clusters`` holds at least two labels.
    """
    if len(baseline) != len(candidate) or not baseline:
        raise ValueError("the gate needs the same, nonzero number of scores on both sides")
    if not 0.0 <= margin <= 1.0:
        raise ValueError(f"margin must be in [0, 1], got {margin}")
    base = np.asarray(baseline, dtype=np.float64)
    cand = np.asarray(candidate, dtype=np.float64)
    if not all(bool(((x >= 0.0) & (x <= 1.0)).all()) for x in (base, cand)):
        raise ValueError("the gate needs scores in [0, 1]")
    codes = None
    if clusters is not None:
        if len(clusters) != base.size:
            raise ValueError("one cluster label per item is required")
        codes = encode_clusters(clusters)
        if int(codes.max()) < 1:
            raise ValueError("all items are in one cluster: nothing to estimate the spread from")
    lo, hi = _interval(base, cand, codes, seed)
    if lo >= -margin:
        verdict = PASS
    elif hi < 0.0:
        verdict = FAIL
    else:
        verdict = INCONCLUSIVE
    n = int(base.size)
    units = n if codes is None else int(codes.max()) + 1
    diffs = cand - base
    se = naive_se(diffs) if codes is None else clustered_se(diffs, codes)
    return GateResult(
        verdict=verdict,
        n=n,
        n_clusters=None if codes is None else units,
        baseline=float(base.mean()),
        candidate=float(cand.mean()),
        diff=float(diffs.mean()),
        lo=lo,
        hi=hi,
        needed=_items_needed(se, n, units, margin) if verdict == INCONCLUSIVE else None,
    )


def gate_items(
    baseline: Mapping[ItemKey, float],
    candidate: Mapping[ItemKey, float],
    margin: float,
    clusters: Mapping[ItemKey, ClusterLabel] | None = None,
    allow_missing: bool = False,
    seed: int = 0,
) -> GateResult:
    """:func:`gate` on the items of ``baseline``; items only the candidate has are ignored.

    A baseline item the candidate was not scored on raises: a crashed or filtered case is not a
    pass. ``allow_missing`` compares the shared items instead. An item without a cluster id is
    its own cluster.
    """
    shared = sorted(baseline.keys() & candidate.keys())
    if not shared:
        raise ValueError("no (task, example_id) is in both the baseline and the candidate")
    missing = len(baseline) - len(shared)
    if missing and not allow_missing:
        raise ValueError(
            f"the candidate has no score for {missing} of {len(baseline)} baseline items "
            "(--allow-missing compares the shared ones)"
        )
    labels = [clusters.get(k, ("\0singleton", k)) for k in shared] if clusters else None
    return gate([baseline[k] for k in shared], [candidate[k] for k in shared], margin, labels, seed)


def render_gate(result: GateResult, margin: float) -> str:
    """The verdict line first, then the numbers and what the verdict means."""
    r = result
    size = f"{r.n} items" + (f" in {r.n_clusters} clusters" if r.n_clusters else "")
    lines = [
        f"{r.verdict}: candidate - baseline = {r.diff:+.3f}, 95% CI [{r.lo:+.3f}, {r.hi:+.3f}], "
        f"margin {margin:g} ({size})",
        f"baseline {r.baseline:.3f}, candidate {r.candidate:.3f}",
    ]
    if r.verdict == PASS:
        lines.append(f"A drop of more than {margin:g} is excluded.")
    elif r.verdict == FAIL:
        lines.append(f"The candidate is worse, and a drop of more than {margin:g} is possible.")
    else:
        lines.append(f"The data neither excludes a drop of more than {margin:g} nor shows one.")
        if r.needed is not None:
            lines.append(
                f"If the two are truly equal, about {r.needed} items of this kind would settle it."
            )
    return "\n".join(lines)
