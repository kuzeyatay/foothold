"""Score sound texts and their broken copies one at a time (nobody sees a pair). Usage: run_faults.py dev|test methods budget"""
import json, pathlib, sys, time
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import gateway as g, score as S, rivals as V
split, methods, budget = sys.argv[1], sys.argv[2].split(","), float(sys.argv[3])
F = [r for r in map(json.loads, open(R / ("data/public/faults_repeat.jsonl" if split == "repeat" else "data/public/faults.jsonl"), encoding="utf8")) if r["split"] == split]
T = {}
for r in F: T[r["base"] + "/original"] = (r["question"], r["original"]); T[r["base"] + "/" + r["kind"]] = (r["question"], r["text"])
out = R / f"results/faults_{split}.json"; res = json.loads(out.read_text("utf8")) if out.exists() else {}; t0 = time.time()
for m in methods:
    left = budget - (time.time() - t0)
    if left < 5: print("no time left for", m); break
    f = (lambda q, t: S.read(q, t)) if m == "Foothold" else {**V.SINGLE, **V.FREE}[m]
    res[m] = {**res.get(m, {}), **{k: r for k, r in g.pmap(lambda k: f(*T[k]), list(T), budget=left, label=m) if r is not None}}
    out.write_text(json.dumps(res, ensure_ascii=False), "utf8")
print(g.stats, f"{time.time()-t0:.0f}s")
