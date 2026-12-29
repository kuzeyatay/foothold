"""Load the public suite. Only export_task and writer_messages may address a writer."""
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from importlib.resources import files
from pathlib import Path

PACK = "55a173742a1dff29b5fbfa78eec08b555a2e8f98636fe6b914765a226728f2c8"
SPLITS = ("development", "validation", "test", "everyday", "contrast", "worked", "meaning", "sections")


def compact(obj):
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def fingerprint(obj):
    return hashlib.sha256(compact(obj).encode("utf8")).hexdigest()


def digests(samples):
    return [fingerprint([r[k] for k in sorted(r)]) for r in samples]


def _distinct(pairs):
    d = dict(pairs)
    if len(pairs) != len(d):
        raise ValueError("Duplicate JSON property")
    return d


def decode(data):
    def reject(s):
        raise ValueError(f"Invalid JSON number {s}")

    def finite(value):
        n = float(value)
        if not math.isfinite(n):
            reject(value)
        return n

    return json.loads(data, object_pairs_hook=_distinct, parse_constant=reject, parse_float=finite)


def lines(text):
    for i, line in enumerate(text.split("\n"), 1):
        if line.strip():
            try:
                item = decode(line)
                if not isinstance(item, dict):
                    raise ValueError("Expected an object")
                yield item
            except ValueError as error:
                raise ValueError(f"Invalid entry on line {i}: {error}") from error


def text(value, name, blank=False):
    if not isinstance(value, str) or (not blank and not value.strip()):
        raise ValueError(f"Expected text for {name}")
    return value


def number(n):
    return type(n) is int or type(n) is float and math.isfinite(n)


def label(x):
    return isinstance(x, str) and bool(x.strip())


def validate(items, splits=SPLITS):
    cases, family_splits = {}, {}
    turns = defaultdict(list)
    for c in items:
        key, family, split = c["id"], text(c["family"], "family"), c["split"]
        visible = c["input"]
        if not isinstance(visible, dict) or set(visible) != {"question", "context"}:
            raise ValueError(f"Unexpected writer fields for {key}")
        prompt = [text(visible["question"], "question"), text(visible["context"], "context", True)]
        if key in cases or key != "f-" + fingerprint(prompt)[:12]:
            raise ValueError(f"Duplicate or stale case ID {key}")
        if split not in splits or family_splits.setdefault(family, split) != split:
            raise ValueError(f"Mixed or invalid split for {family}")
        for name in ("requirement", "pitfall", "skill"):
            text(c[name], name)
        if "gloss" in c:
            entries = c["gloss"]
            if (split not in ("meaning", "sections") or c["skill"] in ("brief", "edit")
                    or not isinstance(entries, list) or not entries):
                raise ValueError(f"Unexpected gloss list for {key}")
            seen = set()
            for entry in entries:
                if not isinstance(entry, list) or len(entry) != 2:
                    raise ValueError(f"Expected short and full form for {key}")
                short, full = (text(word, "gloss").casefold() for word in entry)
                if short in seen or not short.isalnum() or len(full.split()) < 2 or short == full:
                    raise ValueError(f"Invalid short form for {key}")
                if short not in visible["context"].casefold() or full not in visible["context"].casefold():
                    raise ValueError(f"Missing expansion in source for {key}")
                seen.add(short)
        if "turn" in c:
            if type(c["turn"]) is not int or c["turn"] not in (1, 2):
                raise ValueError(f"Bad turn for {key}")
            turns[family].append(c["turn"])
        if "probe" in c:
            probe = c["probe"]
            text(probe["question"], "changed question")
            text(probe.get("givens", ""), "shared facts", True)
            values = probe["answers"]
            if not isinstance(values, list) or len(values) != 2 or not all(number(x) or label(x) for x in values):
                raise ValueError(f"Expected two numeric or label keys for {key}")
            if probe["question"] in " ".join(prompt):
                raise ValueError(f"Changed question visible to writer for {key}")
        cases[key] = c
    if not cases or any(sorted(values) != [1, 2] for values in turns.values()):
        raise ValueError("Empty suite or incomplete thread")
    return cases


def load():
    raw = files("foothold").joinpath("benchmark.jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PACK:
        raise ValueError("Public question pack has changed")
    return validate(lines(raw.decode("utf8")))


def select(cases, split="development", family=None, skill=None, smoke=False):
    rows = [c for c in cases.values() if c["split"] == split]
    if smoke:
        if family or skill or split != "development":
            raise ValueError("Smoke uses only its own development families")
        # Include every member of each family, including the no-lesson controls.
        rows = [c for c in rows if c["family"] in ("build-Scores", "reconstruct-Fare", "focusLamp")]
    if family:
        rows = [c for c in rows if c["family"] in family]
    if skill:
        rows = [c for c in rows if c["skill"] in skill]
    if not rows:
        raise ValueError("No matching cases")
    return {c["id"]: c for c in rows}


def inventory(cases):
    return {"questions": len(cases), "families": len({c["family"] for c in cases.values()}),
            "probes": sum("probe" in c for c in cases.values()),
            "threads": sum(c.get("turn") == 2 for c in cases.values()),
            "skills": dict(Counter(c["skill"] for c in cases.values()))}


def export_task(c):
    v = c["input"]
    return {"id": c["id"], "question": v["question"], "context": v["context"]}


def writer_messages(c, instructions=""):
    v = export_task(c)
    request = v["question"]
    if v["context"]:
        request = "Material for this request:\n" + v["context"] + "\n\nQuestion:\n" + request
    system = [{"role": "system", "content": instructions}] if instructions else []
    return system + [{"role": "user", "content": request}]


def read_answers(path, cases):
    answers, repeats = {}, defaultdict(set)
    for row in lines(Path(path).read_text("utf-8-sig")):
        key, index = row["id"], row.get("repeat", 1)
        if not isinstance(key, str) or key not in cases or type(index) is not int or index < 1:
            raise ValueError("Unknown question or invalid repetition")
        if (key, index) in answers:
            raise ValueError(f"Duplicate answer for {key} repetition {index}")
        if set(row) - {"id", "repeat", "text", "observations", "model", "usage", "elapsed_ms",
                       "retrieved_estimate", "tool_calls"}:
            raise ValueError(f"Unexpected answer fields for {key}")
        text(row["text"], "answer", True)
        text(row.get("observations", ""), "figure observations", True)
        if not row["text"].strip() and not row.get("observations", "").strip():
            raise ValueError(f"Empty answer for {key}")
        if "model" in row:
            text(row["model"], "model")
        for field in ("elapsed_ms", "retrieved_estimate", "tool_calls"):
            if field in row and (type(row[field]) is not int or row[field] < 0):
                raise ValueError(f"Invalid {field}")
        if "usage" in row and not isinstance(row["usage"], dict):
            raise ValueError("Invalid usage")
        if re.search(r"[\r\n]", row.get("model", "")):
            raise ValueError("Invalid model ID")
        repeats[key].add(index)
        answers[key, index] = row
    if not answers or any(len(ns) != max(ns) for ns in repeats.values()) or len({len(ns) for ns in repeats.values()}) != 1:
        raise ValueError("Supply the same consecutive repetitions starting at 1 for each question")
    return answers
