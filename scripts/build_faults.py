"""Take sound explanations and break each in known ways. The writer is not the judge.
Every fault traces to something the owner complained about or to the research in docs/RELATED.md."""
import difflib, json, pathlib, random, sys
R = pathlib.Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from foothold import gateway as g
WRITER = "gpt-6.2-sol"
FAULTS = {
 "missing_step": "Remove the one link the explanation depends on most (a sentence or clause), so the next claim no longer follows. Join the rest smoothly so nothing looks cut.",
 "undefined_term": "Replace the plain wording of one or two key ideas with the specialist terms or symbols for them, and use those terms from then on without saying what they mean.",
 "wrong_fact": "Change one cause, direction, number or sign so that a central claim becomes false. Keep the tone just as confident.",
 "lost_reference": "Replace the names of two or three important things with 'it', 'this', 'they' or 'the former' where a reader can no longer tell which thing is meant.",
 "no_motive": "Remove every reason why the key step, choice or behaviour happens, so that things are simply stated to happen.",
 "swapped_example": "Halfway through, switch to a different example or comparison without saying how it maps to the first one or to the real thing.",
 "scrambled": "Reorder the sentences so conclusions and later ideas come before what they rest on. Keep every sentence's content.",
 "padding": "Add roughly 40 percent more words that carry nothing: denials of things nobody suggested, repeated points, slogans, throat-clearing. Remove nothing.",
}
HARMLESS = {
 "reworded": "Reword most sentences with equally simple words. Keep every idea, the order, the examples, the length and the clarity the same.",
 "reformatted": "Change only the layout: different paragraph breaks, a heading or two, some bold. Keep every word of the sentences.",
}
AIQ = ["Why does a heavy ship float while a small stone sinks?", "Why do bond prices fall when interest rates rise?", "Why does the moon always show us the same side?",
 "How does a cache make a computer faster?", "Why does a capacitor block steady current but pass a changing one?", "How do vaccines protect people who never got the disease?",
 "Why do we need recursion to have a base case?", "Why does adding more features make nearest neighbours less useful?", "Why do prices rise when a central bank creates too much money?",
 "How does a refrigerator move heat from cold to hot?"]
rnd = random.Random(7)
web = [d for d in map(json.loads, open(R / "data/raw/eliwhy_web.jsonl", encoding="utf8")) if 110 < len(d["Explanation"].split()) < 330]
rnd.shuffle(web); seen, base = set(), []
for d in web:
    if d["Question"] not in seen and len(base) < 10: seen.add(d["Question"]); base.append({"question": d["Question"], "text": d["Explanation"].strip(), "written_by": "human"})
ai = g.pmap(lambda q: g.ask(f"Explain to a curious first-year student, in connected prose of 170 to 260 words, no headings or lists: {q}", model=WRITER), AIQ, label="base texts")
base += [{"question": q, "text": t, "written_by": "ai"} for q, t in ai if t]
rnd.shuffle(base); kinds = list(FAULTS); jobs = []
for i, b in enumerate(base):
    b["id"] = f"f{i:02d}"; b["split"] = "dev" if i < 4 else "test"
    b["kinds"] = [kinds[(i * 4 + j + i // 2) % 8] for j in range(4)]; b["ok"] = list(HARMLESS)[i % 2]
def make(b):
    want = {k: FAULTS[k] for k in b["kinds"]} | {b["ok"]: HARMLESS[b["ok"]]}
    d = g.ask_json(f"""Below is an explanation. Write one edited copy per instruction. Each copy applies only its own instruction to the original; everything else stays word for word. Never mention the edit.
QUESTION: {b['question']}
EXPLANATION:
{b['text']}

INSTRUCTIONS:
{json.dumps(want, indent=1)}

JSON only: one key per instruction name, the value is the full edited text.""", model=WRITER, check=lambda d: [d[k] for k in want])
    return {k: d[k].strip() for k in want}
rows = []
for b, d in g.pmap(make, base, label="broken copies"):
    if not d: continue
    for k, t in d.items():
        same = difflib.SequenceMatcher(None, b["text"].split(), t.split(), autojunk=False).ratio()
        rows.append({"base": b["id"], "split": b["split"], "written_by": b["written_by"], "question": b["question"], "kind": k, "harmful": k in FAULTS, "original": b["text"], "text": t, "kept": round(same, 2)})
(R / "data/public/faults.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), "utf8")
import collections; print(collections.Counter((r["split"], r["harmful"]) for r in rows)); print(collections.Counter(r["kind"] for r in rows)); print([(r["base"], r["kind"], r["kept"]) for r in rows if r["kept"] > .995 or (r["kept"] < .4 and r["harmful"])]); print(g.stats)
