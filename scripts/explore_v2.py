"""Tuning for version 2. Every earlier test (faults, repeat, votes) is tuning data from here on. No model calls."""
import json, pathlib, sys, itertools
import numpy as np
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import score as S
rows = lambda p: [json.loads(l) for l in open(R / p, encoding="utf8")]; J = lambda p: json.loads((R / p).read_text("utf8"))
F = [r for r in rows("data/public/faults.jsonl") if r["split"] == "test"] + rows("data/public/faults_repeat.jsonl"); a, b = J("results/faults_test.json"), J("results/faults_repeat.json")
res = {m: {**a[m], **b[m]} for m in b}; names = list(res)
val = {m: ({k: S.score(v) for k, v in res[m].items()} if m == "Foothold" else res[m]) for m in names}
val["Foothold parts only"] = {k: 100 * np.mean([x / 4 for x in v["parts"].values()]) for k, v in res["Foothold"].items()}
val["Foothold marks only"] = {k: -S.features(v)["m_all"] for k, v in res["Foothold"].items()}
z = {m: (lambda x: {k: (v - np.mean(x)) / np.std(x) for k, v in val[m].items()})(list(val[m].values())) for m in val}
bad = [r for r in F if r["harmful"]]; ok = {r["base"]: r for r in F if not r["harmful"]}; key = lambda r: r["base"] + "/" + r["kind"]; org = lambda r: r["base"] + "/original"
h = lambda d: .5 if abs(d) < 1e-9 else float(d > 0)
def show(n, s): print(f"  {n:58} sound>broken {np.mean([h(s[org(r)] - s[key(r)]) for r in bad]):.3f}   harmless>broken {np.mean([h(s[key(ok[r['base']])] - s[key(r)]) for r in bad]):.3f}")
print(len(bad), "comparisons,", len({r['base'] for r in bad}), "texts"); [show(m, z[m]) for m in val]
for n in (2, 3, 4):
    for c in itertools.combinations(names, n):
        if "Foothold" in c or n == 3: show(" + ".join(c), {k: sum(z[m][k] for m in c) for k in z["Foothold"]})
