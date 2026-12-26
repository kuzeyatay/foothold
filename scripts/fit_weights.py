"""Fit the part weights on the tuning votes and pick the cost of a mark on tuning votes and tuning faults. Writes foothold/weights.json."""
import json, pathlib, sys, warnings; warnings.filterwarnings("ignore")
import numpy as np
from scipy.optimize import minimize
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import score as S
P = {p["id"]: p for p in map(json.loads, open(R / "data/public/votes_dev.jsonl", encoding="utf8"))}
A = json.loads((R / "results/votes_dev.pairs.json").read_text("utf8"))["Foothold"]; ids = [i for i in P if i in A]; K = list(S.PARTS)
X = np.array([[(A[i]["a"]["parts"][k] - A[i]["b"]["parts"][k]) / 4 for k in K] for i in ids]); y = np.array([1 if P[i]["winner"] == "a" else -1 for i in ids])
mk = np.array([S.features(A[i]["a"])["m_all"] - S.features(A[i]["b"])["m_all"] for i in ids]); pref = np.array([A[i]["prefer"] - .5 for i in ids])
F = [r for r in map(json.loads, open(R / "data/public/faults.jsonl", encoding="utf8")) if r["split"] == "dev" and r["harmful"]]; fr = json.loads((R / "results/faults_dev.json").read_text("utf8"))["Foothold"]
def fit(X, y, lam=1.0):
    """Logistic fit with weights kept at or above zero and pulled towards equal weights."""
    f = lambda w: np.logaddexp(0, -y * (X @ w)).mean() * 10 + lam * ((w - w.mean()) ** 2).sum() + .02 * w.mean() ** 2
    w = minimize(f, np.ones(len(K)), bounds=[(0, None)] * len(K)).x; return w / w.sum()
acc = lambda s: np.where(s == 0, .5, (s > 0) == (y > 0)).mean()
def caught(W): return np.mean([(lambda d: .5 if d == 0 else d > 0)(S.score(fr[r["base"] + "/original"], W) - S.score(fr[r["base"] + "/" + r["kind"]], W)) for r in F])
rng = np.random.default_rng(1); folds = [rng.integers(0, 10, len(y)) for _ in range(10)]
def cv(lam, c):
    out = []
    for f in folds:
        s = np.zeros(len(y))
        for k in range(10): s[f == k] = 100 * X[f == k] @ fit(X[f != k], y[f != k], lam) - c * mk[f == k]
        out.append(acc(np.where(s == 0, pref / 100, s)))
    return np.mean(out)
best = None
print(len(ids), "pairs; prefer", round(acc(pref), 3), "marks", round(acc(-mk), 3), "equal parts", round(acc(X.mean(1)), 3))
for lam in (.3, 1, 3, 30):
    w = fit(X, y, lam)
    for c in (0, .5, 1, 1.5, 2, 3):
        W = {"parts": dict(zip(K, w)), "mark": c}; v, q = cv(lam, c), caught(W); print(lam, c, "votes", round(v, 3), "faults", round(float(q), 3))
        if best is None or v + q > best[0] + 1e-9: best = (v + q, W, lam, v, q)
print("pure fit", best[2:], {k: round(float(v), 3) for k, v in best[1]["parts"].items()})
# The pure fit gives "true" no weight, because public voters do not reward it. A score that ignores truth is not acceptable,
# so half of the weight is shared equally and marks always cost a point (docs/PROTOCOL.md, change 2).
w = .5 / len(K) + .5 * fit(X, y, .3); w = np.round(w / w.sum(), 4); w[0] += 1 - w.sum()
W = {"parts": {k: round(float(v), 4) for k, v in zip(K, w)}, "mark": 1.0}
S.WFILE.write_text(json.dumps(W, indent=1), "utf8"); full = [S.margin(A[i], W) for i in ids]
print("shipped", W, "tuning votes", round(acc(np.array(full)), 3), "faults", round(float(caught(W)), 3)); print("unfitted control: votes", round(acc(np.array([S.margin(A[i], S.PLAIN) for i in ids])), 3), "faults", caught(S.PLAIN))
