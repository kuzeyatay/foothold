"""Summaries preserve disagreements, missing usage and individual regressions."""
from collections import Counter, defaultdict
from math import ceil, fsum
from random import Random
import re
import unicodedata

from . import connections, passages
from .review import DIMENSIONS, outcome


def _count(obj, key):
    if not isinstance(obj, dict):
        raise ValueError(f"Invalid token details for {key}")
    n = obj.get(key)
    if n is not None and (type(n) is not int or n < 0):
        raise ValueError(f"Invalid count for {key}")
    return n


def counters(row):
    u = row.get("usage", {})
    if not isinstance(u, dict):
        raise ValueError("Invalid usage")
    pin, pout, total = (_count(u, key) for key in ("prompt_tokens", "completion_tokens", "total_tokens"))
    if pin is not None and pout is not None:
        if total is not None and total != pin + pout:
            raise ValueError("Inconsistent total token count")
        total = pin + pout
    inputs = u.get("prompt_tokens_details")
    details = u.get("completion_tokens_details")
    cached = _count(inputs if inputs is not None else {}, "cached_tokens")
    reasoning = _count(details if details is not None else {}, "reasoning_tokens")
    if cached is not None and pin is not None and cached > pin:
        raise ValueError("Cached input exceeds input")
    if reasoning is not None and pout is not None and reasoning > pout:
        raise ValueError("Reasoning exceeds output")
    fresh = pin - cached if pin is not None and cached is not None else None
    return {"input": pin, "cached": cached, "uncached": fresh, "output": pout,
            "reasoning": reasoning, "total": total, "elapsed_ms": _count(row, "elapsed_ms"),
            "tool_calls": _count(row, "tool_calls"), "retrieved_estimate": _count(row, "retrieved_estimate")}


def distribution(values):
    if not values or any(x is None for x in values):
        return None
    ordered = sorted(values)
    def percentile(p):
        return ordered[ceil(p * len(ordered)) - 1]
    return {"sum": sum(values), "p50": percentile(.50), "p95": percentile(.95), "max": ordered[-1]}


def measured(rows):
    counts = [counters(r) for r in rows]
    if not counts:
        return {"calls": 0}
    return {"calls": len(counts), **{k: distribution([c[k] for c in counts]) for k in counts[0]}}


def paired_cost(cases, left, right):
    if not left or set(left) != set(right):
        raise ValueError("The two samples must cover the same questions and repetitions")
    totals = {key: [counters(a[key]) for a in (left, right)] for key in left}

    def changes(slots):
        deltas, larger = {}, {}
        for measure in ("input", "output", "uncached", "total", "elapsed_ms"):
            changes = [None if a[measure] is None or b[measure] is None else b[measure] - a[measure]
                       for a, b in (totals[key] for key in slots)]
            deltas[measure] = distribution(changes)
            larger[measure] = None if deltas[measure] is None else sum(v > 0 for v in changes)
        return {"n": len(slots), "delta": deltas, "larger": larger}

    result = {"left": measured(left.values()), "right": measured(right.values()), "all": changes(left)}
    skills = defaultdict(list)
    for slot in left:
        skills[cases[slot[0]].get("skill", "other")].append(slot)
    result["by_skill"] = {k: changes(v) for k, v in sorted(skills.items())}
    # Leave the individual increases inspectable, even when a cheaper second
    # answer or another group would conceal them. Never expose the reply.
    result["increases"] = {}
    for field in ("input", "total"):
        diffs = [(a[field], b[field], k) for k, (a, b) in totals.items()
                 if a[field] is not None and b[field] is not None and a[field] < b[field]]
        result["increases"][field] = [
            {"id": k[0], "repeat": k[1], "left": x, "right": y, "delta": y-x}
            for x, y, k in sorted(diffs, key=lambda entry: (entry[0]-entry[1], entry[2]))]
    follow = [key for key in totals if cases[key[0]].get("turn") == 2]
    first = [key for key in totals if cases[key[0]].get("turn") != 2]
    if follow:
        result["first"] = changes(first)
        result["follow"] = changes(follow)
        threads = defaultdict(dict)
        for (key, rep), pair in totals.items():
            c = cases[key]
            if c.get("turn"):
                threads[c["family"], rep][c["turn"]] = pair
        full = [p for p in threads.values() if set(p) == {1, 2}]
        result["threads"] = {"complete": len(full), "partial": len(threads) - len(full)}
        for side, name in enumerate(("left", "right")):
            sums = []
            for pair in full:
                costs = [row[side]["total"] for row in pair.values()]
                sums.append(None if None in costs else sum(costs))
            result["threads"][name] = distribution(sums)
    # Never estimate a missing count, subtract hypothetical future turns
    # or count cached and reasoning tokens twice.
    flags = []
    for key in ("all", "first", "follow"):
        if key not in result:
            continue
        d = result[key]["delta"]
        for metric in ("input", "output", "total", "uncached"):
            if d[metric] is None:
                flags.append(f"{key} {metric} unavailable")
            elif d[metric]["sum"] > 0:
                flags.append(f"{key} {metric} grew")
    if result["all"]["larger"]["input"]:
        flags.append("individual input increases")
    threads = result.get("threads", {})
    if threads.get("left") and threads.get("right") and threads["right"]["sum"] > threads["left"]["sum"]:
        flags.append("matched thread costs grew")
    result["flags"] = flags
    return result


def decision(forward, reverse):
    if {forward["order"], reverse["order"]} != {"left", "right"}:
        raise ValueError("Both review orders required")
    a, b = forward["winner"], reverse["winner"]
    d = {"winner": a if a == b else "split", "reasons": [forward["reason"], reverse["reason"]],
         "orders": [{"first": r["order"], "winner": r["winner"], "left": r["left"], "right": r["right"],
                     "receipt": r.get("receipt"), **({"connection": r["connection"]} if "connection" in r else {})}
                    for r in (forward, reverse)]}
    for name in ("left", "right"):
        d[name] = {k: min(forward[name][i], reverse[name][i]) for i, k in enumerate(DIMENSIONS)}
    return d


def _scores(values):
    counts = Counter(row["winner"] for row in values)
    results = {"n": len(values), "verdicts": {k: counts[k] for k in ("left", "right", "tie", "split")}}
    for side in ("left", "right"):
        results[side] = {k: sum(v[side][k] for v in values) for k in DIMENSIONS}
        results[side]["all"] = sum(all(v[side].values()) for v in values)
    results["changes"] = {}
    for key in DIMENSIONS:
        gained = sum(v["right"][key] > v["left"][key] for v in values)
        lost = sum(v["right"][key] < v["left"][key] for v in values)
        results["changes"][key] = {"gain": gained, "loss": lost}
    return results


def family_stability(groups):
    """Equal weight per family. Repetitions, siblings and both arms stay together."""
    effects = []
    for name in sorted(groups):
        counts = _scores(groups[name])
        net = counts["right"]["all"] - counts["left"]["all"]
        wins = counts["verdicts"]
        effects.append((net / counts["n"], (wins["right"] - wins["left"]) / counts["n"]))
    n = len(effects)
    if not n:
        raise ValueError("Empty family list")
    # These are sensitivity checks on a fixed question collection. Small
    # selections still get the exact leave-one-out result.
    draws = 4096 if n >= 10 else 0
    rng = Random(173)
    resampled = [[], []]
    for _ in range(draws):
        sample = rng.choices(effects, k=n)
        for j in range(2):
            resampled[j].append(fsum(row[j] for row in sample) / n)
    result = {"n": n, "draws": draws}
    for j, key in enumerate(("full_pass", "preference")):
        values = [v[j] for v in effects]
        total = fsum(values)
        bounds = sorted(resampled[j])
        omit = [(total - x) / (n - 1) for x in values] if n > 1 else []
        result[key] = {
            "mean": total / n,
            "omit_one": [min(omit), max(omit)] if omit else None,
            "middle_95": [bounds[ceil(.025 * draws)-1], bounds[ceil(.975 * draws)-1]] if draws else None,
        }
    return result


def matched_groups(cases, decisions):
    """Hold one input fixed within a family and generation. Count only complete successes."""
    result = {}
    for fixed in ("context", "question"):
        groups = defaultdict(list)
        for pos in sorted(decisions):
            key, rep = pos
            c = cases[key]
            value = c.get("input", {}).get(fixed)
            if value:
                groups[c["family"], rep, value].append(pos)
        rows = []
        for (family, rep, _), slots in groups.items():
            if len(slots) < 2:
                continue
            row = {"family": family, "repeat": rep, "ids": [key for key, _ in slots]}
            for side in ("left", "right"):
                row[side] = all(all(decisions[slot][side].values()) for slot in slots)
            rows.append(row)
        result[fixed] = {"n": len(rows), "left": sum(r["left"] for r in rows),
                         "right": sum(r["right"] for r in rows),
                         "gained": sum(r["right"] and not r["left"] for r in rows),
                         "lost": sum(r["left"] and not r["right"] for r in rows), "groups": rows}
    return result


def expansion_status(answer, short, full):
    """Literal first-mention check. It never awards a semantic mark."""
    def clean(value):
        value = unicodedata.normalize("NFKC", value).casefold().replace("’", "'")
        return " ".join(re.sub(r"[*_\x60]", "", value).split())

    value = clean(answer)
    key = r"(?<!\w)" + re.escape(clean(short)) + r"(?!\w)"
    words = r"(?<!\w)" + re.escape(clean(full)).replace(r"\ ", r"[\s\-‐‑]") + r"(?!\w)"
    first = re.search(key, value)
    named = re.search(words, value)
    if first is None:
        return "full_only" if named else "neither"
    if not named:
        return "short_only"
    # Short (long), or long (Short), at the first mention of the abbreviation.
    after = value[first.end():]
    before = value[:first.start()]
    if re.match(r"\s*\(\s*" + words + r"\s*\)", after) or (
            re.search(words + r"\s*\(\s*$", before) and re.match(r"\s*\)", after)):
        return "together"
    return "separate"


def first_mentions(cases, left, right):
    """Show the denominator, including responses using plain words instead."""
    if set(left) != set(right):
        raise ValueError("Mismatched first-mention samples")
    items = []
    for (key, rep), reply in sorted(left.items()):
        for short, full in cases[key].get("gloss", []):
            items.append({"id": key, "repeat": rep, "short": short,
                          "left": expansion_status(reply["text"], short, full),
                          "right": expansion_status(right[key, rep]["text"], short, full)})
    if not items:
        return {}
    summary = {"n": len(items), "items": items}
    for side in ("left", "right"):
        counts = Counter(row[side] for row in items)
        summary[side] = {k: counts[k] for k in ("together", "separate", "short_only", "full_only", "neither")}
    return summary


def worked_steps(cases, decisions):
    """A correct conclusion and a usable operation can come apart."""
    rows = defaultdict(list)
    for (key, repeat), decision in sorted(decisions.items()):
        case = cases[key]
        if case.get("split") == "worked" and case["skill"] != "deliver":
            rows[case["skill"]].append((key, repeat, decision))

    result = {}
    for kind, entries in sorted(rows.items()):
        group = {"n": len(entries), "gained": [], "lost": []}
        for side in ("left", "right"):
            group[side] = {"supported": 0, "correct_without_step": 0}
        for key, repeat, d in entries:
            passed = []
            for side in ("left", "right"):
                marks = d[side]
                usable = all(marks[k] for k in ("correct", "grounded", "bridge"))
                passed.append(usable)
                group[side]["supported"] += int(usable)
                group[side]["correct_without_step"] += int(marks["correct"] and not marks["bridge"])
            if passed[0] != passed[1]:
                group["gained" if passed[1] else "lost"].append([key, repeat])
        result[kind] = group
    return result


def summarize(cases, decisions):
    if not decisions:
        raise ValueError("No reviews")
    skills, families, repeats = defaultdict(list), defaultdict(list), defaultdict(list)
    links_by_kind = defaultdict(list)
    items, lost, gained = [], [], []
    for (key, rep), d in sorted(decisions.items()):
        row = cases[key]
        skills[row["skill"]].append(d)
        families[row["family"]].append(d)
        repeats[rep].append(d)
        if row.get("split") in connections.SPLITS and row.get("relationship"):
            links_by_kind[row["relationship"], row["skill"]].append(d)
        items.append({"id": key, "repeat": rep, **d})
        a, b = all(d["left"].values()), all(d["right"].values())
        if a != b:
            (lost if a else gained).append([key, rep])
    family_pass = Counter()
    for values in families.values():
        group = _scores(values)
        gap = group["right"]["all"] - group["left"]["all"]
        family_pass["gain" if gap > 0 else "loss" if gap < 0 else "even"] += 1
    order = Counter("tie" if a["winner"] == "tie" else "first" if a["winner"] == a["first"] else "second"
                    for item in items for a in item.get("orders", ()))
    links = connections.usage(cases, decisions)
    by_kind = {}
    for (kind, mode), values in sorted(links_by_kind.items()):
        by_kind.setdefault(kind, {})[mode] = _scores(values)
    work = worked_steps(cases, decisions)
    reading = passages.contrasts(cases, {
        pos: {side: all(d[side].values()) for side in ("left", "right")} for pos, d in decisions.items()
    })
    return {**_scores(items), "presentation": dict(order), "matched": matched_groups(cases, decisions),
            **({"working": work} if work else {}),
            **({"connection_use": links, "adaptation": connections.adaptation(cases, decisions)} if links else {}),
            **({"by_relationship": by_kind} if by_kind else {}),
            **({"passages": reading} if reading else {}),
            "by_skill": {k: _scores(v) for k, v in sorted(skills.items())},
            "by_repeat": {str(k): _scores(v) for k, v in sorted(repeats.items())},
            "families": dict(family_pass), "stability": family_stability(families),
            "regressions": lost, "improvements": gained, "items": items}


def _twin_counts(cases, pairs):
    """A reader may get one member right by applying the same rule to both."""
    identical, other = 0, 0
    for (ka, a, ok_a), (kb, b, ok_b) in pairs:
        first, second = cases[ka]["probe"], cases[kb]["probe"]
        if (first["question"] != second["question"] or first.get("givens") != second.get("givens")
                or first["answers"] == second["answers"]):
            raise ValueError("Expected a shared problem with two different rules")
        # A shared abstention tells us nothing about which rule the reader used.
        identical += int(None not in a and list(a) == list(b))
        hit_b = not ok_a and outcome(cases[kb], a) == ["correct", "correct"]
        hit_a = not ok_b and outcome(cases[ka], b) == ["correct", "correct"]
        other += int(hit_a or hit_b)
    return {"same_complete_output": identical, "matches_other_rule": other}


def transfer(cases, responses):
    counts, whole, by_family, items = Counter(), 0, defaultdict(list), []
    for (key, rep), reply in sorted(responses.items()):
        case = cases[key]
        verdict = outcome(case, reply)
        counts.update(verdict)
        passed = verdict == ["correct", "correct"]
        whole += passed
        # A source or graph family changes the task while keeping the
        # material fixed. Only rule twins ask the identical application.
        if "evidence" not in case and "chart" not in case and case.get("split") not in passages.SPLITS:
            by_family[case["family"], rep].append((key, reply, passed))
        items.append({"id": key, "repeat": rep, "response": reply, "outcome": verdict})
    pairs = [v for v in by_family.values() if len(v) == 2]
    reading = passages.contrasts(cases, {
        (i["id"], i["repeat"]): {"reader": i["outcome"] == ["correct", "correct"]} for i in items
    })
    types = {}
    for item in items:
        task = cases[item["id"]]
        if task.get("split") in connections.SPLITS and task.get("relationship"):
            scores = types.setdefault(task["relationship"], {}).setdefault(task["skill"], {"n": 0, "whole": 0})
            scores["n"] += 1
            scores["whole"] += item["outcome"] == ["correct", "correct"]
    return {"n": len(items), "values": {k: counts[k] for k in ("correct", "missing", "wrong")},
            **({"by_relationship": types} if types else {}),
            **({"passages": reading} if reading else {}),
            "whole": whole, "pairs": len(pairs), "both": sum(a[2] and b[2] for a, b in pairs),
            "twin_flags": _twin_counts(cases, pairs), "items": items}


def reading_changes(cases, evidence):
    """Use matched rows and keep both controls visible. Never subtract a control score."""
    include = set(evidence) == {"left", "right", "source", "empty"}
    if not include and set(evidence) != {"left", "right"}:
        raise ValueError("Two readings and optionally both controls are required")
    keys = set(evidence["left"])
    if not keys or any(set(side) != keys for side in evidence.values()):
        raise ValueError("Reader results must be paired")
    passed = {name: {k for k in keys if outcome(cases[k[0]], data[k]) == ["correct", "correct"]}
              for name, data in evidence.items()}

    def changes(subset):
        a, b = (passed[side] & subset for side in ("left", "right"))
        return {"n": len(subset), "left": len(a), "right": len(b),
                "gains": sorted(b - a), "losses": sorted(a - b)}

    result = {"all": changes(keys)}
    if include:
        result["source_only"] = changes(passed["source"] - passed["empty"])
        result["without_help"] = changes(passed["empty"])
        result["neither"] = changes(keys - (passed["source"] | passed["empty"]))
    return result
