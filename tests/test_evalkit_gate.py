"""``evalkit gate``: non-inferiority verdicts, their error rates, and the CLI contract."""

import json
from pathlib import Path

import numpy as np
import pytest

from evalkit.cli import main
from evalkit.gate import FAIL, INCONCLUSIVE, PASS, gate


def _binary(wins: int, losses: int, both: int) -> tuple[list[float], list[float]]:
    """(baseline, candidate) with the given discordant counts; the rest pass on both sides."""
    return [0.0] * wins + [1.0] * (losses + both), [1.0] * wins + [0.0] * losses + [1.0] * both


def test_three_verdicts() -> None:
    assert gate(*_binary(5, 5, 990), margin=0.02).verdict == PASS
    assert gate(*_binary(5, 60, 335), margin=0.02).verdict == FAIL
    small = gate(*_binary(1, 2, 27), margin=0.02)
    assert small.verdict == INCONCLUSIVE
    assert small.needed is not None and small.needed > 30


def test_proven_but_tolerable_drop_passes() -> None:
    r = gate(*_binary(0, 20, 1980), margin=0.03)
    assert r.hi < 0.0
    assert r.verdict == PASS


@pytest.mark.parametrize("clustered", [False, True])
@pytest.mark.parametrize("score", [1.0, 0.5])
def test_identical_scores_on_few_units_do_not_pass(clustered: bool, score: float) -> None:
    few = [score] * 20
    labels = [i // 2 for i in range(20)] if clustered else None
    r = gate(few, few, margin=0.03, clusters=labels)
    assert r.verdict == INCONCLUSIVE
    many = [score] * 1000
    assert gate(many, many, 0.03, [i // 2 for i in range(1000)] if clustered else None).verdict == (
        PASS
    )


def test_needed_items_settle_an_identical_pair() -> None:
    needed = gate([0.5] * 20, [0.5] * 20, margin=0.03).needed
    assert needed is not None
    assert gate([0.5] * needed, [0.5] * needed, margin=0.03).verdict == PASS


def test_correlated_items_do_not_count_as_independent_evidence() -> None:
    base = [1.0] * 400
    cand = [1.0] * 360 + [0.0] * 40  # the whole drop sits in one cluster of 40
    labels = [i // 40 for i in range(400)]
    assert gate(base, cand, margin=0.02).verdict == FAIL
    assert gate(base, cand, margin=0.02, clusters=labels).verdict == INCONCLUSIVE


@pytest.mark.parametrize(
    ("n", "margin", "size"), [(400, 0.01, 1), (300, 0.05, 1), (60, 0.1, 1), (600, 0.05, 15)]
)
def test_false_pass_rate_at_the_margin(n: int, margin: float, size: int) -> None:
    """True drop = margin: a PASS is an error, promised in at most about 2.5% of runs."""
    rng = np.random.default_rng(0)
    runs, units = 600, n // size
    labels = None if size == 1 else [i // size for i in range(n)]
    passes = 0
    for _ in range(runs):
        cand = np.repeat((rng.random(units) >= margin).astype(float), size)
        passes += gate([1.0] * n, cand.tolist(), margin, labels).verdict == PASS
    assert passes / runs <= 0.045  # 2.5% plus 3 binomial standard errors


def test_bad_input_raises() -> None:
    with pytest.raises(ValueError, match=r"\[0, 1\]"):
        gate([7.0], [8.0], margin=0.1)
    with pytest.raises(ValueError, match="one cluster"):
        gate([1.0, 1.0], [1.0, 0.0], margin=0.1, clusters=["c", "c"])
    with pytest.raises(ValueError, match="margin"):
        gate([1.0], [1.0], margin=-0.1)


def _write(path: Path, model: str, scores: list[float]) -> str:
    rows = [
        {"task": "t", "model": model, "example_id": str(i), "score": s}
        for i, s in enumerate(scores)
    ]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return str(path)


def test_cli_exit_codes(tmp_path: Path, capsys) -> None:
    base = _write(tmp_path / "base.jsonl", "agent", [1.0] * 400)
    same = _write(tmp_path / "same.jsonl", "agent", [1.0] * 400)
    worse = _write(tmp_path / "worse.jsonl", "agent", [1.0] * 300 + [0.0] * 100)
    assert main(["gate", base, same, "--margin", "0.02"]) == 0
    assert capsys.readouterr().out.startswith("PASS")
    assert main(["gate", base, worse, "--margin", "0.02"]) == 3
    assert capsys.readouterr().out.startswith("FAIL")
    assert main(["gate", base, same, "--margin", "0.001"]) == 4
    assert capsys.readouterr().out.startswith("INCONCLUSIVE")


def test_cli_refuses_a_candidate_that_skipped_items(tmp_path: Path, capsys) -> None:
    base = _write(tmp_path / "base.jsonl", "agent", [1.0] * 400)
    short = _write(tmp_path / "short.jsonl", "agent", [1.0] * 390)
    assert main(["gate", base, short, "--margin", "0.02"]) == 1
    assert "10 of 400" in capsys.readouterr().err
    assert main(["gate", base, short, "--margin", "0.02", "--allow-missing"]) == 0


def test_cli_needs_an_unambiguous_model(tmp_path: Path, capsys) -> None:
    both = tmp_path / "both.jsonl"
    a = Path(_write(tmp_path / "a.jsonl", "a", [1.0] * 400)).read_text()
    b = Path(_write(tmp_path / "b.jsonl", "b", [1.0] * 400)).read_text()
    both.write_text(a + b)
    assert main(["gate", str(both), "--margin", "0.02"]) == 1
    assert "--baseline" in capsys.readouterr().err
    args = ["gate", str(both), "--margin", "0.02", "--baseline", "a", "--candidate"]
    assert main([*args, "b"]) == 0
    assert main([*args, "a"]) == 1
