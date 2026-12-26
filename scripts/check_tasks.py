"""Small synthetic smoke test of task sensitivity, independent of the original study."""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from foothold import gateway, score, tasks

CASES = ROOT / "data" / "public" / "task_pairs.jsonl"


def review(case, side, classic=False):
    answer = case[side]
    context = case.get("context", "")
    visible = case.get(side + "_view", "")
    if classic:
        if visible:
            answer += "\n\n[Diagram: " + visible + "]"
        result = score.read(case["question"], answer, context=context, must=case["requirements"])
        result["score"] = score.score(result)
        return result
    result = tasks.read(case["question"], answer, context=context, observations=visible,
                        requirements=case["requirements"])
    if "probe" in case:
        result["probe"] = tasks.probe(answer, observations=visible, **case["probe"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--classic", action="store_true", help="Run the original scorer on these examples")
    parser.add_argument("--output", type=pathlib.Path, help="Save all readings to a new JSON file")
    parser.add_argument("--run", action="store_true", help="Send synthetic examples to the configured judge")
    parser.add_argument("ids", nargs="*")
    args = parser.parse_args()
    cases = [json.loads(s) for s in CASES.read_text("utf8").splitlines()]
    unknown = set(args.ids) - {c["id"] for c in cases}
    if unknown:
        parser.error("Unknown case(s) " + ", ".join(sorted(unknown)))
    if args.ids:
        cases = [c for c in cases if c["id"] in args.ids]
    if args.output and args.output.exists():
        parser.error("Use a new --output file")
    probes = 0 if args.classic else sum("probe" in c for c in cases)
    if not args.run:
        print(f"{len(cases)} pairs, {2 * len(cases)} readings, {2 * probes} probe attempts. Add --run to score.")
        return
    rows = {}
    # Independent readings. The judge never sees the other reply or the side labels.
    for i, c in enumerate(cases):
        sides = ("good", "bad") if i % 2 else ("bad", "good")
        pair = {side: review(c, side, args.classic) for side in sides}
        rows[c["id"]] = pair
        print(c["id"], *[f"{s} {pair[s]['score']:.1f} {pair[s].get('status', '')}"
                         for s in ("good", "bad")], flush=True)
    margins = [r["good"]["score"] - r["bad"]["score"] for r in rows.values()]
    print("Higher score for intended reply:", sum(m > 0 for m in margins), "/", len(rows),
          "ties:", margins.count(0))
    if not args.classic:
        for side in ("good", "bad"):
            print(side, "pass:", sum(r[side]["status"] == "pass" for r in rows.values()),
                  "review:", sum(r[side]["status"] == "review" for r in rows.values()),
                  "probe passes:", sum(r[side].get("probe", {}).get("passed", False) for r in rows.values()))
    if args.output:
        data = {"model": gateway.JUDGE, "effort": gateway.EFFORT, "classic": args.classic, "pairs": rows}
        with args.output.open("x", encoding="utf8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main()
