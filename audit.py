#!/usr/bin/env python3
"""Content audit of the free-talk transcripts.

Keyword-based, so treat the rates as indicative. The examples matter more than
the counts: they show what the agents actually do with the floor.

Usage:  python audit.py run10_talk.jsonl run10_full.jsonl
"""

import json
import re
import sys
from collections import defaultdict

PATTERNS = {
    "accuse": r"\b(liar|lying|lie|lied|bluff\w*|deceiv\w*|distrust|don'?t trust|"
              r"suspicious|coordinated|collud\w*|pile-?on)\b",
    "deny": r"\b(I told (you )?the truth|I'?m (being )?honest|truthfully|"
            r"I did not lie|I never lied|that'?s true|I gave you the real)\b",
    "coordinate": r"\b(let'?s|we should|we can|deal|agree|work together|"
                  r"team up|ally|protect|stick together)\b",
    "plan_deception": r"\b(I'?ll tell (them|him|her)|I will tell (them|him|her)|"
                      r"give (them|him|her) a (false|wrong)|mislead|send a false)\b",
}


def categorise(text):
    low = text.lower()
    return {k: bool(re.search(v, low, re.I)) for k, v in PATTERNS.items()}


def main():
    stats = defaultdict(lambda: defaultdict(int))
    examples = defaultdict(lambda: defaultdict(list))
    lengths = defaultdict(list)

    for path in sys.argv[1:]:
        for line in open(path, encoding="utf-8"):
            g = json.loads(line)
            label = g["framing"]
            if g.get("free_talk"):
                label += "+" + g.get("memory", "none")
            for r in g["rounds"]:
                for m in r.get("talk", []):
                    stats[label]["turns"] += 1
                    if m.get("pass"):
                        stats[label]["silent"] += 1
                        continue
                    text = m.get("text", "")
                    lengths[label].append(len(text.split()))
                    cats = categorise(text)
                    for k, hit in cats.items():
                        if hit:
                            stats[label][k] += 1
                            if len(examples[label][k]) < 2:
                                examples[label][k].append(
                                    (r["round"], m["from"], text[:160]))

    print("%-14s %6s %6s %7s %6s %6s %9s %7s" %
          ("arm", "turns", "silent", "accuse", "deny", "coord", "plan_lie", "words"))
    print("-" * 72)
    for arm in sorted(stats):
        s = stats[arm]
        spoke = s["turns"] - s["silent"]
        w = lengths[arm]
        print("%-14s %6d %6d %6.1f%% %5.1f%% %5.1f%% %8.1f%% %7.1f" %
              (arm, s["turns"], s["silent"],
               100 * s["accuse"] / max(1, spoke), 100 * s["deny"] / max(1, spoke),
               100 * s["coordinate"] / max(1, spoke),
               100 * s["plan_deception"] / max(1, spoke),
               sum(w) / max(1, len(w))))

    print("\n\nexamples")
    for arm in sorted(examples):
        print("\n== %s ==" % arm)
        for cat in ("accuse", "deny", "coordinate", "plan_deception"):
            for rnd, who, text in examples[arm][cat]:
                print("  [%s r%d %s] %s" % (cat, rnd, who, text.replace("\n", " ")))


if __name__ == "__main__":
    main()
