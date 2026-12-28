"""Checks on the code around the judge. No model is called."""
import hashlib, json, pathlib, sys, unittest
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import gateway as g, rivals as V, score as S
def rows(p):
    with (R / p).open(encoding="utf8") as stream:
        return [json.loads(line) for line in stream]

good = lambda n=3, marks=(): S.verify({"marks": list(marks), "parts": {k: n for k in S.PARTS}}, "Wood is light, so it floats on water.")
M = lambda q, w=2, k="JUMP": {"quote": q, "kind": k, "weight": w, "block": 1}

class Score(unittest.TestCase):
    def test_invented_quote_is_dropped(self):
        r = good(marks=[M("so it floats"), M("stone always sinks")]); self.assertEqual((len(r["marks"]), r["dropped"]), (1, 1))
    def test_quote_survives_spacing_and_punctuation(self): self.assertEqual(len(good(marks=[M("light so  it FLOATS")])["marks"]), 1)
    def test_unknown_kind_is_dropped(self): self.assertEqual(good(marks=[M("so it floats", k="UGLY")])["dropped"], 1)
    def test_range(self):
        self.assertEqual(S.score(good(4), S.PLAIN), 100); self.assertEqual(S.score(good(0, [M("so it floats", 3)]), S.PLAIN), 0)
    def test_marks_cost_points(self): self.assertGreater(S.score(good(3), S.PLAIN), S.score(good(3, [M("so it floats")]), S.PLAIN))
    def test_long_text_pays_less_per_mark(self):
        a, b = good(3, [M("so it floats")]), good(3, [M("so it floats")]); b["words"] = 1200; self.assertGreater(S.score(b, S.PLAIN), S.score(a, S.PLAIN))
    def test_ratings_are_clamped(self): self.assertEqual(good(9)["parts"]["true"], 4)
    def test_missing_part_is_an_error(self):
        with self.assertRaises(Exception): S.verify({"marks": [], "parts": {"true": 3}}, "x")
    def test_fitted_weights_sum_to_one(self): self.assertAlmostEqual(sum(json.loads(S.WFILE.read_text("utf8"))["parts"].values()), 1, places=3)
    def test_preference_only_breaks_ties(self):
        self.assertGreater(S.margin({"a": good(3), "b": good(3), "prefer": 1}, S.PLAIN), 0); self.assertGreater(S.margin({"a": good(4), "b": good(3), "prefer": 0}, S.PLAIN), 0)
    def test_blocks_keep_every_word(self):
        t = "One. " * 300 + "\n\nTwo $x=1$. End."; self.assertEqual("".join(" ".join(S.blocks(t)).split()), "".join(t.split()))

class Order(unittest.TestCase):
    def test_flip_returns_sides_to_their_owner(self):
        seen = {}
        def fake(messages, *a, **k):
            seen["u"] = messages[1]["content"]; return {"A": {"marks": [], "parts": {p: 4 for p in S.PARTS}}, "B": {"marks": [], "parts": {p: 1 for p in S.PARTS}}, "prefer": 1}
        old = S.ask_json; S.ask_json = fake
        try: a, b = S.duel("q", "first text", "second text"), S.duel("q", "first text", "second text", flip=True)
        finally: S.ask_json = old
        self.assertEqual((a["a"]["parts"]["true"], a["prefer"]), (4, 1)); self.assertEqual((b["b"]["parts"]["true"], b["prefer"]), (4, 0)); self.assertLess(seen["u"].index("second text"), seen["u"].index("first text"))

class Json(unittest.TestCase):
    def test_latex_backslashes(self): self.assertEqual(g.parse_json(r'{"a":"\(x\) and \Delta"}')["a"], r"\(x\) and \Delta")
    def test_code_fence(self): self.assertEqual(g.parse_json('```json\n{"a":1}\n```'), {"a": 1})

class Data(unittest.TestCase):
    def test_every_broken_copy_differs(self): self.assertTrue(all(r["text"] != r["original"] for r in rows("data/public/faults_ai.jsonl") if r["harmful"]))
    def test_cases_have_a_trap(self): self.assertTrue(all(c["must"] and c["trap"] for c in rows("data/public/cases.jsonl")))
    def test_core_set_has_60_cases(self): self.assertEqual(sum(c["core"] for c in rows("data/public/cases.jsonl")), 60)
    def test_frozen_files_are_unchanged(self):
        seen = 0
        for f in ("docs/FREEZE.json", "docs/FREEZE2.json"):
            for name, sha in json.loads((R / f).read_text("utf8"))["sha256"].items():
                if (R / name).exists(): seen += 1; self.assertEqual(hashlib.sha256((R / name).read_bytes()).hexdigest(), sha, name)
        self.assertGreaterEqual(seen, 8)

if __name__ == "__main__": unittest.main()
