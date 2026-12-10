#!/usr/bin/env python3
"""top_link.py — the read-outs of one price expectation (spec: docs/design/review-20261208/TOP-LINK-SPEC.md, v2).

    derive(A, cfg, h, state) -> {score_15, short: {...}, monthly: {...}, mentality: [...], checks: [...]}

One-way: everything here is computed from the published mixture A (a joint distribution over time: each leaf's closes) and the frozen
ruler in `cfg`. No read-out is an input to another, except `mentality`, which describes the two operations. Nothing here reads the
stance, the catalyst ruling, the dislocation gate, or the other card. Pure functions; no I/O.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional, Tuple

import odds_model as om

REQUIRED_SESSIONS = (3, 5)          # besides the short horizon h and the terminal T
H_MIN, H_MAX, H_DEFAULT = 2, 10, 5  # the arbiter's short horizon, frozen at the close of round 1
SHRINK = 0.33                       # share of the slice's mean taken as information when sizing (a stated assumption)
FLOOR = (0.5, 1.0)                  # width of every slice, in the name's own sd at that horizon, is at least the tree's own terminal ratio
                                    # clipped to this range: the leaves' early closes are path centres, not the whole spread (measured
                                    # 2026-12-08: slice sd / own sd = 0.30 at session 3, 0.45 at 5, 0.75 at 15). Mean kept, spread added.
VIEW_BAND = (45.0, 55.0)            # presentation only: inside it the short view reads "range"; it gates nothing
PASS_REASONS = ("no_edge_after_cost", "observe_only", "degenerate_slice", "horizon_close_not_authored")


class TopLinkError(ValueError):
    pass


def leaf_closes(A: dict) -> List[dict]:
    """[{id, p, closes{t: price}}] over expanded leaves, probabilities normalised. Exact closes only — no interpolation, no carry."""
    P0, T = float(A["P0"]), int(A.get("T_days") or 15)
    out = []
    for n in om.expand_leaves(A):
        p = float(n.get("p") or 0.0)
        if p <= 0:
            continue
        cl: Dict[int, float] = {}
        for e in n.get("events") or []:
            if str(e.get("kind") or "close") == "close" and om._is_num(e.get("t")) and om._is_num(e.get("price")):
                t = float(e["t"])
                if abs(t - round(t)) < 1e-9:
                    if int(round(t)) in cl and abs(cl[int(round(t))] - float(e["price"])) > 1e-9:
                        raise TopLinkError(f"leaf {n.get('id')}: two different closes at session {int(round(t))}")
                    cl[int(round(t))] = float(e["price"])
        if om._is_num(n.get("P_T")):
            if T in cl and abs(cl[T] - float(n["P_T"])) > 1e-6 * P0:
                raise TopLinkError(f"leaf {n.get('id')}: the close at session {T} differs from P_T")
            cl[T] = float(n["P_T"])
        out.append({"id": str(n.get("id") or ""), "p": p, "closes": cl})
    tot = sum(l["p"] for l in out)
    if tot <= 0:
        raise TopLinkError("no leaf with positive probability")
    for l in out:
        l["p"] /= tot
    return out


def missing_closes(A: dict, sessions) -> List[str]:
    """Leaves of A lacking an exact positive close at one of `sessions` — the validator's message, one line per gap."""
    gaps = []
    for l in leaf_closes(A):
        for t in sessions:
            if not (l["closes"].get(int(t), 0) > 0):
                gaps.append(f"leaf {l['id']}: no close at session {int(t)}")
    return gaps


def close_at(l: dict, t: int, P0: float, T: int) -> float:
    """The leaf's close at session t: the authored one, else the straight line between its neighbouring authored closes ((0, P0) and the
    terminal close are always there). Interpolated closes are listed by `missing_closes` and reported; they never stop a session — a
    debater who has not yet written the close at the short horizon is told so in the tally, and the read-out says how many it filled."""
    cl = l["closes"]
    if cl.get(int(t), 0) > 0:
        return cl[int(t)]
    if not (cl.get(T, 0) > 0):
        raise TopLinkError(f"leaf {l['id']}: no terminal close (P_T)")
    pts = sorted([(0, P0)] + [(k, v) for k, v in cl.items() if v > 0])
    lo = max((x for x in pts if x[0] < t), key=lambda x: x[0]); hi = min((x for x in pts if x[0] > t), key=lambda x: x[0])
    return lo[1] + (hi[1] - lo[1]) * (t - lo[0]) / (hi[0] - lo[0])


def slice_returns(A: dict, t: int) -> List[Tuple[float, float]]:
    """[(p, return to session t)] with equal returns merged (a close the leaf does not author is interpolated, see close_at)."""
    P0 = float(A["P0"]); T = int(A.get("T_days") or 15); acc: Dict[float, float] = {}
    for l in leaf_closes(A):
        r = round(close_at(l, int(t), P0, T) / P0 - 1.0, 10)
        acc[r] = acc.get(r, 0.0) + l["p"]
    return sorted(((p, r) for r, p in acc.items()), key=lambda x: x[1])


def moments(rows) -> Tuple[float, float]:
    mu = sum(p * r for p, r in rows)
    return mu, math.sqrt(max(0.0, sum(p * (r - mu) ** 2 for p, r in rows)))


def s_ref(rows) -> float:
    """The score formula on a slice, unrounded: 100 G / (G + L); 50 when the slice does not move."""
    G = sum(p * max(r, 0.0) for p, r in rows); L = sum(p * max(-r, 0.0) for p, r in rows)
    return 50.0 if (G + L) <= 0 else 100.0 * G / (G + L)


def quantile(rows, q: float) -> float:
    """Inverse weighted CDF on the merged atoms (equal endpoints are legitimate)."""
    c = 0.0
    for p, r in rows:
        c += p
        if c >= q - 1e-12:
            return r
    return rows[-1][1]


def pad(rows, floor_sd: float) -> Tuple[list, bool]:
    """Mean-preserving widening of a slice narrower than floor_sd: each atom split in two at +-sqrt(floor^2 - sd^2)."""
    mu, sd = moments(rows)
    if sd >= floor_sd or floor_sd <= 0:
        return list(rows), False
    a = math.sqrt(floor_sd ** 2 - sd ** 2)
    return sorted([(p / 2, r - a) for p, r in rows] + [(p / 2, r + a) for p, r in rows], key=lambda x: x[1]), True


def size(rows, s_h: float, cfg: dict, n_tx: int) -> dict:
    """Signed deviation d in [-0.5, 0.5] maximising the certainty equivalent of d x r (mean shrunk to SHRINK x mean, dispersion kept),
    payoffs normalised by cfg["_norm"] / s_h, less n_tx x cost per unit moved. s_h is the name's own sd at the slice's horizon
    (s_s x sqrt(t/15)); the caller sets _norm = sigma_ref (snapshot sub-key top_link.ruler "own_sd": the ruler is that own sd, the same edge
    in own-sd units sizes the same at every horizon) or sigma_ref x sqrt(t/15) (first deployment: the factor cancels and the ruler stays the
    15-session one). Zero is the outside option: no deadband, no tie rule."""
    gamma = float(cfg.get("gamma", 6.25)); c = n_tx * float(cfg.get("cost_bps") or 0.0) / 1e4
    mu, _sd = moments(rows); shr = [(p, r - (1.0 - SHRINK) * mu) for p, r in rows]
    k = float(cfg["_norm"]) / s_h if s_h > 0 else 1.0
    best = (0.0, 0.0)
    for sign in (1, -1):
        def ce(a, sign=sign):
            return om.certainty_equivalent([(p, k * (sign * a * r - a * c)) for p, r in shr], gamma)
        a, v = om._argmax_concave(ce, 0.0, 0.5)
        if v > best[1] + 1e-12 and a > 1e-6:
            best = (sign * a, v)
    return {"d": round(best[0], 6), "x": round(2 * abs(best[0]), 6), "ce": best[1], "mu": mu}


def derive(A: dict, cfg: dict, h: int = H_DEFAULT, state: Optional[dict] = None) -> dict:
    """cfg: the frozen ruler (gamma, sigma_ref, cost_bps, unit_basis.s_s). state: {prior_z5, dated_event (bool), observe_only (bool)}."""
    state = state or {}
    if not (isinstance(h, int) and H_MIN <= h <= H_MAX):
        raise TopLinkError(f"short_horizon must be an integer {H_MIN}..{H_MAX}")
    T = int(A.get("T_days") or 15)
    if h >= T:
        raise TopLinkError(f"short_horizon {h} is not shorter than the valuation horizon {T}")
    gaps = missing_closes(A, [T])
    if gaps:
        raise TopLinkError("; ".join(gaps[:6]))
    filled = missing_closes(A, [h])               # leaves whose close at h is interpolated, reported not refused
    s_s = float((cfg.get("unit_basis") or {}).get("s_s") or cfg.get("sigma_ref", 0.08))
    sigma_ref = float(cfg.get("sigma_ref", 0.08))
    out: dict = {"horizon": {"h": h, "T": T}, "checks": [], "interpolated": filled}
    _muT, sdT = moments(slice_returns(A, T))
    ratio = min(FLOOR[1], max(FLOOR[0], sdT / (0.707 * s_s * math.sqrt(T / 15.0)) if s_s > 0 else FLOOR[0]))
    out["width_ratio"] = round(ratio, 4)
    cards = {}
    for name, t, n_tx in (("monthly", T, 1), ("short", h, 2)):
        rows = slice_returns(A, t); scale = math.sqrt(t / 15.0)
        mu, sd = moments(rows); S = s_ref(rows)
        base = 0.707 * s_s * scale                                  # the name's own sd at this horizon (the scoring baseline's)
        prows, padded = pad(rows, ratio * base)
        # The ruler in the name's own sd AT THIS HORIZON: size() normalises payoffs by _norm / s_h, and s_h already carries sqrt(t/15). Scaling
        # _norm by the same factor (as first deployed, 2026-12-09 07:30 UTC) cancelled it: the ruler stayed the 15-session one, a 5-session
        # return was a third as wide on it, and the same edge in own-sd units sized sqrt(15/h) larger on the short card (1.73x at h 5, 2.24x
        # at h 3) against spec item 5 (found by agy1, q18). Snapshot sub-key top_link.ruler: "own_sd" = the spec; absent = as first deployed,
        # so a session frozen before the fix re-derives to the byte.
        ruler = (cfg.get("top_link") or {}).get("ruler")
        if ruler not in (None, "own_sd"):                           # a mistyped value must not fall back to the first deployment unnoticed
            raise TopLinkError(f"top_link.ruler {ruler!r} is not a known ruler (own_sd)")
        own = ruler == "own_sd"
        g = dict(cfg); g["_norm"] = sigma_ref if own else sigma_ref * scale
        z = size(prows, s_s * scale, g, n_tx)
        card = {"session": t, "S": S, "mu": mu, "sigma": sd, "q20": quantile(rows, 0.20), "q50": quantile(rows, 0.50), "q80": quantile(rows, 0.80),
                "atoms": len(rows), "padded": padded, "d": z["d"], "x": z["x"], "q": round(0.5 + z["d"], 6), "n_tx": n_tx}
        if name == "short":
            card["direction"] = "up" if S >= VIEW_BAND[1] else ("down" if S <= VIEW_BAND[0] else "range")
            if state.get("observe_only"):
                card.update(d=0.0, x=0.0, q=0.5, reason="observe_only")
            elif filled:
                # a leaf without its own close at h has no reading there: a straight line from its other closes inherits the terminal
                # move at a third of the spread and sized 0.3-0.5 of a unit on nothing (sweep/top_link_acceptance_v2.out: 46% of moves
                # taken wrong as published, against 16-20% where every leaf wrote the close). The operation passes; the view is shown.
                card.update(d=0.0, x=0.0, q=0.5, reason="horizon_close_not_authored")
            elif len(prows) < 2:                                   # no spread even after the width floor (the ruler has no scale)
                card.update(d=0.0, x=0.0, q=0.5, reason="degenerate_slice")
            elif z["d"] == 0:
                card["reason"] = "no_edge_after_cost"
            card["contract"] = None if card["d"] == 0 else {"enter": "now", "exit": f"close of session {t}", "stop": None, "take_profit": None, "expiry_sessions": t}
        elif state.get("observe_only"):       # an index lens is read, not traded: no monthly target either
            card.update(d=0.0, x=0.0, q=0.5, reason="observe_only")
        else:
            card["reason"] = None if z["d"] != 0 else "no_edge_after_cost"
        if card["d"] != 0 and (card["d"] > 0) != (mu > 0):
            out["checks"].append(f"{name}: operation against its own slice mean")
        cards[name] = card
    out["monthly"], out["short"] = cards["monthly"], cards["short"]
    out["score_15"] = cards["monthly"]["S"]
    out["mentality"] = mentality(cards["monthly"], cards["short"], A, s_s, state)
    return out


BUDGET = {"monthly": 0.55, "short": 0.30}; FULL_AT = 0.25; CONTEXT_CAP = 0.30; SHOW_MIN = 0.05   # a card at a standard half-unit tilt (d 0.25) spends its whole budget


def mentality(monthly: dict, short: dict, A: dict, s_s: float, state: dict) -> List[dict]:
    """A weighted list (sums to 1) describing the two operations and the state they were taken in. Names from the pre-v3.4 vocabulary,
    plus `keep_exposure` for what is left. Each directional weight records the card and size that produced it."""
    z5 = float(state.get("prior_z5") or 0.0); dip = min(1.0, max(0.0, 0.5 - z5 / 2.0))      # 1 = after a fall of 1 sd or more, 0 = after a rise
    w: Dict[str, float] = {}; src: Dict[str, list] = {}
    def add(name, v, tag=None):
        if v > 0:
            w[name] = w.get(name, 0.0) + v
            if tag: src.setdefault(name, []).append(tag)
    for cname, card in (("monthly", monthly), ("short", short)):
        d = float(card["d"])
        if d == 0: continue
        b = BUDGET[cname] * math.sqrt(min(1.0, abs(d) / FULL_AT)); tag = {"card": cname, "d": d}
        if d > 0: add("buy_the_dip", b * dip, tag); add("average_up", b * (1 - dip), tag)
        else: add("deleveraging", b * dip, tag); add("sell_on_strength", b * (1 - dip), tag)
    rows = slice_returns(A, int(A.get("T_days") or 15)); mu, sd = moments(rows)
    ctx = {}
    if sd > 0:
        # left tail: expected shortfall of the worst 10% in own-sd units against a normal's 1.755
        need, acc = 0.10, 0.0; es = 0.0
        for p, r in rows:
            take = min(p, need - acc)
            if take <= 0: break
            es += take * (r - mu) / sd; acc += take
        es = -es / 0.10
        ctx["hedge_position"] = min(0.20, 0.40 * max(0.0, es / 1.755 - 1.0))
        ctx["avoid_uncertainty"] = 0.20 * min(1.0, max(0.0, (sd / (0.707 * s_s) - 1.15) / 0.85))
    if state.get("dated_event"):
        ctx["wait_for_catalyst"] = 0.20 * (1.0 - min(1.0, (monthly["x"] + short["x"]) / 0.5))
    tot = sum(ctx.values()); room = max(0.0, 1.0 - sum(w.values()))       # the operations are stated first; context takes what is left, capped
    for k, v in ctx.items(): add(k, v * (min(1.0, min(CONTEXT_CAP, room) / tot) if tot > 0 else 0.0))
    over = sum(w.values())
    if over > 1.0:
        for k in w: w[k] /= over
    acting = monthly["d"] != 0 or short["d"] != 0
    if not acting:                                  # neither card changes anything: what is left is keeping the exposure, with its context
        add("keep_exposure", max(0.0, 1.0 - sum(w.values())))
    # when a card acts, HOW MUCH is the card's own number (target exposure); the mentality says WHAT KIND of move it is, so the
    # weights are shared among the postures only and no "keep" remainder is shown beside a stated action
    s = sum(w.values()); items = [{"name": k, "weight": v / s, **({"from": src[k]} if k in src else {})} for k, v in w.items()]
    keep = [i for i in items if i["weight"] >= SHOW_MIN] or items
    s2 = sum(i["weight"] for i in keep)
    for i in keep: i["weight"] = round(i["weight"] / s2, 2)
    keep.sort(key=lambda i: -i["weight"])
    drift = round(1.0 - sum(i["weight"] for i in keep), 2)
    keep[0]["weight"] = round(keep[0]["weight"] + drift, 2)
    return keep
