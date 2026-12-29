"""Portable writer, blind comparisons and tests of application on changed cases."""
import argparse
import json
import os
from pathlib import Path
import sys

from . import __version__
from . import dataset, measurement, review
from .transport import Endpoint, Journal


def parser():
    p = argparse.ArgumentParser(prog="foothold-suite", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="Show coverage and public pack fingerprint offline")
    report = sub.add_parser("report", help="Make a private offline HTML report from a comparison")
    report.add_argument("comparison", type=Path)
    report.add_argument("--out", type=Path, required=True)
    report.add_argument("--left", type=Path, help="Embed baseline answers (JSONL)")
    report.add_argument("--right", type=Path, help="Embed candidate answers (JSONL)")
    report.add_argument("--probe-left", type=Path, help="Baseline probe results (JSON)")
    report.add_argument("--probe-right", type=Path, help="Candidate probe results (JSON)")
    report.add_argument("--empty", type=Path, help="Empty control results (JSON)")
    report.add_argument("--source", type=Path, help="Source control results (JSON)")
    commands = {
        "export": "Write the student-facing questions with opaque IDs (JSONL)",
        "mismatch": "Rotate replies within matched families to check a reviewer offline (JSONL)",
        "write": "Run a writer on only the selected prompts (JSONL)",
        "compare": "Review paired answers in both orders (JSON)",
        "probe": "Check two answers to a withheld application (JSON)",
        "cost": "Compare matched token and latency records offline (JSON)",
    }
    for name, desc in commands.items():
        q = sub.add_parser(name, help=desc, description=desc)
        q.add_argument("--split", choices=dataset.SPLITS, default="development")
        q.add_argument("--family", action="append", help="Keep this family, repeatable")
        q.add_argument("--skill", action="append", help="Keep this skill, repeatable")
        q.add_argument("--smoke", action="store_true", help="Eight development requests")
        q.add_argument("--out", type=Path, help="New output path")
        if name == "mismatch":
            q.add_argument("answers", type=Path, help="Original replies (JSONL)")
        if name in {"cost", "compare"}:
            q.add_argument("left", type=Path, help="Baseline answers (JSONL)")
            q.add_argument("right", type=Path, help="Candidate answers (JSONL)")
        if name == "write":
            q.add_argument("--system", type=Path, help="Optional writer instructions")
        if name in {"write", "probe"}:
            q.add_argument("--repeats", type=int, default=1, help="Independent generations or control repetitions")
        if name == "probe":
            q.add_argument("answers", type=Path, nargs="?", help="Answers to apply (JSONL)")
            q.add_argument("--control", choices=["source", "empty"], help="Use the source or no explanation")
            q.add_argument("--no-givens", action="store_true", help="Omit the optional shared facts")
        if name in {"write", "probe", "compare"}:
            q.add_argument("--model", help="Exact model ID, verified before and during the run")
            q.add_argument("--effort", default=os.environ.get("FOOTHOLD_EFFORT", ""))
            q.add_argument("--chatmock", action="store_true", help="Require a verified loopback ChatMock model")
            q.add_argument("--run", action="store_true", help="Send requests to FOOTHOLD_URL. Default is offline.")
            q.add_argument("--resume", action="store_true", help="Resume a matching unfinished run")
    return p


def save(path, data):
    if path:
        with path.open("x", encoding="utf8", newline="\n") as f:
            f.write(data)
    else:
        sys.stdout.write(data)


def jsonl(rows):
    return "".join(dataset.compact(r) + "\n" for r in rows)


def paired(a, cases):
    left, right = (dataset.read_answers(p, cases) for p in (a.left, a.right))
    count = review.check_coverage(cases, left)
    if review.check_coverage(cases, right) != count:
        raise ValueError("Unequal repetitions")
    return left, right, count


def mismatched(cases, replies):
    """Deliberately wrong pairing, not a reference set or a writer comparison."""
    repeats = review.check_coverage(cases, replies)
    families = {}
    for k in sorted(cases):
        families.setdefault(cases[k]["family"], []).append(k)
    move = {}
    for family, keys in families.items():
        contexts = {cases[k]["input"]["context"] for k in keys}
        questions = {cases[k]["input"]["question"] for k in keys}
        if len(keys) < 2 or not ((len(contexts) == 1 and "" not in contexts) or len(questions) == 1):
            raise ValueError(f"{family} needs two or more tasks sharing the question or the same material")
        move.update(zip(keys, keys[1:] + keys[:1]))
    result = []
    for k, i in review.expected_slots(cases, repeats):
        other = replies[move[k], i]
        result.append({"id": k, "repeat": i, "text": other["text"],
                       **({"observations": other["observations"]} if other.get("observations") else {})})
    return result


def writer_jobs(cases, repeats, instructions):
    return [(key, i, dataset.writer_messages(cases[key], instructions))
            for key, i in review.expected_slots(cases, repeats)]


def writer(jobs, ask):
    rows = []
    for key, i, messages in jobs:
        _, row = ask([key, i], messages, lambda s: dataset.text(s, "answer"))
        rows.append({"id": key, "repeat": i, **{k: v for k, v in row.items() if k != "key"}})
    return rows


def comparison(cases, left, right, repeats, ask):
    grades = {}
    slots = review.expected_slots(cases, repeats)
    for reverse in (False, True):
        for key, rep in slots:
            pos = key, rep
            flipped = review.right_first(key, rep) != reverse
            messages = review.compare_messages(cases[key], left[pos], right[pos], flipped)
            parsed, row = ask([key, rep, reverse], messages, lambda s: review.grade(s, flipped))
            parsed["receipt"] = {k: row[k] for k in ("key", "model", "usage", "elapsed_ms", "tool_calls")}
            grades.setdefault(pos, []).append(parsed)
    decisions = {key: measurement.decision(*values) for key, values in grades.items()}
    result = measurement.summarize(cases, decisions)
    terms = measurement.first_mentions(cases, left, right)
    if terms:
        result["first_mentions"] = terms
    return result


def reader_jobs(cases, replies, count, mode, shared):
    seen, jobs = set(), []
    for key, rep in review.expected_slots(cases, count):
        c = cases[key]
        if "probe" not in c:
            continue
        messages = review.reader_messages(c, replies.get((key, rep)), mode, shared)
        token = review.probe_key(messages, rep)
        jobs.append(((key, rep), token, messages))
        seen.add(token)
    if not jobs:
        raise ValueError("This selection contains no application tests")
    return jobs, len(seen)


def transfer(cases, jobs, ask):
    replies, done = {}, {}
    for pos, token, messages in jobs:
        if token not in done:
            done[token], _ = ask(token, messages, review.responses)
        replies[pos] = done[token]
    return measurement.transfer(cases, replies)


def run(a):
    book = dataset.load()
    if a.command == "report":
        from .report import render
        save(a.out, render(a, book))
        return
    if a.command == "list":
        print("Foothold", __version__, "pack", dataset.PACK)
        for split in dataset.SPLITS:
            selection = dataset.select(book, split)
            print(split, dataset.compact(dataset.inventory(selection)))
            print("  Families:", ", ".join(sorted({c["family"] for c in selection.values()})))
        return

    cases = dataset.select(book, a.split, a.family, a.skill, a.smoke)
    if a.command == "mismatch":
        if not a.out:
            raise ValueError("Use a new --out path for the mismatched control")
        save(a.out, jsonl(mismatched(cases, dataset.read_answers(a.answers, cases))))
        return
    if a.command == "export":
        save(a.out, jsonl(dataset.export_task(c) for c in cases.values()))
        return

    manifest = {"version": __version__, "pack": dataset.PACK, "command": a.command, "split": a.split,
                "ids": sorted(cases)}
    if a.command in {"compare", "cost"}:
        left, right, repeats = paired(a, cases)
        costs = measurement.paired_cost(cases, left, right)
        inputs = [left, right]
        maximum = 2 * len(left)
        if a.command == "cost":
            manifest.update(samples=dataset.digests(inputs), repeats=repeats, requests=0)
            save(a.out, json.dumps({"manifest": manifest, "writer": costs}, indent=2) + "\n")
            return
    elif a.command == "write":
        instructions = a.system.read_text("utf-8-sig") if a.system else ""
        repeats = a.repeats
        jobs = writer_jobs(cases, repeats, instructions)
        maximum = len(jobs)
        manifest["system_digest"] = dataset.fingerprint(instructions)
        inputs = []
    else:
        if bool(a.answers) == bool(a.control) or (a.answers and a.repeats != 1):
            raise ValueError("Use an answer file (all its repeats), or --control with optional --repeats")
        mode = a.control or "answer"
        replies = dataset.read_answers(a.answers, cases) if a.answers else {}
        repeats = review.check_coverage(cases, replies) if a.answers else a.repeats
        manifest.update(mode=mode, shared=not a.no_givens)
        jobs, maximum = reader_jobs(cases, replies, repeats, mode, not a.no_givens)
        inputs = [replies] if replies else []

    manifest.update(repeats=repeats, requests=maximum,
                    samples=dataset.digests(inputs))
    if not a.run:
        if a.resume:
            raise ValueError("Resume requires --run")
        print(f"Offline plan. Questions {len(cases)} · Repetitions {repeats} · Model calls before resume {maximum}.")
        return
    if not a.out or not a.model:
        raise ValueError("Live runs require --out and --model")
    if a.out.exists():
        raise ValueError("Output already exists. Choose a new path.")
    client = Endpoint(a.model, a.effort, a.chatmock)
    client.preflight()
    manifest.update(model=client.model, effort=client.effort, endpoint_digest=dataset.fingerprint(client.base),
                    chatmock=client.chatmock)
    journal = Journal(str(a.out) + ".work", manifest, a.model, a.resume)

    def ask(label, messages, parse):
        return journal.read(client, label, messages, parse)

    if a.command == "write":
        rows = writer(jobs, ask)
        counts = journal.counts()
        save(a.out, jsonl(rows))
        print("Writer usage", dataset.compact(counts))
    else:
        if a.command == "compare":
            result = comparison(cases, left, right, repeats, ask)
            result["writer"] = costs
        else:
            result = transfer(cases, jobs, ask)
        result.update(manifest=manifest, evaluator=journal.counts())
        save(a.out, json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
        print(dataset.compact({k: result[k] for k in ("n", "verdicts", "left", "right", "values", "whole",
                                                        "pairs", "both", "twin_flags", "families") if k in result}))
    print(f"Saved {a.out}. Reused {journal.hits} checkpoint entries.")


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf8")
    try:
        run(parser().parse_args(argv))
    except (KeyError, ValueError, OSError, RuntimeError) as exc:
        sys.exit(f"Stopped: {exc}")


if __name__ == "__main__":
    main()
