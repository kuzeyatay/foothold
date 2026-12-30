"""Check offline rendering and strict evidence matching with structural inputs."""
import copy
import json
from pathlib import Path
import tempfile
import unittest

from foothold import __version__, dataset, measurement, passages, review, suite


class ReportTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder = Path(d.name)
        self.prepare("development", "reconstruct-Gate")

    def prepare(self, split, family, candidate="a different record"):
        pack = passages if split in passages.SPLITS else dataset
        self.cases = dataset.select(pack.load(), split, family=[family])
        self.ids = sorted(self.cases)
        self.manifest = {"version": __version__, "pack": pack.PACK, "ids": self.ids, "split": split,
                         "model": "evaluator", "effort": "", "repeats": 1, "endpoint_digest": "a", "chatmock": False}
        self.slots = review.expected_slots(self.cases, 1)
        self.files = {}
        self.writers = []
        for name, body in (("left", 'X & Y <script>alert(1)</script>'), ("right", candidate)):
            rows = {(key, i): {"id": key, "text": body} for key, i in self.slots}
            self.files[name] = self.folder / (name + ".jsonl")
            self.files[name].write_text(suite.jsonl(rows.values()), encoding="utf8")
            self.writers.append(rows)
        self.samples = dataset.digests(self.writers)
        self.decisions = {}
        for pos in self.slots:
            first = "right" if review.right_first(*pos) else "left"
            second = "right" if first == "left" else "left"
            bad = [1, 1, 1, 0, 1] if pos == self.slots[-1] else [1]*5
            self.decisions[pos] = measurement.decision(
                dict(left=[1]*5, right=bad, winner="tie", order=first, reason="</style><img src=x>"),
                dict(left=[1]*5, right=[1]*5, winner="tie", order=second, reason="two"),
            )
        self.data = measurement.summarize(self.cases, self.decisions)
        terms = measurement.first_mentions(self.cases, *self.writers)
        if terms:
            self.data["first_mentions"] = terms
        self.data.update(manifest=dict(self.manifest, command="compare", samples=self.samples),
                         evaluator={"calls": 4}, writer=measurement.paired_cost(self.cases, *self.writers))
        self.write("comparison", self.data)
        self.probe = {}
        for i, name in enumerate(("probe-left", "probe-right", "empty", "source")):
            evidence = [self.samples[i]] if i < 2 else []
            m = dict(self.manifest, command="probe", mode="answer" if i < 2 else name, samples=evidence, shared=True)
            sample = {"manifest": m, "evaluator": {"calls": 2},
                      "items": [{"id": k, "repeat": j, "response": [None, 0]} for k, j in self.slots
                                if "probe" in self.cases[k]]}
            self.write(name, sample)
            self.probe[name] = sample

    def write(self, name, data):
        self.files[name] = self.folder / (name + ".json")
        self.files[name].write_text(json.dumps(data), encoding="utf8")

    def report(self, *options):
        dest = self.folder / "out.html"
        argv = ["report", str(self.files["comparison"]), "--out", str(dest)]
        for option in options:
            argv += ["--" + option, str(self.files[option])]
        suite.run(suite.parser().parse_args(argv))
        return dest.read_text("utf8")

    def test_passages_use_both_orders_and_recompute_reading_contrasts(self):
        self.prepare("passage-dev", "reading-line")
        self.assertEqual(len(self.data["passages"]), 3)
        self.data["passages"] = []
        self.write("comparison", self.data)
        page = self.report("left", "right", "probe-left", "probe-right", "source", "empty")
        self.assertIn('aria-label="Reading contrasts"', page)
        self.assertIn('aria-label="Reader results with a nearby story"', page)
        self.assertNotIn('aria-label="Sensitivity to a changed rule"', page)
        self.assertIn("<mark>The feed belt", page)
        self.assertNotIn("<script>", page)
        self.data["manifest"]["pack"] = dataset.PACK
        self.write("comparison", self.data)
        with self.assertRaisesRegex(ValueError, "pack"):
            self.report()

    def test_supported_steps_are_rebuilt_from_both_orders(self):
        self.prepare("worked", "work-Counter")
        page = self.report("left", "right")
        self.assertIn('aria-label="Worked steps"', page)
        self.assertIn("Base gaps", page)
        self.assertNotIn("First use", page)

    def test_first_mentions_remain_separate_and_match_visible_text(self):
        self.prepare("meaning", "meaning-Parcel", "SKU (stock keeping unit)")
        page = self.report("left", "right")
        self.assertIn('aria-label="First use"', page)
        self.assertNotIn("Worked steps", page)
        self.assertEqual(self.data["first_mentions"]["n"], 2)
        self.assertEqual(self.data["first_mentions"]["right"]["together"], 1)
        self.data["first_mentions"]["right"]["together"] = 2
        self.write("comparison", self.data)
        with self.assertRaisesRegex(ValueError, "First-mention counts"):
            self.report("left", "right")

    def test_rejected_review_usage_is_visible_but_separate_from_writer_cost(self):
        self.data["evaluator"] = {"calls": 5, "total": {"sum": 500},
                                  "rejected": {"calls": 1, "total": {"sum": 78}}}
        self.write("comparison", self.data)
        html = self.report()
        self.assertIn("5 calls and 500 tokens", html)
        self.assertIn("1 rejected · 78 tokens", html)

    def test_report_is_script_free_and_lists_regressions_first(self):
        html = self.report("left", "right", "probe-left", "probe-right", "empty", "source")
        self.assertNotIn("<script", html)
        self.assertNotIn("<img", html)
        self.assertIn("X &amp; Y &lt;script&gt;", html)
        self.assertIn("default-src 'none'", html)
        self.assertIn("Shared facts", html)
        self.assertIn("No explanation", html)
        self.assertIn("A = Candidate", html)
        self.assertIn("A = Baseline", html)
        self.assertIn("Ties accounted for 4", html)
        self.assertIn("Omit one family", html)
        self.assertLess(html.index(self.ids[-1]), html.index(self.ids[0]))
        with self.assertRaises(FileExistsError):
            self.report()

    def test_no_answers_embedded_by_default(self):
        result = self.report()
        self.assertNotIn("X &amp; Y", result)
        self.assertNotIn("Changed problem", result)
        self.assertIn("lost pass", result)

    def test_answers_must_match_the_paired_run(self):
        for parts in (("left",), ("probe-left",), ("empty", "source"), ("probe-left", "probe-right", "source")):
            with self.assertRaises(ValueError):
                self.report(*parts)
        self.files["left"] = self.files["right"]
        with self.assertRaises(ValueError):
            self.report("left", "right")

    def test_switched_roles_invalid_dimensions_and_corrupt_rollups(self):
        for change in ({"winner": "left"}, {"left": [1]*6}, {"right": [1, True, 0, 1, 1]}):
            bad = copy.deepcopy(self.data)
            bad["items"][0]["orders"][0].update(change)
            self.write("comparison", bad)
            with self.assertRaises(ValueError):
                self.report()
        bad = copy.deepcopy(self.data)
        bad["items"][0]["orders"].reverse()
        self.write("comparison", bad)
        with self.assertRaises(ValueError):
            self.report()

    def test_both_reviews_are_required_for_each_question(self):
        for name, value in (("orders", None), ("reasons", "ab")):
            bad = copy.deepcopy(self.data)
            item = bad["items"][0]
            if value is None:
                del item[name]
            else:
                item[name] = value
            self.write("comparison", bad)
            with self.assertRaises(ValueError):
                self.report()

    def test_length_uses_only_text_and_distinguishes_wins_from_ties(self):
        from foothold.report import reading_length
        files = {s: {} for s in ("left", "right")}
        items = {}
        for i, (a, b, winner) in enumerate([("a", "ab", "right"), ("bc", "a", "right"),
                                              ("f", "gh", "split"), ("e", "e", "left"),
                                              ("abc", "defg", "tie"), ("", "hi", "left")]):
            files["left"][i] = {"text": a, "observations": "description" * 40}
            files["right"][i] = {"text": b}
            items[i] = {"winner": winner, "left": {"fit": 1}, "right": {"fit": int(i > 0)}}
        body = reading_length(items, files)
        self.assertIn('Text on both sides</th><td>5</td>', body)
        self.assertIn('Both passed</th><td>4</td>', body)
        self.assertIn('<td>1</td><td>1</td></tr>', body)
        self.assertIn('<td>0</td><td>1</td></tr>', body)
        self.assertEqual(reading_length(items, {}), "")

    def test_visible_verdicts_and_matched_reader_changes(self):
        result = self.report("probe-left", "probe-right", "empty", "source")
        self.assertEqual(result.count("Verdict Tie"), 4)
        self.assertIn("All changed problems", result)
        self.assertIn("Solved without help", result)
        self.assertIn("Missed under both controls", result)
        self.assertIn("Did the reviewer and reader agree?", result)
        self.assertIn("Did the rule make a difference?", result)
        self.assertIn("Fits other rule", result)
        self.assertIn("Did the answer adapt?", result)
        self.assertIn("Same request, different material", result)

    def test_tampered_reviews_and_mixed_readers(self):
        for update in ({"model": "different"}, {"effort": "high"}, {"shared": False},
                       {"samples": [self.samples[0]]}, {"repeats": 2}, {"mode": "source"}):
            other = copy.deepcopy(self.probe["probe-right"])
            other["manifest"].update(update)
            self.write("probe-right", other)
            with self.assertRaises(ValueError):
                self.report("probe-left", "probe-right")
        for update in ({"reasons": []}, {"winner": "both"}, {"left": {"bridge": 1}}, {"repeat": 4}):
            bad = copy.deepcopy(self.data)
            bad["items"][0].update(update)
            self.write("comparison", bad)
            with self.assertRaises(ValueError):
                self.report()
        self.write("comparison", dict(self.data, items=self.data["items"][:1]))
        with self.assertRaises(ValueError):
            self.report()
