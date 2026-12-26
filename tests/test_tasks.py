"""Offline behavioral contracts for the optional task and changed-case modes."""
import io
import json
import pathlib
import tempfile
import unittest
from contextlib import redirect_stdout, redirect_stderr
from unittest.mock import patch

from foothold import __main__ as cli
from foothold import gateway, score, tasks

TEXT = "First pass.\n\nAt t=3 the current is −5 mA."
QUESTION = "What happens at three seconds?"


def reading(**fields):
    return {"task": "explain", "parts": dict.fromkeys(score.PARTS, 4), "marks": [], "checks": [], **fields}


def mark(**fields):
    return {"quote": "the current is −5 mA", "kind": "JUMP", "weight": 2, "block": 2,
            "why": "Where does the value come from?", **fields}


def read(**fields):
    with patch.object(gateway, "ask_json", return_value=reading(**fields)):
        return tasks.read(QUESTION, TEXT)


class TaskTest(unittest.TestCase):
    def test_case_sign_unit_decimal_and_block_are_significant(self):
        marks = [mark(), mark(block=1), mark(quote="the current is 5 mA"),
                 mark(quote="the current is −5 MA"), mark(quote="5 mA"),
                 mark(quote="the current is −5.0 mA"), mark(quote="First", block=True),
                 mark(quote="  "), mark(kind=[]), mark(weight=True), None]
        r = read(marks=marks)
        self.assertEqual(r["dropped"], 10)
        self.assertEqual(r["marks"], [mark()])
        self.assertEqual(r["status"], "review")
        self.assertEqual(read(marks=[mark(quote="current   is −5")])["dropped"], 0)
        self.assertEqual(read(marks=[mark(quote="is −5 m")])["dropped"], 1)

    def test_short_evidence_respects_number_and_unit_boundaries(self):
        for text, fragment in [("−5", "5"), ("10.5", "10"), ("1,500", "1"), ("15", "5"),
                               ("5mA", "5"), ("5mA", "mA"), ("µm", "m"), ("aBC", "BC"), ("", " ")]:
            self.assertFalse(tasks._contains(text, fragment), (text, fragment))
        self.assertTrue(tasks._contains("Over 5mA.", "5mA"))
        self.assertTrue(tasks._contains("at ≥8.", "8"))

    def test_duplicate_and_excess_feedback(self):
        kinds = list(score.KINDS)
        r = read(marks=[mark(kind=k, weight=1) for k in kinds] + [mark(kind=kinds[0], weight=1)])
        self.assertEqual(len(r["marks"]), 5)
        self.assertEqual(r["dropped"], len(kinds) - 4)

    def test_invalid_score_or_task_never_becomes_a_perfect_grade(self):
        for value in (None, True, "3", -1, 5, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                read(parts=dict.fromkeys(score.PARTS, value))
        with self.assertRaises(ValueError):
            read(parts={})
        with self.assertRaises(ValueError):
            read(task="anything")
        with self.assertRaises(ValueError):
            tasks.read(QUESTION, TEXT, task="other")

    def test_an_average_cannot_hide_a_fatal_mistake(self):
        self.assertEqual(read()["status"], "pass")
        for key in ("answers", "true", "fit"):
            bad = read(parts={**dict.fromkeys(score.PARTS, 4), key: 2})
            self.assertEqual(bad["status"], "miss")
            self.assertGreater(bad["score"], 80)
        self.assertEqual(read(marks=[mark(kind="WRONG")])["status"], "miss")
        self.assertEqual(read(marks=[mark(weight=3)])["status"], "miss")

    def test_uncertain_readings_are_flagged_even_with_high_averages(self):
        self.assertEqual(read(marks=[mark(weight=2)])["status"], "review")
        self.assertEqual(read(parts={**dict.fromkeys(score.PARTS, 4), "shown": 1})["status"], "review")
        self.assertEqual(read(parts={**dict.fromkeys(score.PARTS, 4), "fit": 3})["status"], "pass")

    def test_checks_require_evidence_and_at_most_one_result_per_id(self):
        req = ["Give a current"]
        valid = dict(id=1, result="met", block=2, quote="−5 mA", why="Value given")
        for bad in ([], [valid, valid], [{**valid, "id": True}], [{**valid, "result": "yes"}],
                    [{**valid, "quote": "+5 mA"}], [{**valid, "block": 1}]):
            with patch.object(gateway, "ask_json", return_value=reading(checks=bad)):
                with self.assertRaises(ValueError):
                    tasks.read(QUESTION, TEXT, requirements=req)
        for result, status in [("partial", "miss"), ("missed", "miss"), ("met", "pass")]:
            checks = [{**valid, "result": result}]
            with patch.object(gateway, "ask_json", return_value=reading(checks=checks)):
                self.assertEqual(tasks.read(QUESTION, TEXT, requirements=req)["status"], status)

    def test_exact_outputs_are_local_and_ignore_only_a_final_line_ending(self):
        alternatives = ["1\t3\n2\t4\n", "hidden key"]
        with patch.object(gateway, "ask_json", return_value=reading()) as mock:
            r = tasks.read(QUESTION, "1\t3\r\n2\t4", exact=alternatives)
            self.assertTrue(r["exact"])
            self.assertEqual(r["status"], "pass")
            for other in ["1 3\n2 4", "1\t3\n2\t4\n\n", "1\t3\n2\t4 ", "Hidden key"]:
                r = tasks.read(QUESTION, other, exact=alternatives)
                self.assertFalse(r["exact"])
                self.assertEqual(r["score"], 100)
                self.assertEqual(r["status"], "miss")
            self.assertNotIn("hidden key", str(mock.call_args_list))

    def test_observations_are_numbered_context_is_separate(self):
        obs = "The peak is at 8 seconds"
        checks = [dict(id=1, result="met", block=3, quote=obs, why="Marked")]
        with patch.object(gateway, "ask_json", return_value=reading(checks=checks)) as mock:
            r = tasks.read(QUESTION, TEXT, observations=obs, context="Previous turn", requirements=["Peak"])
        self.assertEqual(r["status"], "pass")
        data = json.loads(mock.call_args.args[0][1]["content"])
        self.assertEqual(data["blocks"][2], {"block": 3, "source": "observation", "text": obs})
        self.assertEqual(data["context"], "Previous turn")

    def test_gateway_can_retry_malformed_output(self):
        with patch.object(gateway, "ask", side_effect=[json.dumps(reading(parts={})), json.dumps(reading())]) as mock:
            self.assertEqual(tasks.read(QUESTION, TEXT)["status"], "pass")
        self.assertEqual(mock.call_count, 2)


class ChangedCase(unittest.TestCase):
    def test_key_is_local_and_exact_result_and_quote_are_both_required(self):
        valid = dict(answer="−10 mA", block=2, quote="−5 mA")
        for fields, expected in [({}, True), ({"block": 1}, False), ({"quote": "5 mA"}, False),
                                 ({"answer": "−10 MA"}, False), ({"answer": "10 mA"}, False),
                                 ({"answer": None, "quote": "", "block": 0}, False)]:
            with patch.object(gateway, "ask_json", return_value={**valid, **fields}) as mock:
                result = tasks.probe(TEXT, "Double the current.", ["−10 mA", "hidden-key"])
                self.assertEqual(result["passed"], expected)
                self.assertNotIn("hidden-key", str(mock.call_args.args))
                self.assertNotIn("−10 mA", str(mock.call_args.args))
        for invalid in ([], "−10 mA", [""]):
            with self.assertRaises(ValueError):
                tasks.probe(TEXT, "Double it", invalid)


    def test_lucky_guess_cannot_supply_a_missing_threshold(self):
        result = {"answer": "up", "block": 1, "quote": "At 18 it goes up."}
        with patch.object(gateway, "ask_json", return_value=result) as mock:
            miss = tasks.probe(result["quote"], "What happens?", ["up"], evidence=["8"])
            self.assertTrue(miss["matched"] and miss["anchored"])
            self.assertFalse(miss["passed"])
            self.assertNotIn("evidence", mock.call_args.args[0][1]["content"])
            self.assertTrue(tasks.probe(result["quote"], "What happens?", ["up"], evidence=["18"])["passed"])


class Cli(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = pathlib.Path(folder.name) / "answer.md"
        self.file.write_text(TEXT, "utf-8")
        self.argv = [QUESTION, str(self.file), "--reads", "1"]

    def test_original_cli_still_uses_the_original_protocol(self):
        out = io.StringIO()
        with patch.object(score, "read", return_value={**reading(), "words": 9, "dropped": 0}) as mock:
            with redirect_stdout(out):
                cli.main(self.argv)
        self.assertIn("Foothold 100 of 100", out.getvalue())
        mock.assert_called_once_with(QUESTION, TEXT, context="", reader=score.READER, salt="read0")

    def test_json_and_probe_have_separate_inputs_and_results(self):
        out = io.StringIO()
        replies = [reading(), {"answer": "20", "block": 2, "quote": "−5 mA"}]
        with patch.object(gateway, "ask_json", side_effect=replies) as mock, redirect_stdout(out):
            cli.main(self.argv + ["--task", "auto", "--json", "--context", str(self.file),
                                 "--probe", "Changed version", "--accept", "20"])
        report = json.loads(out.getvalue())
        self.assertEqual(report["readings"][0]["status"], "pass")
        self.assertTrue(report["probe"]["passed"])
        self.assertNotIn("Changed version", str(mock.call_args_list[0].args))
        self.assertNotIn(QUESTION, str(mock.call_args_list[1].args))

    def test_exact_file_can_veto_a_high_score(self):
        output = self.file.with_name("expected.tsv")
        output.write_text("3\t4", "utf8")
        out = io.StringIO()
        with patch.object(gateway, "ask_json", return_value=reading()), redirect_stdout(out):
            cli.main(self.argv + ["--task", "auto", "--exact-file", str(output), "--json"])
        report = json.loads(out.getvalue())
        self.assertEqual(report["readings"][0]["status"], "miss")
        self.assertFalse(report["readings"][0]["exact"])

    def test_invalid_options_fail_before_reading(self):
        for args in (["--reads", "0"], ["--require", "a"], ["--task", "auto", "--probe", "x"],
                     ["--exact-file", "file"], ["--task", "auto", "--require", " "]):
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                cli.parse(self.argv + args)
