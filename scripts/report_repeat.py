"""Test 3 repeated (docs/PROTOCOL.md, change 3), with the frozen analysis code pointed at the new batch.
Also: how often marks would land on changed words by chance."""
import json, pathlib, sys
import numpy as np
R = pathlib.Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R), str(R / "scripts")]
import report
old = report.rows
report.rows = lambda p: old("data/public/faults_repeat.jsonl" if p == "data/public/faults.jsonl" else p)
A = report.faults("repeat"); report.rows = old
import difflib; W = report.words; rng = np.random.default_rng(3)
def chance(F, res):
    hit = []
    for r in F:
        if not r["harmful"] or r["base"] + "/" + r["kind"] not in res: continue
        a, b = W(r["original"]), W(r["text"]); new = np.zeros(len(b), bool)
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op != "equal": new[max(0, j1 - 3):min(len(b), j2 + 3)] = True
        L = [len(W(m["quote"])) for m in res[r["base"] + "/" + r["kind"]]["marks"]]; n = 0
        for _ in range(200): n += any(new[(s := rng.integers(0, max(1, len(b) - l + 1))):s + l].any() for l in L)
        hit.append(n / 200)
    return round(float(np.mean(hit)), 3)
A["located"]["by_chance"] = chance(old("data/public/faults_repeat.jsonl"), report.load("results/faults_repeat.json")["Foothold"])
first = chance([r for r in old("data/public/faults.jsonl") if r["split"] == "test"], report.load("results/faults_test.json")["Foothold"])
print("marks landing on changed words by chance: repeat", A["located"]["by_chance"], "first batch", first); A["first_batch_by_chance"] = first
(R / "results/tables_repeat.json").write_text(json.dumps(A, indent=1), "utf8")
