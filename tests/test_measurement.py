import json
from pathlib import Path
import tempfile
import unittest

from foothold import dataset, measurement as m, review, transport as t


def receipt(pin=100, output=20, cached=80):
    return dict(elapsed_ms=700, usage=dict(prompt_tokens=pin, completion_tokens=output,
                total_tokens=pin+output, prompt_tokens_details=dict(cached_tokens=cached),
                completion_tokens_details=dict(reasoning_tokens=5)))


class AccountingTests(unittest.TestCase):
    def test_first_use_is_a_literal_diagnostic_without_a_grade(self):
        for phrase, expected in (
            ("**EDC** (editor’s date code)", "together"),
            ("Editor’s date code (EDC) applies.", "together"),
            ("EDC means editor's date code.", "separate"),
            ("EDC is shown. EDC (editor's date code).", "separate"),
            ("EDC was entered yesterday.", "short_only"),
            ("Look for the editor's date code.", "full_only"),
            ("ZEDC", "neither"),
        ):
            self.assertEqual(m.expansion_status(phrase, "EDC", "editor's date code"), expected, phrase)
        self.assertEqual(m.expansion_status("SKU (stock-keeping unit)", "SKU", "stock keeping unit"), "together")
        cases = dataset.select(dataset.load(), "meaning")
        left = {(k, 1): {"text": ""} for k in cases}
        right = {slot: {"text": "WMS (warehouse management system). SKU."} for slot in left}
        info = m.first_mentions(cases, left, right)
        self.assertEqual(info["n"], 8)
        self.assertEqual(info["left"]["neither"], 8)
        self.assertEqual(info["right"]["together"], 1)
        self.assertEqual(info["right"]["short_only"], 1)
        self.assertEqual(sum(info["right"].values()), 8)
        with self.assertRaises(ValueError):
            m.first_mentions(cases, left, {})

    def test_a_correct_result_can_lose_the_worked_step(self):
        cases = dataset.select(dataset.load(), "worked", family=["work-Relay"])
        work, control = sorted(cases, key=lambda k: cases[k]["skill"])
        yes = dict.fromkeys(review.DIMENSIONS, 1)
        gaps = dict(yes, bridge=0)
        wrong = dict(yes, correct=0)
        rows = {
            (work, 1): {"left": yes, "right": gaps},
            (work, 2): {"left": wrong, "right": yes},
            (control, 1): {"left": yes, "right": gaps},
        }
        results = m.worked_steps(cases, rows)
        self.assertEqual(set(results), {"calculation"})
        calc = results["calculation"]
        self.assertEqual(calc["n"], 2)
        self.assertEqual(calc["left"], {"supported": 1, "correct_without_step": 0})
        self.assertEqual(calc["right"], {"supported": 1, "correct_without_step": 1})
        self.assertEqual(calc["lost"], [[work, 1]])
        self.assertEqual(calc["gained"], [[work, 2]])
        self.assertFalse(m.worked_steps(cases, {(control, 1): rows[control, 1]}))

    def test_disagreement_on_the_equation_does_not_pass(self):
        ok = [1, 1, 1, 1, 1]
        case = next(iter(dataset.select(dataset.load(), "worked", skill=["derivation"]).values()))
        decision = m.decision(
            dict(order="left", left=ok, right=ok, winner="tie", reason="same"),
            dict(order="right", left=ok, right=[1, 1, 1, 0, 1], winner="left", reason="step"))
        result = m.summarize({"x": case}, {("x", 1): decision})
        self.assertEqual(result["working"]["derivation"]["lost"], [["x", 1]])
        self.assertEqual(result["verdicts"]["split"], 1)
        old = m.summarize({"x": dict(case, split="test")}, {("x", 1): decision})
        self.assertNotIn("working", old)

    def test_subsets_counted_once_and_missing_is_unknown(self):
        result = m.measured([receipt(), receipt(100,30)])
        self.assertEqual(result["total"]["sum"], 250)
        self.assertEqual(result["uncached"]["sum"], 40)
        self.assertEqual(result["reasoning"]["sum"], 10)
        self.assertEqual(result["elapsed_ms"]["p95"], 700)
        self.assertIsNone(result["tool_calls"])
        partial = m.measured([receipt(), {}])
        self.assertIsNone(partial["total"])
        self.assertIsNone(partial["uncached"])
        for bad in (receipt(10), receipt(90,1), receipt(90,30,-1), receipt(100,True),
                    {"usage": []}, {"usage": {"prompt_tokens_details": []}},
                    {"usage": {"completion_tokens_details": "unknown"}}):
            with self.assertRaises(ValueError):
                m.counters(bad)

    def test_first_answer_cost_and_sequence_cost(self):
        cases = {"a":{"family":"f","turn":1}, "b":{"family":"f","turn":2}}
        left = {("a",1):receipt(), ("b",1):receipt()}
        right = {("a",1):receipt(100,25), ("b",1):receipt(85,15)}
        costs = m.paired_cost(cases, left, right)
        self.assertIn("first total grew", costs["flags"])
        self.assertEqual(costs["all"]["delta"]["total"]["sum"], -15)
        self.assertEqual(costs["threads"]["right"]["sum"], 225)
        self.assertEqual(costs["threads"]["complete"], 1)
        self.assertEqual(costs["all"]["larger"]["total"], 1)
        right.pop(("a",1))
        with self.assertRaises(ValueError):
            m.paired_cost(cases, left, right)

    def test_followup_coverage_counts_each_generation_separately(self):
        book = {
            "a": dict(family="demo", input={"question": "can I?", "context": "use six"}),
            "b": dict(family="demo", input={"question": "how many?", "context": "use six"}),
            "c": dict(family="demo", input={"question": "can I?", "context": "use five"}),
            "d": dict(family="other", input={"question": "can I?", "context": "use six"}),
            "e": dict(family="demo", input={"question": "yes?", "context": ""}),
            "f": dict(family="demo", input={"question": "no?", "context": ""}),
        }
        yes = dict.fromkeys(review.DIMENSIONS, 1)
        no = dict(yes, answer=0)
        rows = {(key, i): {"left": yes, "right": yes} for key in book for i in (1, 2)}
        rows["b", 1]["left"] = no
        rows["c", 2]["right"] = no
        result = m.matched_groups(book, rows)
        self.assertEqual(result["question"]["n"], 2)
        self.assertEqual(result["question"]["lost"], 1)
        self.assertEqual(result["question"]["gained"], 0)
        self.assertEqual(result["context"]["n"], 2)
        self.assertEqual(result["context"]["gained"], 1)
        self.assertEqual(result["context"]["lost"], 0)
        self.assertEqual(result["context"]["groups"][0]["ids"], ["a", "b"])

    def test_per_question_increases_and_missing_costs_stay_visible(self):
        book = {"a": dict(skill="derive"), "b": dict(skill="derive"), "c": dict(skill="scope")}
        first = {(k, 1): receipt() for k in book}
        second = {("a", 1): receipt(110, 15), ("b", 1): {}, ("c", 1): receipt(105, 35)}
        costs = m.paired_cost(book, first, second)
        self.assertIsNone(costs["all"]["delta"]["input"])
        self.assertEqual(costs["by_skill"]["scope"]["delta"]["output"]["sum"], 15)
        self.assertEqual(costs["by_skill"]["derive"]["n"], 2)
        self.assertEqual([r["id"] for r in costs["increases"]["total"]], ["c", "a"])
        self.assertEqual(costs["increases"]["input"][0],
                         {"id": "a", "repeat": 1, "left": 100, "right": 110, "delta": 10})

    def test_split_is_not_a_tie_or_two_votes(self):
        a = dict(left=[1]*5, right=[1,1,1,0,1], order="left", winner="left", reason="Missing step")
        b = dict(a, order="right", right=[1]*5, winner="tie")
        with self.assertRaises(ValueError):
            m.decision(a,a)
        d = m.decision(a,b)
        s = m.summarize({"x":{"skill":"build","family":"name"}}, {("x",1):d, ("x",2):d})
        self.assertEqual(s["verdicts"]["split"], 2)
        self.assertEqual(s["right"]["all"], 0)
        self.assertEqual(s["right"]["correct"], 2)
        self.assertEqual(len(s["regressions"]), 2)
        self.assertEqual(s["families"]["loss"], 1)
        self.assertEqual(s["changes"]["bridge"], {"gain": 0, "loss": 2})
        self.assertEqual(s["presentation"], {"first": 2, "tie": 2})

    def test_family_sensitivity_weights_the_topic_rather_than_the_repetitions(self):
        yes = dict.fromkeys(review.DIMENSIONS, 1)
        no = dict(yes, answer=0)
        better = dict(left=no, right=yes, winner="right")
        worse = dict(left=yes, right=no, winner="left")
        a = m.family_stability({"a": [better]*25, "b": [worse]})
        self.assertEqual(a["full_pass"], {"mean": 0, "omit_one": [-1, 1], "middle_95": None})
        self.assertEqual(a["draws"], 0)
        one = m.family_stability({"a": [better]})
        self.assertIsNone(one["preference"]["omit_one"])
        groups = {str(i): [better] if i % 2 else [worse] for i in range(10)}
        b = m.family_stability(groups)
        self.assertEqual(b, m.family_stability(dict(reversed(list(groups.items())))))
        self.assertEqual(b["draws"], 4096)
        self.assertEqual(b["full_pass"]["mean"], 0)
        lo, hi = b["full_pass"]["middle_95"]
        self.assertLess(lo, 0)
        self.assertGreater(hi, 0)
        self.assertEqual(b["full_pass"], b["preference"])
        with self.assertRaises(ValueError):
            m.family_stability({})

    def test_matched_controls_never_hide_losses_or_count_missing_keys(self):
        cases = dataset.select(dataset.load(), family=["reconstruct-Fare"])
        a, b = [(k, 1) for k in cases]
        both = {k: cases[k[0]]["probe"]["answers"] for k in (a, b)}
        good_a = {a: both[a], b: [None, None]}
        good_b = {a: [None, None], b: both[b]}
        result = m.reading_changes(cases, dict(left=good_a, right=good_b, source=both, empty=good_b))
        self.assertEqual(result["all"]["losses"], [a])
        self.assertEqual(result["all"]["gains"], [b])
        self.assertEqual(result["source_only"]["losses"], [a])
        self.assertEqual(result["source_only"]["gains"], [])
        self.assertEqual(result["without_help"]["n"], 1)
        self.assertEqual(result["neither"]["n"], 0)
        with self.assertRaises(ValueError):
            m.reading_changes(cases, dict(left=both, right=good_a, empty=good_b))
        with self.assertRaises(ValueError):
            m.reading_changes(cases, dict(left=both, right={a: both[a]}))

    def test_count_both_rules_separately_from_either(self):
        cases = dataset.select(dataset.load(), family=["reconstruct-Fare"])
        replies = {(k,1):c["probe"]["answers"] for k,c in cases.items()}
        self.assertEqual(m.transfer(cases, replies)["both"], 1)
        replies[next(iter(replies))] = [None,"wrong"]
        result = m.transfer(cases, replies)
        self.assertEqual(result["values"], {"correct":2,"missing":1,"wrong":1})
        self.assertEqual((result["whole"], result["both"]), (1,0))

    def test_reader_can_be_right_on_one_rule_without_distinguishing_it(self):
        cases = dataset.select(dataset.load(), family=["reconstruct-Fare"])
        a, b = cases
        x, y = (cases[k]["probe"]["answers"] for k in (a, b))
        replies = {}
        for i, (u, v) in enumerate([(x, y), (x, x), (y, x), ([None, None], [None, None]),
                                     ([0, 0], [0, 0]), ([None, x[1]], x)], 1):
            replies[a, i] = u
            replies[b, i] = v
        result = m.transfer(cases, replies)
        self.assertEqual((result["pairs"], result["both"]), (6, 1))
        self.assertEqual(result["twin_flags"], {"same_complete_output": 2, "matches_other_rule": 3})
        self.assertEqual(m.transfer(cases, {(a, 1): x})["pairs"], 0)

    def test_model_identity_and_incomplete_transport_records(self):
        model = "gpt-6.2-sol"
        listing = {"data":[{"id":model, "owned_by":"chatgpt"}]}
        t.verify_list(listing, model, True)
        with self.assertRaises(ValueError):
            t.verify_list(listing, "other", True)
        with self.assertRaises(ValueError):
            t.verify_list({"data":[{"id":model}]}, model, True)
        for url in ("https://invalid.example/v1", "http://127.0.0.1:80/v1#token", "file:///v1"):
            with self.assertRaises(ValueError):
                t.endpoint(url, True)
        self.assertEqual(t.payload(model, [], "medium", True)["tool_choice"], "none")
        item = {"finish_reason":"stop", "message":{"content":"quoted data"}}
        valid = {"model":model, "choices":[item]}
        self.assertEqual(t.verified(valid, model, 2)["text"], "quoted data")
        for bad in ([], dict(valid, model="other"), dict(valid, choices=[]),
                    dict(valid, choices=[None]), dict(valid, usage=[]),
                    dict(valid, choices=[dict(item, finish_reason="length")]),
                    dict(valid, choices=[dict(item, message={"tool_calls":[{}]})])):
            with self.assertRaises(ValueError):
                t.verified(bad, model, 0)

    def test_explicit_resume_charges_rejections_once_without_grading_them(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "a.work"
            run, model = {"a": 1}, "gpt-6.2-sol"
            journal = t.Journal(path, run, model, False)
            key = dataset.fingerprint([journal.run, "slot", []])
            item = dict(receipt(), model=model, tool_calls=0)
            with self.assertRaises(ValueError):
                journal._record(key, dict(item, text="unparseable"), review.responses)
            self.assertFalse(journal.rows)
            self.assertNotIn("unparseable", path.read_text("utf8"))
            journal = t.Journal(path, run, model, True)
            with self.assertRaises(ValueError):
                journal.counts()
            journal._record(key, dict(item, text="[1, 2]"), review.responses)
            journal = t.Journal(path, run, model, True)
            value, _ = journal.read(None, "slot", [], review.responses)
            self.assertEqual(value, [1, 2])
            self.assertEqual(journal.hits, 1)
            self.assertEqual(journal.counts()["calls"], 2)
            self.assertEqual(journal.counts()["total"]["sum"], 240)
            self.assertEqual(journal.counts()["rejected"]["total"]["sum"], 120)
            self.assertEqual(journal.counts()["rejected"]["calls"], 1)
            rejected = journal.counts()["rejected"]["receipts"]
            self.assertEqual(rejected[0]["key"], key)
            self.assertNotIn("text", rejected[0])

    def test_rejected_receipts_cannot_be_used_as_completions(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "a.work"
            run, model = {"a": 1}, "gpt-6.2-sol"
            t.Journal(path, run, model, False)
            with path.open("a", encoding="utf8") as f:
                f.write(dataset.compact(dict(receipt(), model=model, key="key", rejected=True, text="data")) + "\n")
            with self.assertRaisesRegex(ValueError, "rejection receipt"):
                t.Journal(path, run, model, True)

    def test_checkpoint_rejects_mixed_runs_and_changed_requests(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "a.work"
            t.Journal(path, {"a":1}, "gpt-6.2-sol", False)
            with self.assertRaises(FileExistsError):
                t.Journal(path, {"a":1}, "gpt-6.2-sol", False)
            with self.assertRaises(ValueError):
                t.Journal(path, {"a":2}, "gpt-6.2-sol", True)
            sample = {**receipt(), "key":"extra", "text":"data", "model":"gpt-6.2-sol"}
            with path.open("a", encoding="utf8") as f:
                f.write(json.dumps(sample)+"\n")
            with self.assertRaises(ValueError):
                t.Journal(path, {"a":1}, "other", True)
            with self.assertRaises(ValueError):
                t.Journal(path, {"a":1}, "gpt-6.2-sol", True).counts()
