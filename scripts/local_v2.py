"""Does the version 2 mix lead with the local judge too? Tuning data only, no model calls. Also: how many texts would a fair test need?"""
import json, pathlib, sys
import numpy as np
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import score as S
F = [json.loads(l) for l in open(R / "data/public/faults_repeat.jsonl", encoding="utf8")]; res = json.loads((R / "results/local_pilot.json").read_text("utf8")); rng = np.random.default_rng(6)
val = {m: {k: (S.score(r) if m == "Foothold" else r) for k, r in v.items()} for m, v in res.items()}; z = {m: {k: (x - np.mean(list(v.values()))) / np.std(list(v.values())) for k, x in v.items()} for m, v in val.items()}
mix = lambda *n: {k: sum(z[m][k] for m in n) for k in z[n[0]] if all(k in z[m] for m in n)}
A = {**z, "Foothold 2 (+ MRBench-style)": mix("Foothold", "MRBench-style"), "Foothold + MT-Bench": mix("Foothold", "MT-Bench (single)"), "MT-Bench + MRBench-style": mix("MT-Bench (single)", "MRBench-style")}
keep = [r for r in F if r["harmful"] and all(r["base"] + "/" + k in v for v in A.values() for k in ("original", r["kind"]))]; bases = sorted({r["base"] for r in keep}); h = lambda d: .5 if abs(d) < 1e-9 else float(d > 0)
hit = {m: [np.array([h(v[r["base"] + "/original"] - v[r["base"] + "/" + r["kind"]]) for r in keep if r["base"] == b]) for b in bases] for m, v in A.items()}; idx = rng.integers(0, len(bases), (4000, len(bases)))
stat = lambda X: np.array([np.concatenate([X[i] for i in row]).mean() for row in idx]); print(len(keep), "comparisons,", len(bases), "texts")
for m, X in hit.items():
    d = stat([a - b for a, b in zip(hit["Foothold 2 (+ MRBench-style)"], X)]); m0 = np.concatenate([a - b for a, b in zip(hit["Foothold 2 (+ MRBench-style)"], X)]).mean(); se = d.std()
    need = "-" if m0 <= 0 else int(np.ceil(len(bases) * (2.8 * se / m0) ** 2))
    print(f"  {m:32} {np.concatenate(X).mean():.3f}   mix minus this {m0:+.3f} [{np.percentile(d,2.5):+.3f}, {np.percentile(d,97.5):+.3f}]   new texts needed for a fair chance (80%): {need}")
