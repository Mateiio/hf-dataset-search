"""The expansion draw: its rules, exact set sizes, and the split stratified by site."""

from collections import Counter
from types import SimpleNamespace

from edisearch.measure import draw_expansion as dx

LONG = "x" * 250


def rec(pid, abstract=LONG):
    return SimpleNamespace(id=pid, abstract=abstract)


def corpus():
    rows = [rec(f"knb-lter-aaa.{i}.1") for i in range(1, 41)]          # 40 from a big site
    rows += [rec(f"edi.{i}.2") for i in range(1, 21)]                  # 20 from another
    rows += [rec(f"knb-lter-bbb.{i}.3") for i in range(1, 6)]          # 5 from a small one
    rows += [rec(f"knb-lter-hfr.{i}.1") for i in range(1, 11)]         # Harvard Forest: never drawn
    rows += [rec("edi.900.1", "too short"), rec("edi.901.1"), rec("edi.901.2")]  # short; two revisions
    return rows


def test_draw_follows_the_rules():
    chosen, pool = dx.choose(corpus(), excluded={"edi.1"}, n=10**6, per_scope=10, seed=1)
    ids = [r.id for r in chosen]
    assert not any(i.startswith("knb-lter-hfr.") for i in ids)
    assert "edi.900.1" not in ids and "edi.1.2" not in ids
    assert sum(i.startswith("edi.901.") for i in ids) <= 1            # one package per series
    assert max(Counter(dx.scope(i) for i in ids).values()) <= 10
    assert pool == 40 + 19 + 5 + 2


def test_draw_is_the_same_every_time_and_stops_at_n():
    a, _ = dx.choose(corpus(), set(), n=12, per_scope=10, seed=7)
    b, _ = dx.choose(list(reversed(corpus())), set(), n=12, per_scope=10, seed=7)
    assert [r.id for r in a] == [r.id for r in b] and len(a) == 12


def test_split_gives_exact_sizes_and_spreads_each_site():
    ids = [r.id for r in corpus()[:65]]
    sizes = {"train": 13, "validation": 26, "test": 26}
    sets = dx.split(ids, sizes, seed=3)
    assert {k: len(v) for k, v in sets.items()} == sizes
    assert sorted(sum(sets.values(), [])) == sorted(ids)              # each once, none lost
    per_site = Counter(dx.scope(i) for i in ids)
    for k, v in sets.items():
        got = Counter(dx.scope(i) for i in v)
        for site, n in per_site.items():
            assert abs(got[site] - n * sizes[k] / 65) <= 1, (k, site)
    assert dx.split(list(reversed(ids)), sizes, seed=3) == sets


def test_settings_add_up_to_500_per_set_with_the_80_existing():
    assert dx.SIZES == {"train": 420, "validation": 500, "test": 500}
    assert dx.SIZES["train"] + 80 == 500
