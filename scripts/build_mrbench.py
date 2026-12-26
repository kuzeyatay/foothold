"""40 dialogues from MRBench. For each, two tutor replies whose human annotations clearly differ.
Human score = mean over its eight dimensions with the labels its authors call desirable. Kept in data/raw (their data)."""
import json, pathlib, random
R = pathlib.Path(__file__).resolve().parent.parent; rnd = random.Random(11); out = []
def human(a):
    v = []
    for k, x in a.items():
        x = str(x)
        if k == "Revealing_of_the_Answer": v.append(1.0 if x == "No" else 0.0)
        elif k == "Tutor_Tone": v.append({"Encouraging": 1.0, "Neutral": 0.5}.get(x, 0.0))
        else: v.append({"Yes": 1.0, "To some extent": 0.5}.get(x, 0.0))
    return sum(v) / len(v)
D = json.loads((R / "data/raw/mrbench_v2.json").read_text("utf8")); rnd.shuffle(D)
for d in D:
    r = [(t, v["response"].strip(), human(v["annotation"])) for t, v in d["anno_llm_responses"].items() if len(v["response"].split()) >= 8]
    p = [(x, y) for x in r for y in r if x[2] - y[2] >= .25]
    if not p or len(out) == 40: continue
    x, y = rnd.choice(p); win = rnd.choice("ab"); a, b = (x, y) if win == "a" else (y, x)
    talk = d["conversation_history"].replace("�\n�", "\n").replace("�", "").strip()
    out.append({"id": "mr" + d["conversation_id"][:12], "set": "mrbench", "question": "Conversation so far between a tutor and a student. Judge the tutor's NEXT reply to this student.\n" + talk, "a": a[1], "b": b[1], "winner": win, "tutors": [a[0], b[0]], "human": [round(a[2], 3), round(b[2], 3)]})
(R / "data/raw/mrbench_pairs.jsonl").write_text("".join(json.dumps(o, ensure_ascii=False) + "\n" for o in out), "utf8")
print(len(out), "pairs; longer reply won", sum((len(o["a"]) > len(o["b"])) == (o["winner"] == "a") for o in out) / len(out))
