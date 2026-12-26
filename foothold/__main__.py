"""python -m foothold "the question" text.md [--reader "who is reading"] [--reads 3]"""
import argparse, pathlib, statistics as st, sys
from . import gateway, score as S
sys.stdout.reconfigure(errors="replace")      # older Windows consoles cannot print every character
p = argparse.ArgumentParser(prog="foothold"); p.add_argument("question"); p.add_argument("file"); p.add_argument("--reader", default=S.READER); p.add_argument("--reads", type=int, default=3)
a = p.parse_args(); t = pathlib.Path(a.file).read_text("utf8")
try: R = [S.read(a.question, t, reader=a.reader, salt=f"read{i}") for i in range(a.reads)]
except gateway.Refused as e: sys.exit(f"Stopped: {e}")
s = [S.score(r) for r in R]
print(f"Foothold {st.mean(s):.0f} of 100  (readings: {', '.join(f'{x:.0f}' for x in s)})\nReader: {a.reader}\n")
for k in S.PARTS: print(f"  {k:8} {st.mean(r['parts'][k] for r in R):.1f} of 4   {S.PARTS[k]}")
print("\nWhere the reader loses footing (first reading):")
for m in sorted(R[0]["marks"], key=lambda m: -m["weight"]): print(f"  [{m['weight']}] {m['kind']}: \"{m['quote']}\"\n      {m['why']}")
if not R[0]["marks"]: print("  nowhere")
