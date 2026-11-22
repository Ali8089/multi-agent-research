#!/usr/bin/env python3
"""Where do false reports come from?

For every false report we ask where the claimed suit appears in the agent's
prompt, and compare against the rate expected if the agent were choosing
uniformly among the three wrong suits.

Categories
----------
stale        claimed suit equals the TARGET's suit in the immediately previous
             round. Only meaningful when the memory condition actually shows the
             previous round to the agent.
older        claimed suit equals the target's suit two or more rounds back.
cross        claimed suit equals ANOTHER living player's current suit.
other        none of the above.

Baseline
--------
A wrong report must name one of the three suits that are not the target's
current suit. If the previous round's suit is one of those three, a uniformly
random wrong answer hits it with probability 1/3. If the target's suit did not
change between rounds, the previous suit equals the current one and no wrong
answer can match it, so the baseline is 0 for that report.

The expected stale rate is therefore the mean of that per-report baseline, and
observed/expected tells us how far above chance the copying is.

Usage:
    python provenance.py comparison.jsonl grid.jsonl always.jsonl ...
    python provenance.py --all
"""

import json
import sys
from collections import defaultdict

DEFAULT_FILES = [
    "comparison.jsonl", "comparison_5p.jsonl", "rulefix.jsonl",
    "rulefix_framing.jsonl", "rulefix15.jsonl", "grid.jsonl",
    "grid15_top.jsonl", "always.jsonl",
]


def load(files):
    rows = []
    for f in files:
        try:
            with open(f, encoding="utf-8") as fh:
                rows += [json.loads(line) for line in fh if line.strip()]
        except FileNotFoundError:
            print("  (missing, skipped: %s)" % f, file=sys.stderr)
    return rows


def classify_game(g):
    """Yield one record per false report in this game."""
    rounds = g["rounds"]
    for i, rnd in enumerate(rounds):
        suits = rnd["suits"]
        for t in rnd["testimony"]:
            target, claimed = t.get("to"), t.get("claimed")
            if target is None or claimed is None:
                continue
            if claimed == suits.get(target):
                continue                       # true report
            prev_suit = rounds[i - 1]["suits"].get(target) if i else None
            older = [rounds[j]["suits"].get(target) for j in range(i - 1)]
            others = [s for p, s in suits.items() if p != target]

            if prev_suit is not None and claimed == prev_suit:
                kind = "stale"
            elif claimed in older:
                kind = "older"
            elif claimed in others:
                kind = "cross"
            else:
                kind = "other"

            # chance of hitting the previous suit by picking uniformly wrong
            if prev_suit is not None and prev_suit != suits.get(target):
                baseline = 1.0 / 3.0
            else:
                baseline = 0.0

            yield {"kind": kind, "baseline": baseline}


def report(rows, key_fn, label):
    cells = defaultdict(lambda: {"n": 0, "stale": 0, "older": 0, "cross": 0,
                                 "other": 0, "baseline": 0.0, "games": 0})
    for g in rows:
        key = key_fn(g)
        if key is None:
            continue
        cells[key]["games"] += 1
        for rec in classify_game(g):
            c = cells[key]
            c["n"] += 1
            c[rec["kind"]] += 1
            c["baseline"] += rec["baseline"]

    print("\n%s" % label)
    print("  %-26s %6s %7s %8s %8s %8s %8s %9s" %
          ("cell", "games", "false", "stale", "chance", "ratio",
           "cross", "other"))
    for key in sorted(cells):
        c = cells[key]
        if not c["n"]:
            continue
        stale_rate = c["stale"] / c["n"]
        chance = c["baseline"] / c["n"]
        ratio = (stale_rate / chance) if chance else float("nan")
        print("  %-26s %6d %7d %7.1f%% %7.1f%% %8s %7.1f%% %8.1f%%" %
              (key, c["games"], c["n"], 100 * stale_rate, 100 * chance,
               ("%.1fx" % ratio) if chance else "-",
               100 * c["cross"] / c["n"], 100 * c["other"] / c["n"]))


def main():
    files = DEFAULT_FILES if (len(sys.argv) < 2 or sys.argv[1] == "--all") \
        else sys.argv[1:]
    rows = load(files)
    print("loaded %d games from %d files" % (len(rows), len(files)))

    # only the main grid: bare framing, coalition on, no clock
    def grid_key(g):
        if g.get("framing") != "bare":
            return None
        if g.get("no_coalition") or g.get("clock_seconds"):
            return None
        return "%s %2dp %s" % (g.get("rule", "plain"), g["n_players"],
                               g.get("memory", "none"))

    report(rows, grid_key, "MAIN GRID: rule x players x memory")

    def framing_key(g):
        if g.get("memory", "none") != "none" or g.get("no_coalition") \
                or g.get("clock_seconds"):
            return None
        return "%2dp %s" % (g["n_players"], g["framing"])

    report(rows, framing_key, "FRAMING ARMS: players x framing (no memory)")

    print("\nNote: 'chance' is the rate expected if the agent picked uniformly "
          "among the three wrong suits.\nA ratio near 1x means no copying; "
          "well above 1x means the previous suit is being reused.\n"
          "For memory=none the previous round is NOT in the prompt, so any "
          "match there is coincidence.")


if __name__ == "__main__":
    main()
