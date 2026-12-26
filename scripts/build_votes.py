"""Pairs of explanations that real people chose between. No model output labels anything here."""
import json, pathlib, random, re, hashlib
import pandas as pd
R = pathlib.Path(__file__).resolve().parent.parent
raw = R / "data/raw"; rnd = random.Random(20261225)
WHY = re.compile(r"\b(explain|why (is|are|do|does|did|can|can't|would|was|were)|how (do|does|did|is|are|can) (?!i\b|you\b|we\b)|what (is|are) the (difference|reason|cause)|what causes|what does .* mean|eli5|help me understand|teach me)\b", re.I)
SKIP = re.compile(r"```|\bcode\b|python|javascript|sql|script|write (a|an|me)|poem|story|essay|email|translate|prove that|list of|recipe|nsfw|sex", re.I)
clean = lambda t: re.sub(r"\n{3,}", "\n\n", t.replace("&gt;", ">").replace("&amp;", "&").replace("&lt;", "<")).strip()


def shp(split):
    rows = []
    for part in ("eli5", "sci"):
        by = {}
        for l in open(raw / f"shp_{part}_{split}.json", encoding="utf8"):
            d = json.loads(l)
            a, b = clean(d["human_ref_A"]), clean(d["human_ref_B"])
            if d["score_ratio"] < 3 or min(len(a), len(b)) < 250 or max(len(a), len(b)) > 4500: continue
            if min(d["score_A"], d["score_B"]) < 2: continue
            by.setdefault(d["post_id"], []).append((d, a, b))
        for pid, L in by.items():
            d, a, b = max(L, key=lambda x: x[0]["score_ratio"])
            q = re.sub(r"^\s*(\[[^\]]*\]\s*)?(ELI5|eli5)\s*[:,-]?\s*", "", clean(d["history"]))[:900]
            rows.append({"id": f"shp-{part}-{pid}", "set": "reddit", "question": q, "a": a, "b": b, "winner": "a" if d["labels"] == 1 else "b"})
    rnd.shuffle(rows); return rows


def arena():
    df = pd.read_parquet(raw / "arena0.parquet"); print("arena columns", list(df.columns))
    rows = []
    def text(m):
        c = m["content"]
        return c if isinstance(c, str) else "\n".join(x.get("text") or "" for x in c if x.get("type") == "text")
    for r in df.itertuples():
        if r.language not in ("en", "English") or r.winner not in ("model_a", "model_b"): continue
        A, B = list(r.conversation_a), list(r.conversation_b)
        if len(A) != 2 or len(B) != 2 or getattr(r, "is_code", False): continue
        q, a, b = text(A[0]).strip(), clean(text(A[1])), clean(text(B[1]))
        if not (15 < len(q) < 500) or not WHY.search(q) or SKIP.search(q): continue
        if min(len(a), len(b)) < 250 or max(len(a), len(b)) > 5000: continue
        rows.append({"id": "arena-" + hashlib.sha256(str(r.id).encode()).hexdigest()[:10], "set": "arena", "question": q, "a": a, "b": b, "winner": r.winner[-1]})
    rnd.shuffle(rows); return rows

ar, dv, te = arena(), shp("val"), shp("test")
print("available", len(ar), "arena,", len(dv), "reddit dev,", len(te), "reddit test")
seen, uniq = set(), []
for x in ar:
    if x["question"].lower() in seen: continue
    seen.add(x["question"].lower()); uniq.append(x)
nt = min(200, len(uniq) * 2 // 3)
test = uniq[:nt] + te[:200]; dev = uniq[nt:nt + 90] + dv[:90]
for n, L in (("votes_test", test), ("votes_dev", dev)):
    p = R / f"data/public/{n}.jsonl"; p.write_text("".join(json.dumps(x, ensure_ascii=False) + "\n" for x in L), "utf8")
    longer = sum((len(x["a"]) > len(x["b"])) == (x["winner"] == "a") for x in L) / len(L)
    print(n, len(L), {s: sum(x["set"] == s for x in L) for s in ("arena", "reddit")}, "longer answer won", round(longer, 3), "sha", hashlib.sha256(p.read_bytes()).hexdigest()[:16])
