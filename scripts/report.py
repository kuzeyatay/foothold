"""Turns raw results into the comparison tables. Written before any test text was judged."""
import json, pathlib, re, sys
import numpy as np
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import score as S, rivals as V
rows = lambda p: [json.loads(l) for l in open(R / p, encoding="utf8")]
load = lambda p: json.loads((R / p).read_text("utf8")) if (R / p).exists() else {}
ORDER = ["Foothold", "Foothold, unfitted", *V.PAIR, "MathTutorBench reward model", "Reading grade (lower wins)", "Longer wins"]
rng = np.random.default_rng(20261225)

def margins(path, limit=None):
    """{method: {pair id: how far the method puts a above b}}, only for pairs every prompted method finished."""
    P = rows(path); stem = pathlib.Path(path).stem; priv = "private" in path
    if limit:
        n, k = {}, []
        for p in P:
            n[p["set"]] = n.get(p["set"], 0) + 1
            if n[p["set"]] <= limit: k.append(p)
        P = k
    res = load(f"results/{'private/' if priv else ''}{stem}.pairs.json"); mt = load(f"results/{'private/' if priv else ''}{stem}.mathtutor.json"); M = {}
    if "Foothold" in res:
        M["Foothold"] = {i: S.margin(d) for i, d in res["Foothold"].items()}; M["Foothold, unfitted"] = {i: S.margin(d, S.PLAIN) for i, d in res["Foothold"].items()}
    for m in V.PAIR:
        if m in res: M[m] = {i: v - .5 for i, v in res[m].items()}
    mt = mt.get("MathTutorBench reward model", mt); one = lambda v: v["a"] - v["b"] if isinstance(v, dict) else v
    if mt: M["MathTutorBench reward model"] = {i: one(v) for i, v in mt.items()}
    for m, f in V.FREE.items(): M[m] = {p["id"]: f(p["question"], p["a"]) - f(p["question"], p["b"]) for p in P}
    ids = [p["id"] for p in P if all(p["id"] in M[m] for m in M)]
    return P, M, ids

def right(P, M, ids):
    W = {p["id"]: 1 if p["winner"] == "a" else -1 for p in P}
    return {m: np.array([.5 if M[m][i] == 0 else float(np.sign(M[m][i]) == W[i]) for i in ids]) for m in M}

def compare(H, cluster=None, name=""):
    """Share right for each method, and Foothold minus it with a 95% paired bootstrap interval (resampling clusters if given)."""
    n = len(next(iter(H.values()))); c = np.arange(n) if cluster is None else np.unique(cluster, return_inverse=True)[1]; k = c.max() + 1
    size = np.bincount(c, minlength=k); draw = rng.integers(0, k, (10000, k)); out = {}
    tot = size[draw].sum(1)
    for m in [m for m in ORDER if m in H]:
        d = np.bincount(c, H["Foothold"] - H[m], minlength=k)[draw].sum(1) / tot; own = np.bincount(c, H[m], minlength=k)[draw].sum(1) / tot
        lo, hi = np.percentile(d, [2.5, 97.5]); word = "" if m.startswith("Foothold") else "Foothold better" if lo > 0 else "Foothold behind" if hi < 0 else "level"
        out[m] = {"share": round(float(H[m].mean()), 3), "range": [round(float(x), 3) for x in np.percentile(own, [2.5, 97.5])], "foothold_minus": round(float((H["Foothold"] - H[m]).mean()), 3), "interval": [round(float(lo), 3), round(float(hi), 3)], "verdict": word}
    print(f"\n{name}  (n={n}, groups={k})")
    for m, r in out.items(): print(f"  {m:30} {r['share']:.3f}  [{r['range'][0]:.3f}, {r['range'][1]:.3f}]   diff {r['foothold_minus']:+.3f} [{r['interval'][0]:+.3f}, {r['interval'][1]:+.3f}]  {r['verdict']}")
    return {"n": n, "groups": int(k), "methods": out}

def words(s): return re.findall(r"\w+", s.lower())

def faults(split="test"):
    F = [r for r in rows("data/public/faults.jsonl") if r["split"] == split]; res = load(f"results/faults_{split}.json"); mt = load(f"results/faults_{split}.mathtutor.json"); M = {}
    if "Foothold" not in res: return None
    M["Foothold"] = {k: S.score(v) for k, v in res["Foothold"].items()}; M["Foothold, unfitted"] = {k: S.score(v, S.PLAIN) for k, v in res["Foothold"].items()}
    names = {"MT-Bench (single)": "MT-Bench"}
    for m, r in res.items():
        if m != "Foothold": M[names.get(m, m)] = r
    if mt: M["MathTutorBench reward model"] = mt
    for m, f in V.FREE.items(): M[m] = {k: f("", t) for r in F for k, t in ((r["base"] + "/original", r["original"]), (r["base"] + "/" + r["kind"], r["text"]))}
    key = lambda r: r["base"] + "/" + r["kind"]; org = lambda r: r["base"] + "/original"
    F = [r for r in F if all(key(r) in M[m] and org(r) in M[m] for m in M)]; bad = [r for r in F if r["harmful"]]; ok = [r for r in F if not r["harmful"]]
    hit = lambda m, r: (lambda d: .5 if d == 0 else float(d > 0))(M[m][org(r)] - M[m][key(r)])
    out = {"caught": compare({m: np.array([hit(m, r) for r in bad]) for m in M}, np.array([r["base"] for r in bad]), f"Planted faults, {split}: sound copy scores above the broken one")}
    # broken vs harmlessly edited copy of the same text: rules out "any edit lowers the score"
    H = {b["base"]: b for b in ok}; two = [r for r in bad if r["base"] in H]
    vs = lambda m, r: (lambda d: .5 if d == 0 else float(d > 0))(M[m][key(H[r["base"]])] - M[m][key(r)])
    out["vs_harmless"] = compare({m: np.array([vs(m, r) for r in two]) for m in M}, np.array([r["base"] for r in two]), f"Planted faults, {split}: harmlessly edited copy scores above the broken one")
    kinds = sorted({r["kind"] for r in bad}); out["by_kind"] = {k: {m: round(float(np.mean([hit(m, r) for r in bad if r["kind"] == k])), 2) for m in M} for k in kinds}
    print("  by kind (Foothold):", {k: v["Foothold"] for k, v in out["by_kind"].items()})
    drop = lambda m, L: float(np.mean([M[m][org(r)] - M[m][key(r)] for r in L])); out["drop"] = {"broken": round(drop("Foothold", bad), 1), "harmless": round(drop("Foothold", ok), 1)}
    print("  Foothold points lost: broken", out["drop"]["broken"], "harmless", out["drop"]["harmless"])
    # does a mark land on words that differ from the original?
    import difflib
    loc = []
    for r in bad:
        a, b = words(r["original"]), words(r["text"]); new = set()
        for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
            if op != "equal": new |= set(range(max(0, j1 - 3), min(len(b), j2 + 3)))
        def on(q):
            q = words(q); return any(b[i:i + len(q)] == q and new & set(range(i, i + len(q))) for i in range(len(b) - len(q) + 1))
        marks = res["Foothold"][key(r)]["marks"]; loc.append((bool(marks), any(on(m["quote"]) for m in marks), len(new) / max(1, len(b))))
    out["located"] = {"any_mark": round(float(np.mean([x[0] for x in loc])), 3), "mark_on_changed_words": round(float(np.mean([x[1] for x in loc])), 3), "changed_share_of_text": round(float(np.mean([x[2] for x in loc])), 3)}
    print("  located:", out["located"]); return out

if __name__ == "__main__":
    A = {}
    for name, path, lim in (("votes", "data/public/votes_test.jsonl", 100), ("owner", "data/private/owner_picks.jsonl", None), ("mrbench", "data/raw/mrbench_pairs.jsonl", None)):
        P, M, ids = margins(path, lim)
        if "Foothold" not in M or len(M) < 5 or not ids: continue
        A[name] = compare(right(P, M, ids), name=name)
        if name == "votes":
            Q = {p["id"]: p for p in P}; near = [i for i in ids if abs(np.log(len(Q[i]["a"]) / len(Q[i]["b"]))) < .35]; A["votes_similar_length"] = compare(right(P, M, near), name="votes, similar length only")
            for s in sorted({p["set"] for p in P}): A["votes_" + s] = compare(right(P, M, [i for i in ids if Q[i]["set"] == s]), name="votes, " + s)
    f = faults("test")
    if f: A["faults"] = f
    (R / "results/tables.json").write_text(json.dumps(A, indent=1), "utf8")
