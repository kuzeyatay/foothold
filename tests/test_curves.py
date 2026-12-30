"""Independent arithmetic, scope, continuity and binding checks for graph audits."""
import copy
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

from foothold import curves, dataset, library, report, review, suite


def independent(name, x):
    # Rebuild the quantities from the problem, without reading its fitted rules.
    return {
        "ink-feed": lambda: [12 + 6 * min(3, x) - 2 * x],
        "repair-quotes": lambda: [12 * (4 + x), 12 + 18*x],
        "brochure-folds": lambda: [0.15 * 2**x],
        "courtyard": lambda: [x * (20 - 2*x)],
        "studio-tail": lambda: [100 / (2**(x / 2))],
        "elevator": lambda: [-2 + 3 * min(x, 2) - 2 * max(x-6, 0)],
        "ticket-lines": lambda: [30 + 4*x, 9*x],
        "paint-mix": lambda: [100 * (0.4 * 2) / (2 + x)],
        "shutter": lambda: [4 + x * (8 + (8 - 4*x)) / 2],
        "screen-glow": lambda: [10 + 80 / 2**(x / 3)],
        "crate-space": lambda: [x*x*x],
        "station-distance": lambda: [abs(x - 1)],
        "library-rewards": lambda: [2 * (x // 3)],
        "print-batches": lambda: [4*min(4, x), 2*x],
        "engraving-speed": lambda: [48/x],
    }[name]()


def record(case, answer, rep=1):
    obs = {"id": case["id"], "repeat": rep, "answer_digest": curves.answer_digest(answer),
           "unreadable": 0, "series": []}
    if case["skill"] == "plot":
        chart = case["chart"]
        table = [[x, *independent(case["family"], x)] for x in curves.grid(chart)]
        for col in range(1, len(table[0])):
            item = {k: copy.deepcopy(chart[k]) for k in ["x_unit", "y_unit", "kind", "domain"]}
            item["points"] = [[r[0], r[col]] for r in table]
            obs["series"].append(item)
    return obs


class CurveTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = curves.load()
        cls.groups = {(c["family"], c["skill"]): c for c in cls.items.values()}
        cls.sample = {"text": "Reply used for observation binding.", "observations": "At the switch."}

    def test_independent_families_and_hidden_checks(self):
        used = set(dataset.load())
        for shelf in ("packet-dev", "library-dev"):
            used |= set(library.load(library.catalogue(shelf)))
        self.assertFalse(used.intersection(self.items))
        self.assertEqual(len(self.items), 45)
        for split in curves.SPLITS:
            cases = dataset.select(self.items, split)
            self.assertEqual(len(cases), 15)
            self.assertEqual(dataset.inventory(cases)["probes"], 10)
            for c in cases.values():
                self.assertEqual(set(dataset.export_task(c)), {"id", "question", "context"})
                writer = dataset.writer_messages(c)
                self.assertEqual(len(writer), 1)
                expected = ("Material for this request:\n" + c["input"]["context"]
                            + "\n\nQuestion:\n" + c["input"]["question"])
                self.assertEqual(writer, [{"role": "user", "content": expected}])
                if "probe" in c:
                    pair = review.compare_messages(c, self.sample, self.sample, False)
                    for data in (writer, pair):
                        self.assertNotIn(c["probe"]["question"], dataset.compact(data))
                self.assertNotIn('"rules"', writer[0]["content"])

    def test_applications_change_questions_and_are_never_rule_twins(self):
        for split in curves.SPLITS:
            cases = dataset.select(self.items, split)
            for mode in ("answer", "source", "empty"):
                replies = {(k, i): self.sample for k in cases for i in (1, 2)}
                jobs, n = suite.reader_jobs(cases, replies, 2, mode, True)
                self.assertEqual(len(jobs), 20)
                self.assertGreater(n, 0)
                result = suite.transfer(cases, jobs, lambda *args: ([None, None], {}))
                self.assertEqual(result["pairs"], 0)
                self.assertEqual(result["values"]["missing"], 40)

    def test_changed_cases_supply_external_facts_and_admit_the_requested_input(self):
        def application(family, task, expected):
            probe = self.groups[family, task]["probe"]
            self.assertEqual(probe["answers"], expected)
            return probe["question"]

        # A comparison can show just the differences between the bills.
        # A new absolute bill would require knowing an individual visit fee.
        saving, extra = 48 - 12, 18 - 12 + 3
        self.assertIn("by $3", application("repair-quotes", "interpret",
                                          [saving / extra, 6 * extra - saving]))
        # The slot height is in the initial question, absent from the source.
        thickness = 0.1
        folds = 0
        while thickness * 2 <= 3:
            thickness *= 2
            folds += 1
        self.assertIn("3 mm", application("brochure-folds", "interpret", [folds, thickness]))
        self.assertIn("12-second", application("studio-tail", "plot",
                                              [100 / 2**(t // 3) for t in (6, 9)]))

    def test_all_functions_against_independent_calculations(self):
        for c in self.items.values():
            with self.subTest(c["family"], skill=c["skill"]):
                row = record(c, self.sample)
                self.assertFalse(curves.inspect(c, row)["flags"])
                if c["skill"] == "plot":
                    for line in row["series"]:
                        for point in line["points"]:
                            y = point[1]
                            point[1] += 0.05
                            self.assertIn("values", curves.inspect(c, row)["flags"])
                            point[1] = y

    def test_alternate_axes_need_whole_consistent_coordinate_changes(self):
        for family, bounds, rule in [
            ("courtyard", [0, 20], lambda x: x*(20-x)/2),
            ("paint-mix", [2, 8], lambda x: 80/x),
        ]:
            c = self.groups[family, "interpret"]
            requested = self.groups[family, "plot"]
            row = record(requested, self.sample)
            s = row["series"][0]
            s["domain"] = bounds
            x = [bounds[0] + (bounds[1]-bounds[0])*i/64 for i in range(65)]
            s["points"] = [[u, rule(u)] for u in x]
            self.assertFalse(curves.inspect(c, row)["flags"])
            self.assertTrue(curves.inspect(c, row)["alternate_axes"])
            self.assertIn("domain", curves.inspect(requested, row)["flags"])
            s["points"][2][1] += 1
            self.assertIn("values", curves.inspect(c, row)["flags"])
            self.assertFalse(curves.inspect(c, row)["alternate_axes"])

    def test_equivalent_series_order_and_wrong_envelopes(self):
        for name in ("repair-quotes", "ticket-lines", "print-batches"):
            c = self.groups[name, "plot"]
            row = record(c, self.sample)
            row["series"].reverse()
            self.assertFalse(curves.inspect(c, row)["flags"])
            a, b = row["series"]
            for p, q in zip(a["points"], b["points"]):
                p[1], q[1] = sorted([p[1], q[1]])
            flags = curves.inspect(c, row)["flags"]
            self.assertIn("values", flags)
            self.assertIn("incomplete", flags)

    def test_no_credit_for_duplicates_or_partly_correct_comparisons(self):
        c = self.groups["repair-quotes", "plot"]
        row = record(c, self.sample)
        row["series"][1]["points"][4][1] += 5
        self.assertEqual(curves.inspect(c, row)["matched"], 1)
        row["series"][1] = row["series"][0]
        self.assertEqual(curves.inspect(c, row)["flags"], ["incomplete", "repeated"])
        row["series"].pop()
        self.assertEqual(curves.inspect(c, row)["flags"], ["incomplete"])

    def test_extra_samples_missing_corners_units_and_domains(self):
        c = self.groups["print-batches", "plot"]
        row = record(c, self.sample)
        series = row["series"][0]
        self.assertIn([4, 16], series["points"])
        series["points"].remove([4, 16])
        self.assertIn("domain", curves.inspect(c, row)["flags"])
        c = self.groups["library-rewards", "plot"]
        row = record(c, self.sample)
        series = row["series"][0]
        series["points"].insert(1, [0.5, 0])
        series.update(kind="continuous", y_unit="visit")
        for issue in ["domain", "units", "continuity"]:
            self.assertIn(issue, curves.inspect(c, row)["flags"])
        c = self.groups["station-distance", "plot"]
        row = record(c, self.sample)
        row["series"][0]["domain"][0] = 0
        self.assertIn("domain", curves.inspect(c, row)["flags"])

    def test_scope_and_unreadable_are_independent_of_graph_math(self):
        plot, explain, short = (self.groups["shutter", s] for s in ("plot", "interpret", "deliver"))
        empty, good = record(short, self.sample), record(plot, self.sample)
        self.assertEqual(curves.inspect(plot, empty)["flags"], ["missing"])
        self.assertFalse(curves.inspect(explain, empty)["flags"])
        self.assertFalse(curves.inspect(explain, good)["flags"])
        self.assertEqual(curves.inspect(short, good)["flags"], ["unsolicited"])
        empty["unreadable"] = 1
        self.assertEqual(curves.inspect(short, empty)["flags"], ["unreadable", "unsolicited"])

    def test_trace_binding_and_repetitions(self):
        case = self.groups["ink-feed", "plot"]
        replies = {(case["id"], n): self.sample for n in [1, 2]}
        first = record(case, self.sample)
        second = record(case, self.sample, 2)
        jobs = list(curves.sample_plan({case["id"]: case}, replies))
        self.assertEqual([j["repeat"] for j in jobs], [1, 2])
        self.assertEqual(set(jobs[0]), {"id", "repeat", "positions", "answer_digest"})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "obs"
            def parse(*rows):
                path.write_text(suite.jsonl(rows), encoding="utf8")
                return curves.read(path, replies)
            self.assertEqual(set(parse(second, first)), set(replies))
            for bad in (dict(first, unreadable=True), dict(first, repeat=True),
                        dict(first, answer_digest="stale"), dict(first, leak=0),
                        dict(first, series=[12]), dict(first, unreadable=-1)):
                with self.assertRaises(ValueError):
                    parse(second, bad)
            for bad in ([], [True, 2], [2, "3"], [1, 2, 3], [1, 10**200]):
                row = copy.deepcopy(first)
                row["series"][0]["points"][0] = bad
                with self.assertRaises(ValueError):
                    parse(second, row)
            with self.assertRaises(ValueError):
                parse(first, second, first)
            with self.assertRaises(ValueError):
                parse(first)
            replies[case["id"], 2] = dict(self.sample, observations="changed")
            with self.assertRaises(ValueError):
                parse(first, second)

    def test_report_recomputes_chart_checks_and_cannot_attach_only_one_side(self):
        cases = dataset.select(self.items, "curve-dev")
        answers = {(k, 1): self.sample for k in cases}
        files = {"left": answers, "right": answers}
        decisions = {p: {"left": {"correct": 1}, "right": {"correct": 1}} for p in answers}
        with tempfile.TemporaryDirectory() as temp:
            args = SimpleNamespace(left_plots=Path(temp)/"l", right_plots=Path(temp)/"r")
            rows = [record(c, self.sample) for c in cases.values()]
            args.left_plots.write_text(suite.jsonl(rows), encoding="utf8")
            rows[0]["unreadable"] = 1
            args.right_plots.write_text(suite.jsonl(rows), encoding="utf8")
            body = report.plot_report(args, cases, files, {"split": "curve-dev"}, decisions)
            self.assertIn("Both checks", body)
            self.assertIn("Alternate axis", body)
            self.assertIn("unreadable", body)
            with self.assertRaises(ValueError):
                report.plot_report(args, cases, files, {"split": "development"}, decisions)
            args.left_plots = None
            with self.assertRaises(ValueError):
                report.plot_report(args, cases, files, {"split": "curve-dev"}, decisions)
