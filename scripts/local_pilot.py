"""Can a small local model act as judge? Runs the prompted methods on the old repeat faults. Usage: local_pilot.py budget_seconds"""
import json, os, pathlib, sys, time
os.environ["FOOTHOLD_JUDGE"] = "qwen3.5-4b"
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); sys.stdout.reconfigure(encoding="utf-8")
from foothold import gateway as g, score as S, rivals as V
import numpy as np
import hashlib, urllib.request
def ask(messages, model=None, effort=None, salt="", timeout=120):
    """Same cache as the gateway, but with a length limit: a small model sometimes repeats itself without end."""
    if isinstance(messages, str): messages = [{"role": "user", "content": messages}]
    body = {"model": "qwen3.5-4b", "messages": messages, "max_tokens": 1000, "temperature": 0.3}; k = g._key(body, salt); f = g.CACHE / k[:2] / (k + ".json")
    if f.exists(): g.stats["cached"] += 1; return json.loads(f.read_text("utf8"))["text"]
    t = time.time(); d = json.load(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8081/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=timeout))
    text = (d["choices"][0]["message"].get("content") or "").strip()
    if not text: raise ValueError("empty reply")
    u = d["usage"]; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(json.dumps({"text": text, "model": "qwen3.5-4b", "usage": u, "seconds": round(time.time() - t, 2)}, ensure_ascii=False), "utf8")
    g.stats["calls"] += 1; g.stats["input"] += u["prompt_tokens"]; g.stats["output"] += u["completion_tokens"]; return text
g.ask = V.ask = S.ask = ask
F = [json.loads(l) for l in open(R / "data/public/faults_repeat.jsonl", encoding="utf8")]; T = {}
for r in F: T[r["base"] + "/original"] = (r["question"], r["original"]); T[r["base"] + "/" + r["kind"]] = (r["question"], r["text"])
M = {"MT-Bench (single)": V.mt_single, "MRBench-style": V.mrbench, "Codex five checks": V.codex, "Foothold": lambda q, t: S.read(q, t)}
out = R / "results/local_pilot.json"; res = json.loads(out.read_text("utf8")) if out.exists() else {}; t0 = time.time()
for m, f in M.items():
    left = float(sys.argv[1]) - (time.time() - t0)
    if left < 5: print("no time left for", m); break
    res[m] = {k: r for k, r in g.pmap(lambda k: f(*T[k]), list(T), workers=1, budget=left, label=m) if r is not None}; out.write_text(json.dumps(res, ensure_ascii=False), "utf8")
print(g.stats, f"{time.time()-t0:.0f}s"); rng = np.random.default_rng(4)
for m in res:
    v = {k: S.score(r) if m == "Foothold" else r for k, r in res[m].items()}; by = {}
    for r in F:
        a, b = v.get(r["base"] + "/original"), v.get(r["base"] + "/" + r["kind"])
        if r["harmful"] and a is not None and b is not None: by.setdefault(r["base"], []).append(.5 if a == b else float(a > b))
    X = list(by.values())
    if len(X) < 5: print(m, "too few"); continue
    d = [np.mean(np.concatenate([X[i] for i in rng.integers(0, len(X), len(X))])) for _ in range(10000)]
    print(f"{m:20} sound>broken {np.mean(np.concatenate(X)):.3f} [{np.percentile(d,2.5):.3f}, {np.percentile(d,97.5):.3f}]  n={sum(map(len,X))}, texts {len(X)}, missing {len(T)-len(v)}, different values {len(set(v.values()))}")
print("PILOT DONE")
