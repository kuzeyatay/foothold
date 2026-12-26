"""Pairwise run: one call per pair per method. Position is fixed by the pair id, so it is balanced and repeatable."""
import hashlib, json, pathlib, sys, time
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import gateway as g, score as S, rivals as V
path, methods = sys.argv[1], sys.argv[2].split(","); budget = float(sys.argv[3]); limit = int(sys.argv[4]) if len(sys.argv) > 4 else None; salt = sys.argv[5] if len(sys.argv) > 5 else ""
pairs = [json.loads(l) for l in open(R / path, encoding="utf8")]
if limit:  # first `limit` of each source; the files are already in random order
    n = {}; keep = []
    for p in pairs:
        n[p["set"]] = n.get(p["set"], 0) + 1
        if n[p["set"]] <= limit: keep.append(p)
    pairs = keep
out = R / ("results/private" if "private" in path else "results") / (pathlib.Path(path).stem + ".pairs" + (f".{salt}" if salt else "") + ".json")
out.parent.mkdir(exist_ok=True, parents=True); res = json.loads(out.read_text("utf8")) if out.exists() else {}
t0 = time.time(); flip = lambda p: int(hashlib.sha256(p["id"].encode()).hexdigest(), 16) % 2 == 1
for m in methods:
    left = budget - (time.time() - t0)
    if left < 5: print("no time left for", m); break
    def fn(p):
        if m == "Foothold": return S.duel(p["question"], p["a"], p["b"], salt=salt, flip=flip(p))
        f = V.PAIR[m]; return 1 - f(p["question"], p["b"], p["a"], salt) if flip(p) else f(p["question"], p["a"], p["b"], salt)
    d = {p["id"]: r for p, r in g.pmap(fn, pairs, budget=left, label=m) if r is not None}
    res[m] = {**res.get(m, {}), **d}; out.write_text(json.dumps(res, ensure_ascii=False), "utf8")
print(g.stats, f"{time.time()-t0:.0f}s")
