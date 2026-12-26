"""Recompute the main results from results/item_scores.json: how often each method was right, and Foothold's lead with its 95% range."""
import json, pathlib
import numpy as np
D = json.loads((pathlib.Path(__file__).resolve().parent.parent / "results/item_scores.json").read_text("utf8")); rng = np.random.default_rng(1)
for test, d in D.items():
    texts = sorted(set(d["text"])); at = {t: i for i, t in enumerate(texts)}; where = np.array([at[t] for t in d["text"]]); total = lambda x: np.bincount(where, np.asarray(x, float), len(texts))
    n = total(np.ones(len(where))); draw = rng.integers(0, len(texts), (10000, len(texts))); print(f"\n{test}: {len(where)} comparisons, {len(texts)} texts or questions")
    for m, x in d["right"].items():
        lead = total(np.asarray(d["right"]["Foothold"]) - np.asarray(x)); lo, hi = np.percentile(lead[draw].sum(1) / n[draw].sum(1), [2.5, 97.5])
        print(f"  {m:32} {100 * np.mean(x):4.0f}%" + ("" if m == "Foothold" else f"   Foothold's lead {100 * lead.sum() / n.sum():+5.1f} [{100 * lo:+.1f}, {100 * hi:+.1f}]  " + ("Foothold better" if lo > 1e-9 else "Foothold behind" if hi < -1e-9 else "level")))
