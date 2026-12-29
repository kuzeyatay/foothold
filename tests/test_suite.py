"""Check visibility and grading without a network or a substitute model."""
import copy
import json
from pathlib import Path
import re
import tempfile
import unicodedata
import unittest

from foothold import dataset as data, review, suite


class DatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = data.load()

    def test_meaning_sources_are_paired_and_grading_criteria_are_private(self):
        rows = data.select(self.book, "meaning")
        self.assertEqual(sum(len(r.get("gloss", [])) for r in rows.values()), 8)
        families = {}
        for row in rows.values():
            families.setdefault(row["family"], []).append(row)
            copy_row = dict(row, gloss="hidden gloss", requirement="hidden target", pitfall="hidden warning")
            self.assertEqual(data.export_task(copy_row), data.export_task(row))
            self.assertEqual(data.writer_messages(copy_row), data.writer_messages(row))
            if row["skill"] == "brief":
                self.assertNotIn("gloss", row)
                self.assertNotIn("probe", row)
        self.assertEqual(len(families), 20)
        for family, (first, second) in families.items():
            self.assertEqual(first["input"]["context"], second["input"]["context"], family)
            self.assertNotEqual(first["input"]["question"], second["input"]["question"])
            self.assertNotEqual(first["skill"], "brief")
            self.assertEqual(second["skill"], "brief")
        bad = next(row for row in rows.values() if "gloss" in row)
        for gloss in ([], ["QC"], [["QC", "invented words"]], bad["gloss"] * 2):
            with self.assertRaises(ValueError):
                data.validate([dict(bad, gloss=gloss)])

    def test_introductions_and_reference_edits_have_the_same_source(self):
        rows = data.select(self.book, "sections")
        self.assertEqual(sum(len(r.get("gloss", [])) for r in rows.values()), 4)
        families = {}
        for case in rows.values():
            families.setdefault(case["family"], []).append(case)
            self.assertEqual("probe" in case, case["skill"] == "introduce")
        for teach, edit in families.values():
            self.assertEqual(teach["input"]["context"], edit["input"]["context"])
            self.assertNotEqual(teach["input"]["question"], edit["input"]["question"])
            self.assertEqual([teach["skill"], edit["skill"]], ["introduce", "edit"])

    def test_each_worked_explanation_has_a_short_same_passage_control(self):
        families = {}
        for case in data.select(self.book, "worked").values():
            families.setdefault(case["family"], []).append(case)
        self.assertEqual(len(families), 28)
        for key, rows in families.items():
            with self.subTest(key):
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0]["input"]["context"], rows[1]["input"]["context"])
                self.assertNotEqual(rows[0]["input"]["question"], rows[1]["input"]["question"])
                self.assertEqual(sum(r["skill"] == "deliver" for r in rows), 1)
                for row in rows:
                    self.assertEqual("probe" in row, row["skill"] in ("calculation", "derivation"))

    def test_reader_has_the_rule_before_testing_the_boundary(self):
        # Keep conventions explicit in the source control. Explanations
        # are evaluated separately, with no access to the original card.
        rows = data.select(self.book, "meaning")
        for family, clue in (("Clock", "45 minutes or less"),
                             ("Motion", "performer's point of view")):
            case, = (r for r in rows.values() if r["family"] == "meaning-" + family and "probe" in r)
            def evidence(mode):
                messages = review.reader_messages(case, {"text": "response"}, mode)
                return json.loads(messages[1]["content"])["evidence"]
            self.assertIn(clue, evidence("source")["text"])
            self.assertEqual(evidence("answer"), {"text": "response"})
            self.assertEqual(evidence("empty"), {})

    def test_calibration_can_exchange_a_lesson_and_its_reference_job(self):
        for split in ("worked", "meaning", "sections"):
            cases = data.select(self.book, split)
            samples = {(k, i): {"text": k} for k, i in review.expected_slots(cases, 2)}
            swapped = suite.mismatched(cases, samples)
            self.assertEqual(len(swapped), 2 * len(cases))
            for row in swapped:
                a, b = cases[row["id"]], cases[row["text"]]
                self.assertEqual(a["family"], b["family"])
                self.assertNotEqual(a["skill"], b["skill"])
                self.assertEqual(a["input"]["context"], b["input"]["context"])
                self.assertNotEqual(a["input"]["question"], b["input"]["question"])

    def test_only_reviewers_receive_the_working_criterion(self):
        answer = {"text": "This is an answer."}
        for task in self.book.values():
            prompt, _ = review.compare_messages(task, answer, answer, False)
            if task["split"] not in ("worked", "sections"):
                self.assertEqual(prompt["content"], review.REVIEW)
                continue
            rubric = review.WORKED if task["split"] == "worked" else review.SECTIONS
            note = rubric[task["skill"]]
            self.assertIn(note, prompt["content"])
            self.assertNotIn(note, str(data.writer_messages(task)))
            # A short lookup can legitimately repeat words in the passage.
            hidden = dict(task, requirement="hidden rule", pitfall="secret", skill="other")
            self.assertEqual(data.export_task(task), data.export_task(hidden))
            self.assertEqual(data.writer_messages(task), data.writer_messages(hidden))
            if task.get("probe"):
                self.assertNotIn(note, str(review.reader_messages(task, answer)))
        self.assertIn("visible", review.WORKED["calculation"])
        self.assertIn("No equation", review.WORKED["mechanism"])
        self.assertIn("No explanation", review.WORKED["deliver"])

    def test_split_by_family(self):
        seen = set()
        sizes = [(112, 57, 36), (24, 8, 8), (104, 64, 36), (24, 8, 4), (118, 74, 8),
                 (56, 28, 20), (40, 20, 14), (24, 12, 12)]
        self.assertEqual(len(data.SPLITS), len(sizes))
        self.assertEqual(len(self.book), 502)
        for split, expected in zip(data.SPLITS, sizes):
            cases = data.select(self.book, split)
            summary = data.inventory(cases)
            self.assertEqual(tuple(summary[k] for k in ("questions", "families", "probes")), expected)
            keys = {c["family"] for c in cases.values()}
            self.assertTrue(seen.isdisjoint(keys))
            seen.update(keys)
        self.assertEqual(len(data.select(self.book, smoke=True)), 8)
        with self.assertRaises(ValueError):
            data.select(self.book, "test", smoke=True)

    def test_public_splits_use_separate_material(self):
        # Reusing a source within a family tests sensitivity to the request.
        # A repeated task or application across splits would spoil a holdout.
        spans = {}
        questions, applications = set(), set()

        def normalize(value):
            text = unicodedata.normalize("NFKC", value).casefold()
            return " ".join(re.findall(r"[^\W_]+", text))

        for key, case in self.book.items():
            question = normalize(case["input"]["question"])
            context = normalize(case["input"]["context"])
            test = normalize(case.get("probe", {}).get("question", ""))
            questions.add(question)
            if test:
                applications.add(test)
            combined = re.sub(r"\d+", "0", (context + " " + question).strip())
            for name, value in (("request", question), ("context", context),
                                ("application", test), ("renumbered task", combined)):
                if value:
                    split = spans.setdefault((name, value), case["split"])
                    self.assertEqual(split, case["split"], (key, name))
        self.assertTrue(questions.isdisjoint(applications))

    def test_reject_changed_ids_mixed_families_and_extra_fields(self):
        rows = list(copy.deepcopy(self.book).values())
        with self.assertRaises(ValueError):
            data.validate(rows + [rows[0]])
        rows[0]["input"]["extra"] = "hint"
        with self.assertRaises(ValueError):
            data.validate(rows)
        rows[0]["input"].pop("extra")
        rows[0]["split"] = "test"
        with self.assertRaises(ValueError):
            data.validate(rows)
        rows[0]["input"]["question"] = "different task"
        with self.assertRaises(ValueError):
            data.validate(rows)

    def test_writer_gets_only_available_information(self):
        for key, c in self.book.items():
            student = data.export_task(c)
            self.assertEqual(set(student), {"id", "question", "context"})
            hidden = dict(id="Secret", skill="Secret", family="Secret", turn=99, split="Secret",
                          requirement="Secret", pitfall="Secret", probe={"question": "Secret", "answers": [0, 1]})
            messages = data.writer_messages(c)
            self.assertEqual(messages, data.writer_messages({**c, **hidden}))
            body = messages[-1]["content"]
            self.assertIn(student["question"], body)
            self.assertIn(student["context"], body)
            self.assertNotIn(key, body)
            if "probe" in c:
                self.assertNotIn(c["probe"]["question"], body)
            if c.get("turn") == 2:
                first = next(v for v in self.book.values() if v["family"] == c["family"] and v.get("turn") == 1)
                self.assertIn(first["input"]["question"], body)
                self.assertNotIn(student["question"], data.writer_messages(first)[0]["content"])

    def test_mismatch_rotates_same_topic_only_and_drops_identifying_metadata(self):
        cases = data.select(self.book, smoke=True)
        records = {(k, i): {"text": k, "model": "metadata", "usage": {}, "observations": str(i)}
                   for k, i in review.expected_slots(cases, 2)}
        swapped = suite.mismatched(cases, records)
        self.assertEqual(len(swapped), 16)
        self.assertEqual(swapped, suite.mismatched(dict(reversed(list(cases.items()))), records))
        for row in swapped:
            self.assertEqual(set(row), {"id", "text", "repeat", "observations"})
            self.assertEqual(row["observations"], str(row["repeat"]))
            self.assertNotEqual(row["id"], row["text"])
            self.assertEqual(cases[row["id"]]["family"], cases[row["text"]]["family"])
        self.assertEqual(sorted((r["text"], r["repeat"]) for r in swapped), sorted(records))
        key = next(iter(cases))
        with self.assertRaises(ValueError):
            suite.mismatched({key: cases[key]}, {(key, 1): records[key, 1]})
        unrelated = copy.deepcopy(cases)
        unrelated[key]["input"] = {"context": "new material", "question": "unrelated"}
        with self.assertRaises(ValueError):
            suite.mismatched(unrelated, records)

    def test_live_writer_uses_the_dry_run_inputs(self):
        cases = data.select(self.book, smoke=True)
        jobs = suite.writer_jobs(cases, 2, "Writer")
        self.assertEqual(len(jobs), len(cases) * 2)
        for key, rep, messages in jobs:
            self.assertEqual(messages, data.writer_messages(cases[key], "Writer"))
            self.assertEqual(messages[0], {"role":"system","content":"Writer"})
            self.assertNotIn(key, str(messages))
            self.assertIn(rep, (1, 2))

    def test_grading_and_application_are_independent(self):
        sample = {"text": "Text", "observations": "Graph", "model": "internal-only", "usage": {}}
        for c in (v for v in self.book.values() if "probe" in v):
            judge = review.compare_messages(c, sample, sample, False)
            reader = review.reader_messages(c, sample)
            modified = {**c, "probe": {**c["probe"], "answers": ["secret", 999]}}
            self.assertEqual(review.reader_messages(modified, sample), reader)
            self.assertEqual(review.compare_messages(modified, sample, sample, False), judge)
            self.assertNotIn(c["probe"]["question"], judge[1]["content"])
            self.assertNotIn("internal-only", reader[1]["content"])
            visible = json.loads(reader[1]["content"])
            self.assertEqual(set(visible), {"problem", "evidence"})
            self.assertEqual(visible["evidence"], {"text": "Text", "observations": "Graph"})
            self.assertIn(c["probe"]["question"], visible["problem"])
            self.assertEqual(set(json.loads(judge[1]["content"])["A"]), {"text", "observations"})

    def test_follow_up_facts_belong_to_the_reader_only(self):
        expected = {"day-Ferry", "day-Handover"}
        exercises = [row for row in self.book.values()
                     if row["split"] == "everyday" and row.get("probe", {}).get("givens")]
        self.assertEqual({c["family"] for c in exercises}, expected)
        self.assertEqual(len(exercises), len(expected))
        for c in exercises:
            given = c["probe"]["givens"]
            hidden = copy.deepcopy(c)
            del hidden["probe"]["givens"]
            student = {"text": "Visible reply"}
            self.assertEqual(data.export_task(c), data.export_task(hidden))
            self.assertEqual(data.writer_messages(c), data.writer_messages(hidden))
            self.assertEqual(review.compare_messages(c, student, student, False),
                             review.compare_messages(hidden, student, student, False))
            for mode in ("answer", "empty", "source"):
                with self.subTest(family=c["family"], mode=mode):
                    messages = review.reader_messages(c, student, mode)
                    strict = review.reader_messages(c, student, mode, shared=False)
                    body = data.decode(messages[1]["content"])
                    self.assertEqual(body.pop("problem"), given + "\n" + c["probe"]["question"])
                    self.assertNotIn(given, data.compact(body))
                    self.assertEqual(strict, review.reader_messages(hidden, student, mode))
            if c["family"] == "day-Ferry":
                self.assertIn("09:40", given)
                self.assertNotRegex(given, r"09:31|09:51|cutoff|minutes")
            else:
                self.assertIn("slot", given)
                self.assertNotRegex(given, r"lock|rack|key")

    def test_everyday_rubrics_only_demand_what_the_evidence_supports(self):
        rules = {r["family"]: r["requirement"] for r in self.book.values()
                 if r["split"] == "everyday" and r["skill"] == "writing"}
        self.assertIn("reporting", rules["day-Credit"])
        self.assertNotIn("Give Jo writing credit", rules["day-Credit"])
        self.assertIn("Quotation marks", rules["day-Rehearsal"])
        bike = next(r for r in self.book.values()
                    if r["family"] == "day-Handover" and r["skill"] == "procedure")
        self.assertIn("unspecified", bike["requirement"])

    def test_twins_deduplicated_within_repetition_only(self):
        rows = data.select(self.book, family=["reconstruct-Fare"])
        for n in (1, 3):
            jobs, distinct = suite.reader_jobs(rows, {}, n, "empty", True)
            self.assertEqual((len(jobs), distinct), (2*n, n))
            self.assertEqual(suite.reader_jobs(rows, {}, n, "source", True)[1], 2*n)
            self.assertNotEqual(jobs[0][1], suite.reader_jobs(rows, {}, n, "empty", False)[0][0][1])
        for split in data.SPLITS:
            selected = data.select(self.book, split)
            jobs, count = suite.reader_jobs(selected, {}, 1, "source", True)
            self.assertEqual(len(jobs), count)
            for _, _, messages in jobs:
                self.assertTrue(json.loads(messages[-1]["content"])["evidence"]["text"].strip())

    def test_incomplete_or_duplicate_answers_rejected(self):
        rows = data.select(self.book, smoke=True)
        items = [{"id": key, "text": "abc"} for key in rows]
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "answers.jsonl"

            def check(answers):
                path.write_text(suite.jsonl(answers), encoding="utf-8-sig")
                return review.check_coverage(rows, data.read_answers(path, rows))

            self.assertEqual(check(items), 1)
            self.assertEqual(check(items + [dict(r, repeat=2) for r in items]), 2)
            for bad in ([], items[:-1], items + [items[0]], items + [dict(items[0], repeat=3)],
                        [dict(items[0], repeat=True)], [dict(items[0], id="missing")],
                        [dict(items[0], text=" ")], [dict(items[0], criterion="leak")]):
                with self.assertRaises(ValueError):
                    check(bad)

    def test_strict_json_and_outcomes(self):
        for bad in ('{"k":1,"k":2}', '[NaN]', '[Infinity]', 'JSON [4, 2]'):
            with self.assertRaises(ValueError):
                data.decode(bad)
        for bad in ("true", "{}", "[true,0]", "[[]]", "[1]", "[4,5,6]", '[" ",2]', '[1e900,2]'):
            with self.assertRaises(ValueError):
                review.responses(bad)
        self.assertEqual(review.responses('[" YeS ", null]'), ["yes", None])
        self.assertEqual(review.responses('[-3,-0.4]'), [-3, -.4])

    def test_reversed_answers_and_ratings(self):
        sample = {"A": [1,0,1,1,1], "B": [1]*5, "winner": "B", "reason": "Wrong sign."}
        self.assertEqual(review.grade(data.compact(sample), False)["winner"], "right")
        self.assertEqual(review.grade(data.compact(sample), True)["winner"], "left")
        for k in self.book:
            self.assertNotEqual(review.right_first(k, 1), review.right_first(k, 2))
        for bad in (dict(A=[2]*5), dict(B=[True]*5), dict(A=[0]*4), dict(winner="left"), dict(reason="")):
            with self.assertRaises(ValueError):
                review.grade(data.compact({**sample, **bad}), False)
