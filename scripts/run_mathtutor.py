"""Run MathTutorBench's released reward model on both sides of every pair (local GPU, no account use)."""
import json, pathlib, sys, time, os
import torch
from transformers import AutoConfig, AutoModelForSequenceClassification, AutoTokenizer
R = pathlib.Path(__file__).resolve().parent.parent
N = "eth-nlped/Qwen2.5-1.5B-pedagogical-rewardmodel"
c = AutoConfig.from_pretrained(N); print(c.architectures, getattr(c, "num_labels", None), c.dtype)
tok = AutoTokenizer.from_pretrained(N); mod = AutoModelForSequenceClassification.from_pretrained(N, dtype=torch.float16).to("cuda").eval()
if mod.config.pad_token_id is None: mod.config.pad_token_id = tok.pad_token_id or tok.eos_token_id
@torch.no_grad()
def rm(q, t):
    ids = tok.apply_chat_template([{"role": "user", "content": q}, {"role": "assistant", "content": t}], tokenize=False)
    x = tok(ids, return_tensors="pt", truncation=True, max_length=2600).to("cuda"); return float(mod(**x).logits[0][0])
for path in sys.argv[1:]:
    if path.startswith("faults_"):        # faults_dev or faults_test: single texts
        F = [r for r in map(json.loads, open(R / "data/public/faults.jsonl", encoding="utf8")) if r["split"] == path[7:]]; T = {}
        for r in F: T[r["base"] + "/original"] = (r["question"], r["original"]); T[r["base"] + "/" + r["kind"]] = (r["question"], r["text"])
        (R / f"results/{path}.mathtutor.json").write_text(json.dumps({k: rm(*v) for k, v in T.items()}), "utf8"); print(path, len(T)); continue
    t0 = time.time(); P = [json.loads(l) for l in open(R / path, encoding="utf8")]
    out = R / ("results/private" if "private" in path else "results") / (pathlib.Path(path).stem + ".mathtutor.json"); out.parent.mkdir(exist_ok=True, parents=True)
    d = {p["id"]: {s: rm(p["question"], p[s]) for s in "ab"} for p in P}; out.write_text(json.dumps(d), "utf8")
    ok = [(d[p["id"]]["a"] > d[p["id"]]["b"]) == (p["winner"] == "a") for p in P]; print(path, len(P), f"{time.time()-t0:.0f}s", "" if "test" in path or "private" in path or "raw" in path else f"agreement {sum(ok)/len(ok):.3f}")
