"""top_link.ruler = "own_sd": the same edge in the name's own sd gives the same size at every horizon (TOP-LINK-SPEC v2 item 5)."""
import math
import pytest
import top_link as tl

CFG = {"gamma": 6.25, "sigma_ref": 0.08, "cost_bps": 0.0, "unit_basis": {"s_s": 0.12}}
ROWS15 = [(0.25, -0.05), (0.5, 0.01), (0.25, 0.07)]           # returns to session 15


def _tree(h):
    """Leaves whose return at session h is the session-15 return scaled by sqrt(h/15): the same distribution in own-sd units at both slices."""
    sc = math.sqrt(h / 15.0)
    return {"P0": 100.0, "T_days": 15, "nodes": [
        {"id": f"N{i}", "p": p, "P_T": 100 * (1 + r), "events": [{"kind": "close", "t": t, "price": 100 * (1 + r * math.sqrt(t / 15.0))} for t in sorted({3, 5, h, 15})]}
        for i, (p, r) in enumerate(ROWS15)]}


@pytest.mark.parametrize("h", [2, 3, 5, 7, 10])
def test_same_edge_in_own_sd_gives_the_same_size_at_every_horizon(h):
    cfg = dict(CFG, top_link={"h_default": 5, "ruler": "own_sd"})
    r = tl.derive(_tree(h), cfg, h, {})
    assert r["monthly"]["d"] > 0.05
    assert r["short"]["d"] == pytest.approx(r["monthly"]["d"], abs=2e-4)


def test_without_the_sub_key_the_first_deployment_is_reproduced():
    r = tl.derive(_tree(5), dict(CFG, top_link={"h_default": 5}), 5, {})
    assert r["short"]["d"] == pytest.approx(min(0.5, r["monthly"]["d"] * math.sqrt(3.0)), rel=0.02)             # the sqrt(15/5) inflation a pre-fix session keeps on re-derivation


def test_two_cost_legs_still_bite_harder_on_the_short_card():
    cfg = dict(CFG, cost_bps=10.0, top_link={"h_default": 5, "ruler": "own_sd"})
    r = tl.derive(_tree(5), cfg, 5, {})
    assert 0 <= r["short"]["d"] < r["monthly"]["d"]


def test_an_unknown_ruler_is_refused():
    with pytest.raises(tl.TopLinkError):
        tl.derive(_tree(5), dict(CFG, top_link={"h_default": 5, "ruler": "own-sd"}), 5, {})
