"""Tuning data only, no model calls: the scale of each part of Foothold 2, and how likely each test design is to show a real lead."""
import json, pathlib, sys
import numpy as np
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import score as S
rows = lambda p: [json.loads(l) for l in open(R / p, encoding="utf8")]; J = lambda p: json.loads((R / p).read_text("utf8"))
F = [r for r in rows("data/public/faults.jsonl") if r["split"] == "test"] + rows("data/public/faults_repeat.jsonl"); a, b = J("results/faults_test.json"), J("results/faults_repeat.json"); res = {m: {**a[m], **b[m]} for m in b}
V = {m: {k: (S.score(r) if m == "Foothold" else r) for k, r in v.items()} for m, v in res.items() if m in ("Foothold", "MT-Bench (single)", "MRBench-style", "Codex five checks")}
sd = {m: float(np.std(list(v.values()))) for m, v in V.items()}; print("spread on tuning data", {m: round(x, 4) for m, x in sd.items()})
V["mix"] = {k: V["Foothold"][k] / sd["Foothold"] + V["MRBench-style"][k] / sd["MRBench-style"] for k in V["Foothold"] if k in V["MRBench-style"]}
h = lambda d: .5 if abs(d) < 1e-9 else float(d > 0); bases = sorted({r["base"] for r in F}); rng = np.random.default_rng(1)
D = {m: [[h(V["mix"][b + "/original"] - V["mix"][b + "/" + r["kind"]]) - h(V[m][b + "/original"] - V[m][b + "/" + r["kind"]]) for r in F if r["base"] == b and r["harmful"]] for b in bases] for m in V if m != "mix"}
for nb, nk in ((40, 4), (50, 3), (66, 2), (100, 2)):
    out = {}
    for m, X in D.items():
        for shrink in (1.0, .7):
            w = 0
            for _ in range(500):
                s = np.array([np.mean(rng.choice(X[i], nk, replace=False)) for i in rng.integers(0, len(X), nb)]); s = s - (1 - shrink) * np.mean([np.mean(x) for x in X]); w += s.mean() - 1.96 * s.std(ddof=1) / nb ** .5 > 0
            out[f"{m[:8]} x{shrink}"] = w / 500
    print(f"{nb} texts, {nk} broken copies each:", out)
