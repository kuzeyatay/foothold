"""Analysis of the one test of Foothold 2, written and frozen before the texts existed. `report_v2.py rehearse` runs it on old data."""
import json, pathlib, sys
import numpy as np
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import rivals as V, score as S, v2
reh = "rehearse" in sys.argv; rows = [json.loads(l) for l in open(R / f"data/public/faults_{'repeat' if reh else 'v2'}.jsonl", encoding="utf8")]; res = json.loads((R / f"results/faults_{'repeat' if reh else 'v2'}.json").read_text("utf8"))
if reh: res = {"Foothold#1": res["Foothold"], **{f"{n}#{i}": res[o] for n, o in (("MRBench-style", "MRBench-style"), ("MT-Bench", "MT-Bench (single)"), ("Codex five checks", "Codex five checks")) for i in (1, 2)}}
f = {k: S.score(r) for k, r in res["Foothold#1"].items()}; two = lambda m: {k: (res[m + "#1"][k] + res[m + "#2"][k]) / 2 for k in res[m + "#1"] if k in res[m + "#2"]}
T = {}
for r in rows: T[r["base"] + "/original"] = (r["question"], r["original"]); T[r["base"] + "/" + r["kind"]] = (r["question"], r["text"])
m1, t1 = res["MRBench-style#1"], res["MT-Bench#1"]
A = {"Foothold 2": {k: v2.combine(f[k], m1[k]) for k in f if k in m1}, "MT-Bench, 2 readings": two("MT-Bench"), "MRBench-style, 2 readings": two("MRBench-style"), "Codex five checks, 2 readings": two("Codex five checks"),
     "Longer wins": {k: float(len(t)) for k, (q, t) in T.items()}, "Reading grade (lower wins)": {k: -V.fkgl(t) for k, (q, t) in T.items()},
     "control: MT-Bench + MRBench-style": {k: t1[k] / v2.SPREAD["MT-Bench"] + m1[k] / v2.SPREAD["MRBench-style"] for k in t1 if k in m1}, "control: Foothold, 1 reading": f}
RIVALS = list(A)[1:6]; h = lambda d: .5 if abs(d) < 1e-9 else float(d > 0); have = lambda *k: all(x in v for v in A.values() for x in k); ok = {r["base"]: r["base"] + "/" + r["kind"] for r in rows if not r["harmful"]}
rng = np.random.default_rng(20261226); tab = {}
for name, ref in (("sound above broken (the deciding measure)", lambda r: r["base"] + "/original"), ("harmless edit above broken", lambda r: ok.get(r["base"], ""))):
    K = [r for r in rows if r["harmful"] and have(ref(r), r["base"] + "/" + r["kind"])]; B = sorted({r["base"] for r in K}); H = {m: [[h(v[ref(r)] - v[r["base"] + "/" + r["kind"]]) for r in K if r["base"] == b] for b in B] for m, v in A.items()}
    n = np.array([len(x) for x in H["Foothold 2"]]); s = {m: np.array([sum(x) for x in X]) for m, X in H.items()}; I = rng.integers(0, len(B), (10000, len(B))); dr = lambda x: x[I].sum(1) / n[I].sum(1); ci = lambda d: [round(float(np.percentile(d, p)), 3) for p in (2.5, 97.5)]
    print(f"\n{name}: {len(K)} comparisons, {len(B)} texts"); tab[name] = {"n": len(K), "texts": len(B), "methods": {}}
    for m in A:
        d = s["Foothold 2"] - s[m]; e = {"right": round(float(s[m].sum() / n.sum()), 3), "ci": ci(dr(s[m]))}
        if m != "Foothold 2": lo, hi = ci(dr(d)); e |= {"lead": round(float(d.sum() / n.sum()), 3), "lead_ci": [lo, hi], "verdict": "Foothold 2 better" if lo > 0 else "Foothold 2 behind" if hi < 0 else "level"}
        tab[name]["methods"][m] = e; print(f"  {m:36} {e['right']:.3f} {e['ci']}", f"  lead {e['lead']:+.3f} {e['lead_ci']} {e['verdict']}" if "lead" in e else "")
    if name.startswith("sound"):
        for lab, key in (("by fault", "kind"), ("by writer", "written_by")): print("  ", lab, {x: (round(float(np.mean([h(A['Foothold 2'][ref(r)] - A['Foothold 2'][r['base'] + '/' + r['kind']]) for r in K if r[key] == x])), 2), sum(r[key] == x for r in K)) for x in sorted({r[key] for r in K})})
D = tab["sound above broken (the deciding measure)"]["methods"]; won = [m for m in RIVALS if D[m]["verdict"] == "Foothold 2 better"]; print("\nbetter than", len(won), "of", len(RIVALS), "rivals:", won); print("CLAIM ALLOWED:" if len(won) == len(RIVALS) else "CLAIM NOT ALLOWED:", "best of the tested methods at noticing planted faults")
if not reh: (R / "results/tables_v2.json").write_text(json.dumps(tab, indent=1), "utf8")
