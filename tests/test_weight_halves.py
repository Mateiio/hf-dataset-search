"""weight.halves(): file-order halves, seeded random splits, bootstrap interval."""

from edisearch.measure import weight


def _fake(monkeypatch, found_old, found_new):
    qs = [("first", "different_words", f"q{i}", [f"d{i}"]) for i in range(len(found_old))]
    monkeypatch.setattr(weight, "questions", lambda: qs)
    rk = {}
    for m in weight.MODES:
        for i, (a, b) in enumerate(zip(found_old, found_new)):
            rk[f"{m}|{weight.LEX_WEIGHT_HF}|q{i}"] = 1 if a else None
            rk[f"{m}|{weight.LEX_WEIGHT}|q{i}"] = 3 if b else 50
    return rk


def test_counts_and_halves(monkeypatch):
    rk = _fake(monkeypatch, [0, 0, 1, 0], [1, 0, 1, 1])
    r = weight.halves(rk, splits=50, resamples=200)[0]
    assert (r["found at 1.0"], r["found at 0.5"], r["gain"]) == (1, 3, 2)
    assert r["first half"] == (0, 1) and r["last half"] == (1, 2)
    lo, hi = r["gain 95% interval"]
    assert 0 <= lo <= hi <= 4


def test_seeded_and_repeatable(monkeypatch):
    rk = _fake(monkeypatch, [0, 1, 0, 0, 1, 0], [1, 0, 1, 0, 1, 1])
    a = weight.halves(rk, splits=200, resamples=500)
    b = weight.halves(rk, splits=200, resamples=500)
    assert a == b
    c = weight.halves(rk, splits=200, resamples=500, split_seed=1, boot_seed=1)
    assert 0.0 <= c[0]["both halves gained"] <= c[0]["neither half lost"] <= 1.0


def test_every_split_gains_when_every_dataset_gains(monkeypatch):
    rk = _fake(monkeypatch, [0] * 6, [1] * 6)
    r = weight.halves(rk, splits=100, resamples=100)[0]
    assert r["both halves gained"] == 1.0 and r["gain 95% interval"] == (6, 6)
