"""The one test of Foothold 2. Texts are judged one at a time, base text by base text, so a stopped run still holds whole sets."""
import json, pathlib, random, sys, threading, time
R = pathlib.Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R), str(R / "scripts")]
from foothold import gateway as g, score as S, rivals as V
import guard
F = [json.loads(l) for l in open(R / "data/public/faults_v2.jsonl", encoding="utf8")]; T = {}
for r in F: T[r["base"] + "/original"] = (r["question"], r["original"]); T[r["base"] + "/" + r["kind"]] = (r["question"], r["text"])
M = {"Foothold": (lambda q, t, salt: S.read(q, t, salt=salt), 1), "MRBench-style": (V.mrbench, 2), "MT-Bench": (V.mt_single, 2), "Codex five checks": (V.codex, 2)}
B = sorted({k.split("/")[0] for k in T}); random.Random(5).shuffle(B); jobs = []
for b in B:
    J = [(m, n, k) for k in T if k.startswith(b + "/") for m in M for n in range(1, M[m][1] + 1)]; random.Random(b).shuffle(J); jobs += J
out = R / "results/faults_v2.json"; res = {}; lock = threading.Lock(); guard.start(); t0 = time.time()
def one(j):
    m, n, k = j; r = M[m][0](*T[k], salt=f"v2-{n}")
    with lock:
        res.setdefault(f"{m}#{n}", {})[k] = r; c = sum(map(len, res.values()))
        if c % 100 == 0: print(c, "of", len(jobs), f"{time.time()-t0:.0f}s", flush=True)
    return r
g.pmap(one, jobs, label="Foothold 2 test"); out.write_text(json.dumps(res, ensure_ascii=False), "utf8"); print(g.stats, f"{time.time()-t0:.0f}s\nV2 DONE", flush=True)
