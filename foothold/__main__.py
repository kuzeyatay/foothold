"""python -m foothold "the question" text.md [--task auto] [--reads 3]"""
import argparse
from contextlib import redirect_stdout
import json
import pathlib
import statistics as st
import sys

from . import gateway, score, tasks


def parse(argv):
    p = argparse.ArgumentParser(
        prog="foothold",
        epilog="For paired comparisons on the built-in questions, run python -m foothold.suite --help.",
    )
    p.add_argument("question")
    p.add_argument("file", type=pathlib.Path)
    p.add_argument("--reader", default=score.READER)
    p.add_argument("--reads", type=int, default=3)
    p.add_argument("--json", action="store_true", help="Emit the summary and every reading as JSON")
    p.add_argument("--context", type=pathlib.Path, help="UTF-8 file with the material the reader already has")
    p.add_argument("--task", choices=["auto", *tasks.TASKS], help="Enable the experimental task review")
    p.add_argument("--require", action="append", help="Check this requirement separately (repeatable)")
    p.add_argument("--exact-file", action="append", type=pathlib.Path,
                   help="Require a literal match to one of these UTF-8 files locally (repeatable)")
    p.add_argument("--observations", type=pathlib.Path, help="UTF-8 description of visible figure evidence")
    p.add_argument("--probe", help="Ask a fresh reader to apply the answer to this changed case")
    p.add_argument("--accept", action="append", help="Accept this exact probe answer (repeatable)")
    p.add_argument("--evidence", action="append", help="Require this literal in the probe quotation (repeatable)")
    a = p.parse_args(argv)
    if a.evidence and (not a.probe or not all(x.strip() for x in a.evidence)):
        p.error("--evidence needs a nonempty phrase and a probe")
    if a.reads < 1:
        p.error("--reads must be positive")
    if a.require and not all(req.strip() for req in a.require):
        p.error("Requirements must be nonempty")
    if not a.task and (a.require or a.observations or a.probe or a.accept or a.exact_file):
        p.error("Add --task auto or choose a specific task to use these checks")
    if (a.probe is None) != (a.accept is None):
        p.error("Provide --probe and --accept together")
    if a.probe is not None and (not a.probe.strip() or not all(x.strip() for x in a.accept)):
        p.error("Probe and expected results must be nonempty")
    return a


def evaluate(a):
    text = a.file.read_text("utf-8-sig")
    exact = [f.read_text("utf-8-sig") for f in a.exact_file or ()]
    context = a.context.read_text("utf-8-sig") if a.context else ""
    observations = a.observations.read_text("utf-8-sig") if a.observations else ""
    if not text.strip() or not a.question.strip() or not a.reader.strip():
        raise ValueError("The question, reply and reader must be nonempty")
    readings = []
    for i in range(a.reads):
        opts = dict(reader=a.reader, context=context, salt=f"read{i}")
        if a.task:
            result = tasks.read(a.question, text, task=a.task, requirements=a.require or (), exact=exact,
                                observations=observations, **opts)
        else:
            result = score.read(a.question, text, **opts)
            result["score"] = score.score(result)
        readings.append(result)
    report = {
        "mode": "task" if a.task else "classic",
        "reader": a.reader,
        "score": st.mean(r["score"] for r in readings),
        "parts": {k: st.mean(r["parts"][k] for r in readings) for k in score.PARTS},
        "readings": readings,
    }
    if a.probe:
        report["probe"] = tasks.probe(text, a.probe, a.accept, evidence=a.evidence or (), observations=observations)
    return report


def display(report):
    readings = report["readings"]
    scores = ", ".join(f"{r['score']:.0f}" for r in readings)
    title = "Foothold" if report["mode"] == "classic" else "Foothold task review (experimental)"
    print(f"{title} {report['score']:.0f} of 100  (readings: {scores})\nReader: {report['reader']}\n")
    if report["mode"] == "task":
        for i, r in enumerate(readings, 1):
            print(f"Read {i}  {r['task']}  {r['status']}  ({r['dropped']} marks discarded)")
            if "exact" in r:
                print("  Exact output", "matched" if r["exact"] else "missed")
            for c in r["checks"]:
                quote = f'  [{c["block"]}] "{c["quote"]}"' if "quote" in c else ""
                print(f"  {c['result']:7} {c['requirement']}{quote}\n          {c['why']}")
        print()
    for k in score.PARTS:
        detail = score.PARTS[k] if report["mode"] == "classic" else ""
        print(f"  {k:8} {report['parts'][k]:.1f} of 4   {detail}".rstrip())
    print("\nWhere the reader loses footing (first reading):")
    for m in sorted(readings[0]["marks"], key=lambda m: -m["weight"]):
        print(f"  [{m['weight']}] {m['kind']}: \"{m['quote']}\"\n      {m['why']}")
    if not readings[0]["marks"]:
        print("  no verified marks" if readings[0]["dropped"] else "  nowhere")
    if "probe" in report:
        p = report["probe"]
        print(f"\nChanged case  {'pass' if p['passed'] else 'miss'}  {p['answer']!r}")
        if p["matched"] and not p["supported"]:
            print("  Result matched but the quotation lacked the required evidence.")
        if p["anchored"]:
            print(f'  [{p["block"]}] "{p["quote"]}"')


def main(argv=None):
    a = parse(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")
    try:
        with redirect_stdout(sys.stderr):
            report = evaluate(a)
    except (OSError, RuntimeError, ValueError, KeyError, gateway.Refused) as exc:
        sys.exit(f"Stopped: {exc}")
    if a.json:
        print(json.dumps(report, allow_nan=False))
    else:
        display(report)


if __name__ == "__main__":
    main()
