"""Exploratory, decided after seeing all results: Foothold 1 against its rivals over all three fault batches, one reading each."""
import json, pathlib, sys
import numpy as np
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import score as S
L = lambda p: [json.loads(l) for l in open(R / p, encoding="utf8")]; J = lambda p: json.loads((R / p).read_text("utf8")); h = lambda d: .5 if abs(d) < 1e-9 else float(d > 0); rng = np.random.default_rng(3)
new = J("results/faults_v2.json"); N = {"Foothold": "Foothold#1", "MT-Bench (single)": "MT-Bench#1", "MRBench-style": "MRBench-style#1", "Codex five checks": "Codex five checks#1"}
B = [([r for r in L("data/public/faults.jsonl") if r["split"] == "test"], J("results/faults_test.json")), (L("data/public/faults_repeat.jsonl"), J("results/faults_repeat.json")), (L("data/public/faults_v2.jsonl"), {m: new[k] for m, k in N.items()})]
for lab, batches in (("new batch only", B[2:]), ("all three batches", B)):
    H = {m: [] for m in [*N, "Longer wins"]}
    for F, res in batches:
        V = {m: {k: (S.score(r) if m == "Foothold" else r) for k, r in res[m].items()} for m in N}; V["Longer wins"] = {**{r["base"] + "/" + r["kind"]: len(r["text"]) for r in F}, **{r["base"] + "/original": len(r["original"]) for r in F}}
        for b in sorted({r["base"] for r in F}):
            K = [r for r in F if r["base"] == b and r["harmful"] and all(b + "/original" in v and b + "/" + r["kind"] in v for v in V.values())]
            if K: [H[m].append([h(V[m][b + "/original"] - V[m][b + "/" + r["kind"]]) for r in K]) for m in H]
    n = np.array([len(x) for x in H["Foothold"]]); s = {m: np.array([sum(x) for x in X]) for m, X in H.items()}; I = rng.integers(0, len(n), (10000, len(n))); print(f"{lab}: {n.sum()} comparisons, {len(n)} texts")
    for m in H: d = (s["Foothold"] - s[m]); q = d[I].sum(1) / n[I].sum(1); print(f"  {m:20} {s[m].sum()/n.sum():.3f}", "" if m == "Foothold" else f"  Foothold's lead {d.sum()/n.sum():+.3f} [{np.percentile(q,2.5):+.3f}, {np.percentile(q,97.5):+.3f}]")
