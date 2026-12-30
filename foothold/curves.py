"""Offline checks of rendered numeric series. Never evaluate formulas from replies."""
from collections import Counter
import hashlib
from importlib.resources import files
import math
from pathlib import Path

from . import dataset, review

PACK = "fd830bf4578198cbe17977f000903b1f0e5ce5106217b19661c500b2a3043453"
SPLITS = ("curve-dev", "curve-validation", "curve-test")


def value(rule, x):
    """Reference functions for the published tasks. Only bundled data reaches this step."""
    tag, *args = rule
    if tag == "poly":
        return sum(a * x**i for i, a in enumerate(args))
    if tag == "counts":
        return args[int(x)]
    if tag == "ratio":
        a, b, c = args
        return a / (b + c*x)
    if tag == "exp":
        base, extra, factor, step = args
        return base + extra * factor**(x / step)
    if tag == "segments":
        for (u, a), (v, b) in zip(args, args[1:]):
            if u <= x <= v:
                return a + (b - a) * (x - u) / (v - u)
    raise ValueError("Unrecognized rule or point outside the published range")


def grid(chart):
    lo, hi = chart["domain"]
    if chart["kind"] == "discrete":
        return list(range(lo, hi + 1))
    # Include the turning points even when they fall between uniform samples.
    ticks = {lo + (hi - lo) * i / 64 for i in range(65)}
    for rule in chart["rules"]:
        if rule[0] == "segments":
            ticks.update(x for x, y in rule[1:])
    return sorted(ticks)


def load():
    raw = files("foothold").joinpath("curves.jsonl").read_bytes()
    if hashlib.sha256(raw).hexdigest() != PACK:
        raise ValueError("The plot pack has changed")
    rows = []
    for group in dataset.lines(raw.decode("utf8")):
        chart = group["chart"]
        if [task["skill"] for task in group["tasks"]] != ["plot", "interpret", "deliver"]:
            raise ValueError("Incomplete set of plot controls")
        for rule in chart["rules"]:
            if not all(math.isfinite(value(rule, x)) for x in grid(chart)):
                raise ValueError("Non-finite reference series")
        for task in group["tasks"]:
            row = dict(task, family=group["family"], split=group["split"], chart=chart)
            row["input"] = {"question": row.pop("question"), "context": group["context"]}
            if "alternate_axis" in task:
                axis = task["alternate_axis"]
                offset, scale = axis["conversion"]
                bounds = axis["domain"]
                if (task["skill"] != "interpret" or chart["kind"] != "continuous"
                        or not dataset.label(axis["label"]) or bounds[0] >= bounds[1]
                        or bounds == chart["domain"]
                        or sorted(offset + scale*x for x in bounds) != chart["domain"]):
                    raise ValueError("Alternate horizontal scale must cover the same physical cases")
            rows.append(row)
    return dataset.validate(rows, SPLITS)


def answer_digest(answer):
    return dataset.fingerprint([answer["text"], answer.get("observations", "")])


def sample_plan(cases, answers):
    for key, rep in review.expected_slots(cases, review.check_coverage(cases, answers)):
        yield {"id": key, "repeat": rep, "answer_digest": answer_digest(answers[key, rep]),
               "positions": grid(cases[key]["chart"])}


def _number(x):
    return dataset.number(x) and abs(x) < 1e100


def _read_series(s):
    if not isinstance(s, dict) or set(s) != {"x_unit", "y_unit", "kind", "domain", "points"}:
        raise ValueError("Expected marked axis units, kind, domain and sampled points for each series")
    if (s["kind"] not in ("continuous", "discrete", "unknown")
            or any(not isinstance(s[k], str) for k in ("x_unit", "y_unit"))
            or not isinstance(s["domain"], list) or len(s["domain"]) != 2
            or not all(_number(v) for v in s["domain"]) or s["domain"][1] <= s["domain"][0]
            or not isinstance(s["points"], list)):
        raise ValueError("Invalid series metadata")
    for pt in s["points"]:
        if not isinstance(pt, list) or len(pt) != 2 or not all(_number(v) for v in pt):
            raise ValueError("A point needs two finite numbers")


def read(path, answers):
    data = {}
    for row in dataset.lines(Path(path).read_text("utf-8-sig")):
        if set(row) != {"id", "repeat", "answer_digest", "series", "unreadable"}:
            raise ValueError("Supply id, repeat, answer_digest, series and unreadable")
        pos = row["id"], row["repeat"]
        if (not isinstance(pos[0], str) or type(pos[1]) is not int
                or pos not in answers or pos in data):
            raise ValueError("Unexpected or duplicate chart record")
        if row["answer_digest"] != answer_digest(answers[pos]):
            raise ValueError("Observation does not match the submitted answer")
        if (type(row["unreadable"]) is not int or row["unreadable"] < 0
                or not isinstance(row["series"], list)):
            raise ValueError("Expected observed series and number of unreadable plots")
        for s in row["series"]:
            _read_series(s)
        data[pos] = row
    if set(data) != set(answers):
        raise ValueError("Include every answer, even when it contains no chart")
    return data


def close(a, b):
    return math.isclose(a, b, rel_tol=1e-6, abs_tol=1e-7)


def _matches(case, series, flags):
    chart = case["chart"]
    if any(series[k] != chart[k] for k in ("x_unit", "y_unit")):
        flags.add("units")
    if series["kind"] != chart["kind"]:
        flags.add("continuity")
    points = series["points"]
    ticks = grid(chart)
    # A question may leave the choice of horizontal variable open. Choose
    # the conversion by the reported domain, before looking at any y values.
    axis = case.get("alternate_axis")
    other = axis and all(close(a, b) for a, b in zip(series["domain"], axis["domain"]))
    domain = axis["domain"] if other else chart["domain"]
    offset, scale = axis["conversion"] if other else (0, 1)
    if other:
        ticks = sorted((t - offset) / scale for t in ticks)
    if (not all(close(a, b) for a, b in zip(series["domain"], domain))
            or len(points) != len(ticks)
            or any(not close(x, t) for (x, y), t in zip(points, ticks))):
        flags.add("domain")
        return None
    # A single series must remain the same quantity through every crossing.
    for i, rule in enumerate(chart["rules"]):
        if all(close(y, value(rule, offset + scale*t)) for (_, y), t in zip(points, ticks)):
            return i, axis["label"] if other else ""
    flags.add("values")
    return None


def inspect(case, row):
    """Flag observations to review. Optional charts never earn bonus points."""
    plots = row["series"]
    need = case["skill"] == "plot"
    chart = case["chart"]
    flags = set()
    if row["unreadable"]:
        flags.add("unreadable")
    if case["skill"] == "deliver" and (plots or row["unreadable"]):
        flags.add("unsolicited")
    if need and not plots:
        flags.add("missing")
    got = set()
    for series in plots:
        hit = _matches(case, series, flags)
        if hit is not None:
            if hit in got:
                flags.add("repeated")
            got.add(hit)
    if need and plots and len(got) < len(chart["rules"]):
        flags.add("incomplete")
    return {"id": case["id"], "repeat": row["repeat"], "skill": case["skill"],
            "series": len(plots), "unreadable": row["unreadable"], "matched": len(got),
            "alternate_axes": sorted({label for _, label in got if label}), "flags": sorted(flags)}


def assess(cases, answers, path):
    observations = read(path, answers)
    results = [inspect(cases[key], observations[key, rep]) for key, rep in sorted(answers)]

    def summary(rows):
        return {"n": len(rows), "drawn": sum(bool(r["series"] or r["unreadable"]) for r in rows),
                "alternate": sum(bool(r["alternate_axes"]) for r in rows),
                "flagged": sum(bool(r["flags"]) for r in rows),
                "flags": dict(Counter(f for r in rows for f in r["flags"]))}

    return {"observation_digest": dataset.digests([observations])[0],
            "all": summary(results),
            "by_skill": {s: summary([r for r in results if r["skill"] == s])
                         for s in sorted({r["skill"] for r in results})},
            "results": results}
