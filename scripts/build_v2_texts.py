"""New texts for the one test of Foothold 2 (docs/PROTOCOL.md, change 5): 33 best-voted Reddit answers and 33 AI answers to ELI-Why questions."""
import collections, difflib, json, pathlib, random, re, sys
R = pathlib.Path(__file__).resolve().parent.parent; sys.path[:0] = [str(R), str(R / "scripts")]; sys.stdout.reconfigure(encoding="utf-8")
from foothold import gateway as g
import guard
src = (R / "scripts/build_faults_repeat.py").read_text("utf8"); ns = {}; exec(src[src.index("FAULTS = {"):src.index("AIQ =")], ns); FAULTS, HARMLESS = ns["FAULTS"], ns["HARMLESS"]      # the same instructions as before
WRITER = "gpt-6.2-sol"; rnd = random.Random(20261226); L = lambda p: [json.loads(l) for l in open(R / p, encoding="utf8")]; norm = lambda s: re.sub(r"\W+", " ", re.sub(r"^\s*(\[[^\]]*\]\s*)?(eli5)\s*[:,-]?\s*", "", s.lower())).strip()
used = {norm(r["question"]) for p in ("data/public/faults.jsonl", "data/public/faults_repeat.jsonl", "data/public/votes_dev.jsonl", "data/public/votes_test.jsonl", "data/private/corpus.jsonl", "data/public/cases.jsonl") for r in L(p)}
SKIP = re.compile(r"\b(sex|porn|suicid\w*|rape|nsfw|kill\w*|genital\w*|http)\b|\[removed\]|\[deleted\]", re.I); clean = lambda t: re.sub(r"\n{3,}", "\n\n", t.replace("&gt;", ">").replace("&amp;", "&").replace("&lt;", "<").replace("&#x200B;", "")).strip()
best = {}
for part in ("val", "test"):
    for d in L(f"data/raw/shp_eli5_{part}.json"):
        for t, s in ((d["human_ref_A"], d["score_A"]), (d["human_ref_B"], d["score_B"])):
            if s > best.get(d["post_id"], (0,))[0]: best[d["post_id"]] = (s, clean(d["history"]), clean(t))
human = [{"question": re.sub(r"^\s*(\[[^\]]*\]\s*)?(ELI5|eli5)\s*[:,-]?\s*", "", q)[:500], "text": t, "written_by": "human"} for s, q, t in best.values() if s >= 20 and 110 < len(t.split()) < 330 and norm(q) not in used and norm(q[:500]) not in used and not SKIP.search(q + t)]
human.sort(key=lambda b: b["question"]); rnd.shuffle(human); qs = sorted({d["Question"] for d in L("data/raw/eliwhy_match.jsonl")} - set()); qs = [q for q in qs if norm(q) not in used and not SKIP.search(q)]; rnd.shuffle(qs)
print("available:", len(human), "human texts,", len(qs), "questions"); human = human[:33]; assert len(human) == 33 and len(qs) >= 33
if "dry" in sys.argv: sys.exit()
guard.start()
ai = g.pmap(lambda q: g.ask(f"Explain to a curious first-year student, in connected prose of 170 to 260 words, no headings or lists: {q}", model=WRITER), qs[:33], label="base texts")
base = human + [{"question": q, "text": t, "written_by": "ai"} for q, t in ai if t]; rnd.shuffle(base); kinds = list(FAULTS)
for i, b in enumerate(base): b["id"] = f"n{i:02d}"; b["kinds"] = [kinds[i % 8], kinds[(i + 1 + (i // 8) % 7) % 8]]; b["ok"] = list(HARMLESS)[(i // 2) % 2]
def make(b):
    want = {k: FAULTS[k] for k in b["kinds"]} | {b["ok"]: HARMLESS[b["ok"]]}
    d = g.ask_json(f"""Below is an explanation. Write one edited copy per instruction. Each copy applies only its own instruction to the original; everything else stays word for word. Never mention the edit.
QUESTION: {b['question']}
EXPLANATION:
{b['text']}

INSTRUCTIONS:
{json.dumps(want, indent=1)}

JSON only: one key per instruction name, the value is the full edited text.""", model=WRITER, check=lambda d: [d[k].strip() for k in want])
    return {k: d[k].strip() for k in want}
rows = []
for b, d in g.pmap(make, base, label="broken copies"):
    for k, t in (d or {}).items():
        same = difflib.SequenceMatcher(None, b["text"].split(), t.split(), autojunk=False).ratio()
        if k in FAULTS and b["text"].split() == t.split(): print("dropped, nothing was changed:", b["id"], k); continue
        rows.append({"base": b["id"], "split": "v2", "written_by": b["written_by"], "question": b["question"], "kind": k, "harmful": k in FAULTS, "original": b["text"], "text": t, "kept": round(same, 2)})
(R / "data/public/faults_v2.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf8")
print(len({r["base"] for r in rows}), "texts", collections.Counter(r["kind"] for r in rows), g.stats)
