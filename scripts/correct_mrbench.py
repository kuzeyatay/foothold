"""Correction, 26 December 2026: two different MRBench dialogues share one ID, so their results were mixed up. Both are left out here."""
import collections, json, pathlib, sys
R = pathlib.Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R), str(R / "scripts")]
import report
P, M, ids = report.margins("data/raw/mrbench_pairs.jsonl"); n = collections.Counter(p["id"] for p in P); keep = [i for i in ids if n[i] == 1]
T = json.loads((R / "results/tables.json").read_text("utf8")); T["mrbench"] = report.compare(report.right(P, M, keep), name="mrbench, corrected"); (R / "results/tables.json").write_text(json.dumps(T, indent=1), "utf8")
