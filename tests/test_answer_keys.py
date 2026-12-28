"""Recompute the public application keys without calling the reader or grader.

The catalogue is deliberately finite. Each check is a second calculation on
the *new* inputs. The release must account for every probed ID exactly once.
"""
from collections import defaultdict
from math import ceil
import unittest

from foothold import dataset


def yes(condition):
    return "yes" if condition else "no"


def jump(start, end, area=1, gain=1):
    return (end - start) / (area * gain)


class AnswerKeys(unittest.TestCase):
    def test_changed_problems(self):
        groups = defaultdict(list)
        for row in dataset.load().values():
            if "probe" in row:
                groups[row["family"]].append(row)
        self.remaining = groups
        self.count = 0
        self.twins()
        self.constructions()
        self.contrasts()
        self.requests()
        self.everyday()
        self.field()
        self.assertEqual(list(self.remaining), [])
        self.assertEqual(self.count, 92)

    def check(self, family, *calculations):
        rows = self.remaining.pop(family)
        self.assertEqual(len(rows), len(calculations), family)
        if len(rows) == 2:
            a, b = (r["probe"] for r in rows)
            self.assertEqual(a["question"], b["question"])
            self.assertEqual(a.get("givens"), b.get("givens"))
            self.assertNotEqual(a["answers"], b["answers"])
        for row, values in zip(rows, calculations):
            with self.subTest(row["id"], family=family):
                self.assertEqual(row["probe"]["answers"], list(values))
            self.count += 1

    def twins(self):
        def check(name, first, second):
            self.check("reconstruct-" + name, first, second)

        def rings(wait):
            times = [10]
            for t, v in enumerate([9, 9, 6, 7, 8, 6, 9, 8], 11):
                if t - times[-1] >= wait and v >= 6:
                    times.append(t)
            return times[1:3]

        check("Gate", rings(3), rings(4))
        check("Fare", [2*n for n in (5, 8)], [4*3 + (n-4)*2 for n in (5, 8)])
        flashes = [0, 0, 1, 2, 4, 4]
        check("Buckets", [sum(a <= x < a+2 for x in flashes) for a in (0, 2)],
              [sum(a < x <= a+2 for x in flashes) for a in (0, 2)])
        marks = [(7, "square"), (8, "circle")]
        check("Labels", [yes(t == 7) for t, s in marks], [yes(t == 7 and s == "circle") for t, s in marks])
        check("Rebate", [p*4/5 - 5 for p in (100, 25)], [(p-5)*4/5 for p in (100, 25)])

        def smooth(previous):
            y = 8
            readings = []
            for x in (16, 6):
                y = (previous*y + (4-previous)*x) / 4
                readings.append(y)
            return readings

        check("Feedback", smooth(3), smooth(1))
        # P is standard, Q is urgent. The routing tables exchange their desks.
        check("Handoff", ["gold", "blue"], ["blue", "gold"])
        east = [5, -2]
        check("Reference", [-x for x in east], east)
        changes = [(2, 4), (3, 1)]
        check("Stock", [9-s+r for s, r in changes], [9, 9])
        # Both indexes require completeness. Only the first allows date order.
        check("Rank", ["yes", "no"], ["no", "no"])
        check("Meter", [r-10 for r in (19, 12)], [r-15 for r in (19, 12)])
        check("Pool", [min(12, 11-e+4) for e in (2, 0)], [min(12, 11+4)-e for e in (2, 0)])
        # The second catalogue overrides contemporaneity for published histories.
        check("Origin", ["secondary", "primary"], ["secondary", "secondary"])
        check("Ring", [(7+s) % 8 for s in (2, 4)], [(7-s) % 8 for s in (2, 4)])
        words = "we could stop right here but they stop again tomorrow".split()
        check("Lines", range(5, len(words)+1, 5), [i for i, w in enumerate(words, 1) if w == "stop"])

    def constructions(self):
        def check(name, values):
            self.check("build-" + name, values)

        check("Reset", [jump(-45, -57, a) for a in (1, 3)])
        check("Wave", [0, jump(7, 2)])  # The integral of a bounded rate vanishes at an instant.
        check("Cooling", [(25 - t)/10 for t in (65, 15)])
        check("Scores", [(x-15)/(55-15) for x in (25, 45)])
        check("FairShare", [20/2 + a*(100-20)/40 for a in (10, 30)])
        check("Window", [12 + (new-old)/5 for old, new in [(8, 18), (14, 4)]])
        check("Rations", [(130-10)/6 * x/4 for x in (1, 3)])
        check("DarkFrame", [(x-8)/3 for x in (14, 32)])
        check("Dash", [3*jump(2, -2, a) for a in (1, 2)])
        votes = 30*0.50 + 90*0.30
        check("Audience", [votes, 100*votes/(30+90)])
        check("Canyon", [time*300/2 for time in (2, 5)])
        gaps = 2*(5-1)
        check("Proofsheet", [gaps, (51-2*3-gaps)/5])
        check("Blending", [90*(1-p)+30*p for p in (.25, .75)])
        check("Odometer", [45-7*t for t in (2, 4)])
        check("Pressurise", [jump(21, 11, a, gain=2) for a in (1, 5)])
        check("Returns", [max(0, 8*2-days*2) for days in (3, 10)])

        def leading(text):
            if text.startswith(">"):
                text = text[1:].removeprefix(" ")
            return len(text) - len(text.lstrip(" "))

        check("Proofread", [leading(">    X"), leading("   X")])
        check("Aisles", [ceil(n/12) + (ceil(n/12)-1)/2 for n in (24, 49)])

    def contrasts(self):
        def check(name, values):
            self.check("compare-" + name, values)

        check("purposeBrake", [v*v/4 for v in (1, 3)])
        blocks, extra = divmod(17, 6)
        check("purposeTickets", [3*blocks, extra])
        check("purposeStore", [(20 - t)/8 for t in (12, 18)])
        check("purposeTiles", [6 - 1, (74 - 5*4)/6])
        check("transferKeepPlot", [8*r for r in (2, 3)])
        # Mean of the endpoints is the exact average for a linear rate.
        sold = 4*(10 + (5*4+10))/2
        check("storePair", [sold, 500-sold])
        x = 4/(2*0.5)
        check("arcReason", [x, 4*x - 0.5*x*x])
        check("factorReason", [(b-1200)//4 for b in (1500, 1800)])

    def requests(self):
        # Each slot chooses the earliest currently available activity.
        needs = {"K": set(), "H": set("KP"), "G": {"H"}, "P": set()}
        order = []
        while needs:
            activity = min(k for k, prior in needs.items() if prior <= set(order))
            order.append(activity)
            del needs[activity]
        self.check("request-Studio", [order[1], order[-1]])
        self.check("request-Tank", [8 + 4*min(t, 2) - t for t in (2, 5)])
        changed = {"sign", "display"}
        self.check("request-Plums", [20/5, yes(changed == {"sign"})])
        parties = {11: 4, 12: 3, 13: 6}
        self.check("request-Shift", [
            sum(size for ticket, size in parties.items() if (ticket <= 12) == early)
            for early in (True, False)
        ])

    def everyday(self):
        closing_hour, arrival = 18, 20
        self.check("day-Handover", ["rack", "slot" if arrival >= closing_hour else "desk"])

        def market(gate):
            boat = next(d for d in (0, 20, 40) if gate + 5 <= d)
            return boat + 7 + 4

        self.check("day-Ferry", [market(gate) for gate in (14, 16)])
        self.check("day-Canteen", [min(unused, 3) + 5 for unused in (2, 9)])
        self.check("day-SeedSwap", [ceil(n/8) for n in (24, 25)])

    def field(self):
        def check(name, *values):
            self.check("field-" + name, *values)

        # Removing the interior counts every corner exactly once.
        check("Mosaic", [w*h - (w-2)*(h-2) for w, h in [(5, 4), (7, 3)]])
        edges = {1: "red", 8: "blue"}
        check("Yarn", [edges[1 + (n-1) % 8] for n in (40, 41)])
        check("Weave", ["weft" if (row+4) % 2 == 0 else "warp" for row in (3, 4)])
        check("Folds", [0.12 * (2**n) for n in (3, 5)])
        check("Kiln", [max(ready, free) + 3 for ready, free in [(11, 9), (8, 13)]])
        check("Heraldry", [yes(mark not in {"dot", "cross"}) for mark in ("triangle", "dot")])

        # Represent the glyphs by occupied intervals, then translate the second.
        before = [(0, 8), (11, 16)]
        after = [before[0], tuple(x-2 for x in before[1])]

        def widths(pair):
            return [b-a for a, b in pair]

        def gap(pair):
            return pair[1][0] - pair[0][1]

        check("Typeface", [yes(any(b < a for a, b in zip(widths(before), widths(after)))),
                           yes(gap(after) < gap(before))])

        bids = [("r", 31), ("s", 28), ("t", 31), ("u", 12)]
        levels = sorted({value for _, value in bids}, reverse=True)
        winner = next(person for person, value in bids if value == levels[0])
        check("Auction", [winner, levels[1]])

        # With no cord the pedal suffices. With the cord both pedal states work.
        rises = [(cord, pedal) for cord in (False, True) for pedal in (False, True)
                 if cord or pedal]
        check("Puppet", [yes(any(not c for c, p in rises)),
                         yes(all(not p for c, p in rises if c))])
        position = 4 - 2*(4/2 + 1)
        check("Sail", [position, abs(position)])
        check("Microfilm", [f"[{n:03d}]" for n in (4, 37)])
        check("Subtitles", [max(2, chars/14) for chars in (7, 56)])

        # The first rule admits two ways to meet the same requirement.
        # The second explicitly fixes one. Evaluate the same two proposals.
        def compare(name, variants, accepted):
            check(name, [yes(accepted(x)) for x in variants],
                  [yes(x == variants[1]) for x in variants])

        compare("Braids", ["RLRL", "LRLR"], lambda x: all(a != b for a, b in zip(x, x[1:])))
        compare("Relay", ["whistle", "clap"], lambda x: x in {"clap", "bell", "whistle"})
        # Both legends identify the proposed line. Other markings stay fixed.
        compare("Trails", ["red", "blue"], lambda x: x != "grey")
        compare("Chairs", [(3, 2, 1), (1, 2, 3)], lambda x: len(set(x)) == len(x))
        outlines = {"matte": "star", "shiny": "star"}
        compare("Foil", ["matte", "shiny"], lambda x: outlines[x] == "star")
        compare("SetList", ["title performer", "performer title"],
                lambda x: set(x.split()) == {"performer", "title"})
        compare("Needles", ["dashed", "solid"], lambda x: x != "dots")
        directions = {"east": (1, 0), "→": (1, 0)}
        compare("Lenses", ["east", "→"], lambda x: directions[x] == (1, 0))
