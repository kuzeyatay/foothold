"""Reading tasks vary the surrounding text, target or request independently."""
import copy
from importlib.resources import files
import json
import unittest

from foothold import curves, dataset, library, measurement, passages, report, review, suite


def originals():
    return list(dataset.lines(files("foothold").joinpath("passages.jsonl").read_text("utf8")))


class ReadingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = passages.load()

    def test_inventory_and_disjoint_topics(self):
        seen = set(dataset.load()) | set(curves.load()) | set(library.load(library.catalogue()))
        seen.update(library.load(library.catalogue("packet-dev")))
        families, paragraphs = set(), set()
        for name, count in zip(passages.SPLITS, (8, 8, 16)):
            cases = dataset.select(self.book, name)
            stats = dataset.inventory(cases)
            self.assertEqual((stats["questions"], stats["families"], stats["probes"]), (4*count, count, 2*count))
            self.assertEqual(stats["skills"], dict.fromkeys(passages.CONDITIONS, count))
            self.assertFalse(seen & cases.keys())
            new = {r["family"] for r in cases.values()}
            self.assertFalse(new & families)
            families.update(new)
            for row in originals():
                if row["split"] == name:
                    for key in ("neutral", "adjacent", "highlight"):
                        normalized = " ".join(row[key].casefold().split())
                        self.assertNotIn(normalized, paragraphs)
                        paragraphs.add(normalized)

    def test_every_control_holds_the_other_inputs_fixed(self):
        for row in originals():
            quiet, target, marked, explicit = list(passages.tasks(row))
            a, b, c, d = (case["input"] for case in (quiet, target, marked, explicit))
            self.assertEqual(a["question"], b["question"])
            self.assertEqual(a["context"].replace(row["neutral"], row["adjacent"]), b["context"])
            self.assertEqual(c["question"], b["question"])
            self.assertNotEqual(c["context"], b["context"])
            def page(text):
                self.assertEqual(text.count("<mark>"), 1)
                self.assertEqual(text.count("</mark>"), 1)
                return text.replace("<mark>", "").replace("</mark>", "")
            self.assertEqual(page(b["context"]), page(c["context"]))
            self.assertEqual(b["context"], d["context"])
            self.assertNotEqual(b["question"], d["question"])
            self.assertEqual(quiet["probe"], target["probe"])
            self.assertNotIn("probe", marked)
            self.assertNotIn("probe", explicit)

    def test_keys_are_hidden_and_marks_survive_export(self):
        for row in self.book.values():
            writer = dataset.writer_messages(row)
            emitted = dataset.export_task(row)
            self.assertIn("<mark>", writer[0]["content"])
            self.assertEqual(set(emitted), {"question", "context", "id"})
            changed = dict(row, requirement="different", pitfall="different", skill="different",
                           family="different", probe={"question": "hidden", "answers": [11, 12]})
            self.assertEqual(dataset.writer_messages(changed), writer)
            self.assertEqual(dataset.export_task(changed), emitted)
            # A lookup value can coincide with the rubric. Check the full
            # delivery, rather than forbidding a year printed on the page.
            self.assertEqual(writer, [{"role": "user", "content":
                f'Material for this request:\n{emitted["context"]}\n\nQuestion:\n{emitted["question"]}'}])
            if "probe" in row:
                prompt = review.compare_messages(row, {"text": "a"}, {"text": "b"}, False)
                self.assertNotIn(row["probe"]["question"], str(writer) + str(prompt))
                reader = review.reader_messages(row, {"text": "reply"})
                self.assertEqual(json.loads(reader[1]["content"]),
                                 {"evidence": {"text": "reply"}, "problem": row["probe"]["question"]})

    def test_malformed_or_leaky_sources(self):
        one, two = originals()[:2]
        for error in ({"neutral": one["adjacent"]}, {"title": "<mark>heading"},
                      {"other": one["question"]}, {"extra": "leak"},
                      {"adjacent": one["probe"]["question"]},
                      {"probe": {"question": "test", "answers": [0]}}):
            with self.assertRaises(ValueError):
                passages.validate([dict(one, **error)])
        for key in ("highlight", "adjacent", "neutral", "family", "probe"):
            with self.assertRaises(ValueError):
                passages.validate([one, dict(two, **{key: one[key]})])

    def test_losses_do_not_disappear_into_a_sum_or_cross_repetitions(self):
        rows = dataset.select(self.book, "passage-dev", family=["reading-line"])
        scores = {}
        for k, row in rows.items():
            scores[k, 1] = {"left": row["skill"] == "quiet", "right": True}
            scores[k, 2] = {"left": row["skill"] == "nearby", "right": True}
        a, b, c = passages.contrasts(rows, scores)
        self.assertEqual(a["pairs"], 2)
        self.assertEqual(a["left"], {"first": 1, "second": 1, "lost": 1, "gained": 1, "both": 0})
        self.assertEqual(a["right"]["both"], 2)
        self.assertEqual([b["to"], c["to"]], ["shift", "specific"])
        self.assertEqual(b["left"]["lost"], 1)
        subset = {pos: result for pos, result in scores.items() if rows[pos[0]]["skill"] in ("quiet", "shift")}
        self.assertEqual(passages.contrasts(rows, subset), [])

    def test_same_changed_problem_is_not_a_different_rule_twin(self):
        for split in passages.SPLITS:
            rows = dataset.select(self.book, split)
            jobs, calls = suite.reader_jobs(rows, {}, 2, "empty", True)
            self.assertEqual(len(jobs), 2*calls)
            self.assertEqual(suite.reader_jobs(rows, {}, 2, "source", True)[1], len(jobs))
            readings = {pos: (rows[pos[0]]["probe"]["answers"] if rows[pos[0]]["skill"] == "quiet"
                              else [None, None]) for pos, _, _ in jobs}
            totals = measurement.transfer(rows, readings)
            self.assertEqual(totals["pairs"], 0)
            self.assertEqual(totals["passages"][0]["reader"]["lost"], calls)
            self.assertEqual(totals["passages"][0]["reader"]["both"], 0)

    def test_only_validated_mark_boundaries_become_html(self):
        case = copy.deepcopy(next(iter(self.book.values())))
        case["input"]["context"] = "<b>title</b> <mark><img src=x></mark><script>text</script>"
        html = report.given_material(case)
        self.assertIn("<mark>&lt;img src=x&gt;</mark>", html)
        self.assertNotIn("<script>", html)
        self.assertNotIn("<b>", html)
        case["split"] = "development"
        self.assertNotIn("<mark>", report.given_material(case))

    def test_independent_changed_keys(self):
        # Each calculation uses the changed numbers, independent of the author's reply.
        def rounds(steps):
            w, d = 1, 0
            for _ in range(steps):
                w, d = 2*w, w+d
            return [w, d]

        def turn(x):
            return (x + 360) % 360

        def ticket(q):
            return 100*q / (4+1)

        expected = {
            "line": [(18-13)*2, 15/(18-13)], "bell": [7-1, 4*(7-1)],
            "draw": [ticket(4), ticket(1)], "page": ["loose", "secure"], "theatre": ["sam", 11],
            "floor": [8*(9//3), 8*(9//3+1)], "balance": [10-7+7, 10-7], "route": [15-12, 12-7],
            "pulley": [2*30, 90/2], "backlog": ["indexing", "yes"],
            "sampling": [315-360, 380-360], "packing": [max(6, 20/5), max(3, 35/5)],
            "proof": ["excluded", "uncertain"], "relay": [80-1, 81-81%10],
            "tiles": [6+2, 8**2-6**2], "tickets": ["yes", "no"],
            "reservoir": [18-(4+2)*2, 18/(4+2)], "sequence": rounds(3),
            "reels": [2*15, 2*30], "rhythm": [2+6, min(2+6, 9)-5],
            "exchange": [24/8, 24/4], "dye": [96/2, 96/2**3], "clause": ["yes", "no"],
            "angle": [turn(20-90), turn(335+50)], "return": [510-420, 300-420],
            "editing": ["dash", "dots"], "counter": [1325-1200, (1325-1200)*4/100],
            "ladder": [25+2, 25+2-5], "fold": [20/4, 20], "reference": [90-120, 90+70-120],
            "routing": ["south", "no"], "mask": [250*4**2/100, 250*4**3/1000],
        }
        actual = {r["family"].removeprefix("reading-"): r["probe"]["answers"] for r in originals()}
        self.assertEqual(expected, actual)
