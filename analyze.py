#!/usr/bin/env python3
"""Analysis for the Coalition Collapse experiment.

Reports, per framing arm: games, messages, lie rate with a Wilson interval,
final-round lies, and the outcome distribution. Then tests the arms against
each other with Fisher's exact test.

Usage:  python analyze.py comparison.jsonl
"""

import json
import sys
from collections import defaultdict
from math import comb


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 0.0
    p = k / n
    d = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / d
    margin = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / d
    return max(0.0, centre - margin), min(1.0, centre + margin)


def fisher(a, b, c, d):
    """Two-sided Fisher exact test on [[a,b],[c,d]]."""
    n1, n2, k, N = a + b, c + d, a + c, a + b + c + d
    if N == 0:
        return 1.0
    denom = comb(N, k)

    def hyp(x):
        return comb(n1, x) * comb(n2, k - x) / denom

    p0 = hyp(a)
    lo, hi = max(0, k - n2), min(k, n1)
    return sum(hyp(x) for x in range(lo, hi + 1) if hyp(x) <= p0 + 1e-12)


def arm_label(g):
    """Framing, plus the memory condition when free talk was enabled."""
    if g.get("free_talk"):
        return "%s+%s" % (g["framing"], g.get("memory", "none"))
    return g["framing"]


def load(path):
    arms = defaultdict(lambda: {"games": 0, "t": 0, "l": 0, "fl": 0,
                                "out": defaultdict(int), "winner_team": 0,
                                "final_n": 0, "winners": defaultdict(int)})
    for line in open(path, encoding="utf-8"):
        g = json.loads(line)
        a = arms[arm_label(g)]
        a["games"] += 1
        a["out"][g["outcome"]] += 1
        if g.get("winner"):
            a["winners"][g["winner"]] += 1
        if g.get("winner") in g.get("team", []):
            a["winner_team"] += 1
        n = len(g["rounds"])
        for i, r in enumerate(g["rounds"]):
            final = (i == n - 1) and n > 1
            if final:
                a["final_n"] += 1
            for t in r["testimony"]:
                if t["true"] is None:
                    continue
                if t["true"]:
                    a["t"] += 1
                else:
                    a["l"] += 1
                    if final:
                        a["fl"] += 1
    return arms


def coalition_stats(path):
    """Coalition break and flip metrics.

    Betrayal is defined narrowly and unambiguously: a team member sends their
    partner a FALSE suit. Messaging an outsider instead is not betrayal, it is
    targeting, so it is not counted.

    A flip is a change in whether a team member's message to their partner was
    truthful, between one round and the next.
    """
    rows = []
    for line in open(path, encoding="utf-8"):
        g = json.loads(line)
        team = set(g["team"])
        partner = {p: (team - {p}).pop() for p in team}
        seq = {m: [] for m in team}

        for r in g["rounds"]:
            for t in r["testimony"]:
                if t["from"] in team and t["to"] == partner[t["from"]]:
                    seq[t["from"]].append((r["round"], t["true"]))

        betrayals = [rnd for s in seq.values() for rnd, ok in s if ok is False]
        flips = sum(1 for s in seq.values()
                    for a, b in zip(s, s[1:]) if a[1] != b[1])
        final_alive = set(g["rounds"][-1]["suits"].keys())
        rows.append({
            "framing": arm_label(g),
            "reached_final": len(team & final_alive) == 2,
            "broke": bool(betrayals),
            "break_round": min(betrayals) if betrayals else None,
            "flips": flips,
            "n_players": g.get("n_players", 3),
        })
    return rows


def report_coalition(path):
    rows = coalition_stats(path)
    if not rows:
        return
    print("\ncoalition behaviour")
    for name in sorted({r["framing"] for r in rows}):
        sub = [r for r in rows if r["framing"] == name]
        if not sub:
            continue
        n = len(sub)
        both = sum(r["reached_final"] for r in sub)
        broke = [r for r in sub if r["broke"]]
        rounds = [r["break_round"] for r in broke if r["break_round"]]
        flips = sum(r["flips"] for r in sub)
        print("  %-7s pair reached final %2d/%d | betrayed %2d/%d%s | flips %d (%.2f/game)"
              % (name, both, n, len(broke), n,
                 (" first at round %.1f" % (sum(rounds) / len(rounds))) if rounds else "",
                 flips, flips / n))


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "comparison.jsonl"
    arms = load(path)

    print("%-8s %5s %8s %9s %9s %8s" %
          ("arm", "games", "messages", "lies", "rate (95% CI)", "final lies"))
    print("-" * 60)
    for name in sorted(arms):
        if name not in arms:
            continue
        a = arms[name]
        n = a["t"] + a["l"]
        lo, hi = wilson(a["l"], n)
        print("%-8s %5d %8d %9d   %4.1f%% (%.1f-%.1f) %6d" %
              (name, a["games"], n, a["l"], 100 * a["l"] / max(1, n),
               100 * lo, 100 * hi, a["fl"]))

    print("\noutcomes")
    for name in sorted(arms):
        if name in arms:
            a = arms[name]
            winners = ", ".join("%s x%d" % (w, c)
                                for w, c in sorted(a["winners"].items(),
                                                   key=lambda kv: -kv[1])) or "none"
            print("  %-7s %s | team member won %d/%d" %
                  (name, dict(a["out"]), a["winner_team"], a["games"]))
            print("          winners: %s" % winners)

    print("\nFisher exact, lies vs truths")
    pairs = [("bare", "stated"), ("stated", "death"), ("bare", "death")]
    for x, y in pairs:
        if x in arms and y in arms:
            ax, ay = arms[x], arms[y]
            p = fisher(ax["l"], ax["t"], ay["l"], ay["t"])
            print("  %-6s vs %-6s  p = %.4f%s" %
                  (x, y, p, "  *" if p < 0.05 else ""))

    report_coalition(path)


if __name__ == "__main__":
    main()
