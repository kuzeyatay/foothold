"""Pairs of reading questions that change one thing on a page at a time."""
from collections import defaultdict
from hashlib import sha256
from importlib.resources import files

from . import dataset

SPLITS = ("passage-dev", "passage-validation", "passage-test")
PACK = "9280c4c3f14473575e48696f2a9cca4695740a6e2fa7a1a466a4520581ca25fd"
CONDITIONS = ("quiet", "nearby", "shift", "specific")
FIELDS = {"split", "family", "title", "highlight", "adjacent", "neutral", "question",
          "target", "probe", "switched", "other", "explicit"}
CONTRASTS = (("quiet", "nearby"), ("nearby", "shift"), ("nearby", "specific"))


def tasks(row):
    if set(row) != FIELDS or row["split"] not in SPLITS:
        raise ValueError("Unknown reading fields or split")
    for name in FIELDS - {"probe"}:
        value = dataset.text(row[name], name)
        if value.strip() != value or any(t in value for t in ("<mark>", "</mark>", "\n", "\r")):
            raise ValueError(f"Bad selection boundary in {name}")
    selected, story = row["highlight"], row["adjacent"]
    if len({selected, story, row["neutral"]}) != 3 or row["other"] == row["question"]:
        raise ValueError("The selection, adjacent material and control must be distinct")
    probe = row["probe"]
    if not isinstance(probe, dict) or set(probe) != {"question", "answers"}:
        raise ValueError("Expected a changed question with two answers")
    dataset.text(probe["question"], "changed question")
    for skill in CONDITIONS:
        neighbor = row["neutral"] if skill == "quiet" else story
        first, second = (selected, f"<mark>{neighbor}</mark>") if skill == "shift" else (
            f"<mark>{selected}</mark>", neighbor)
        question = row["other"] if skill == "specific" else row["question"]
        context = f'Page 18 · {row["title"]}\n\n{first}\n\n{second}'
        if probe["question"] in question + "\n" + context:
            raise ValueError("Changed question visible to writer")
        task = {"id": "f-" + dataset.fingerprint([question, context])[:12],
                "split": row["split"], "family": row["family"], "skill": skill,
                "input": {"question": question, "context": context}}
        if skill == "specific":
            task.update(requirement=row["explicit"], pitfall="Respect the explicit question even when it points outside the highlight.")
        elif skill == "shift":
            task.update(requirement=row["switched"], pitfall="Explain the highlighted passage. Distinguish facts from plausible guesses.")
        else:
            task.update(requirement=row["target"], probe=probe,
                        pitfall="An anecdote or paraphrase can leave the reasoning implicit. Use context only where it helps.")
        yield task


def validate(rows):
    cases, seen, sources, problems = [], set(), set(), set()
    for row in rows:
        siblings = list(tasks(row))
        source = {row[key] for key in ("highlight", "neutral", "adjacent")}
        problem = row["probe"]["question"]
        if row["family"] in seen or source & sources or problem in problems:
            raise ValueError("Repeated family, paragraph or changed problem")
        seen.add(row["family"])
        sources.update(source)
        problems.add(problem)
        cases.extend(siblings)
    return dataset.validate(cases, SPLITS)


def load():
    raw = files("foothold").joinpath("passages.jsonl").read_bytes()
    if sha256(raw).hexdigest() != PACK:
        raise ValueError("Reading material has changed")
    return validate(dataset.lines(raw.decode("utf8")))


def contrasts(cases, results):
    """Use matched questions only. Each result supplies a pass bit per system."""
    groups = defaultdict(dict)
    for (key, repeat), scores in results.items():
        c = cases[key]
        if c.get("split") in SPLITS:
            groups[c["family"], repeat][c["skill"]] = scores
    rows = []
    for start, end in CONTRASTS:
        matched = [(g[start], g[end]) for g in groups.values() if start in g and end in g]
        if not matched:
            continue
        row = {"from": start, "to": end, "pairs": len(matched)}
        for system in matched[0][0]:
            a = sum(x[system] for x, _ in matched)
            b = sum(y[system] for _, y in matched)
            both = sum(x[system] and y[system] for x, y in matched)
            row[system] = {"first": a, "second": b, "both": both, "lost": a - both, "gained": b - both}
        rows.append(row)
    return rows
