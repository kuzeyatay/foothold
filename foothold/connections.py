"""Cross-course reasoning. Only the public question and unlabelled pages reach writers."""
from . import dataset

SPLITS = ("link-dev", "link-validation", "link-test")
MODES = ("implicit", "requested", "restricted", "lookup")
RELATIONSHIPS = ("mapping", "application", "contrast", "notation", "construction")
# With the same initials or a different sign convention elsewhere, another
# course can be an attractive distraction. The request decides its role.
LOCAL_FIRST = ("contrast", "notation")
PACK = "0fd5384f0cbcd47479ca7d248d0d09338baa91b448ac91c4241e76b731f86088"


def load(assignments, pages):
    """Each family varies the reader's task while keeping the source collection fixed."""
    tasks = []
    documents = set()
    families = set()
    courses = {}
    for row in assignments:
        group = row["tasks"]
        if len(group) != len(MODES) or {t["skill"] for t in group} != set(MODES):
            raise ValueError("Incomplete set of cross-course controls")
        family, split = group[0]["family"], group[0]["split"]
        if family in families:
            raise ValueError("Duplicate source family")
        families.add(family)
        ids = {p["id"] for p in row["pages"]}
        docs = {p["document"] for p in row["pages"]}
        if documents & docs or any(pages.get(p["id"]) != p or p["split"] != split or
                                   p["channel"] != "local" or not dataset.label(p["course"])
                                   for p in row["pages"]):
            raise ValueError("Wrong source collection")
        documents.update(docs)
        for p in row["pages"]:
            course = " ".join(p["course"].casefold().split())
            if courses.setdefault(course, split) != split:
                raise ValueError("Course shared across splits")
        by_mode = {task["skill"]: task for task in group}
        unprompted = by_mode["implicit"]
        relation = unprompted.get("relationship")
        if relation not in RELATIONSHIPS or any(t.get("relationship") != relation for t in group):
            raise ValueError("Mixed or missing relationship within one family")
        a = unprompted["evidence"]["groups"][0][0]
        b = unprompted["link_page"]
        lookup = by_mode["lookup"]["evidence"]["groups"][0][0]
        if (a not in ids or b not in ids or pages[a]["course"] == pages[b]["course"]
                or any(pages[k]["kind"] != "original" or not pages[k]["text"] for k in (a, b))):
            raise ValueError("Expected originals from two courses in this family")
        home = pages[a]["course"]
        if (lookup not in ids or pages[lookup]["document"] != pages[a]["document"] or
                pages[lookup]["kind"] != "original" or pages[lookup]["course"] != home):
            raise ValueError("The short answer must be in the same original")
        follow = [by_mode[k].get("probe", {}).get("question") for k in ("implicit", "requested")]
        visible = [t["input"]["question"] + "\n" + t["input"]["context"] for t in group]
        if not all(isinstance(q, str) and q.strip() for q in follow) or len(set(follow)) != 2:
            raise ValueError("Expected two distinct changed problems")
        if any(q in s for q in follow for s in visible):
            raise ValueError("A changed question appears in the writing task")
        opening = f"Open course: {home}."
        prompt = next(t["input"]["context"] for t in group if t["skill"] == "implicit")
        if prompt != opening:
            head, mark, excerpt = prompt.partition("\nSelected passage: ")
            if head != opening or not mark or not excerpt.strip() or "\n" in excerpt or len(excerpt) > 640:
                raise ValueError("Malformed selected passage")
        for task in group:
            skill = task["skill"]
            evidence = task["evidence"]
            main_page = lookup if skill == "lookup" else a
            optional = skill == "implicit" and relation not in LOCAL_FIRST
            if (task["family"] != family or task["split"] != split or task["link_page"] != b
                    or task["open_course"] != home or task["input"]["context"] != (opening if skill == "lookup" else prompt)
                    or ("probe" in task) != (skill in ("implicit", "requested"))
                    or evidence["route"] != "local"
                    or evidence["web"] != ("forbidden" if skill == "restricted" else "unnecessary")
                    or evidence["groups"] != ([[a], [b]] if skill == "requested" else [[main_page]])
                    or evidence["related"] != ([b] if optional else [])):
                raise ValueError("Inconsistent task, course or supporting pages")
            tasks.append(task)
    # Public exports must not group siblings by the order of the key.
    cases = dataset.validate(tasks, splits=SPLITS)
    return {k: cases[k] for k in sorted(cases)}


def assess(case, pages, ranked, delivered, within, initial, *, exposed=None):
    """Measure availability, separately from a reviewer's judgment about actual use."""
    home, peer = case["open_course"], case["link_page"]
    primary = case["evidence"]["groups"][0][0]
    others = [k for k in ranked if pages[k]["course"] != home]
    open_pages = set(delivered if exposed is None else exposed) & set(others)
    pair = {primary, peer}
    contrast_only = case["skill"] == "implicit" and case["relationship"] in LOCAL_FIRST
    eligible = case["skill"] == "requested" or peer in case["evidence"]["related"]
    return {
        "mode": case["skill"],
        "relationship": case["relationship"],
        "primary_read": primary in delivered,
        "primary_initial": primary in initial,
        "unrequested_contrast": bool(open_pages) if contrast_only else None,
        "peer_rank": ranked.index(peer) + 1 if eligible and peer in ranked else None,
        "peer_first": bool(others and others[0] == peer) if eligible else None,
        "peer_read": peer in delivered if eligible else None,
        "pair_initial": pair.issubset(initial) if eligible else None,
        "pair_in_budget": pair.issubset(within) if eligible else None,
        "outside_ranked": len(others),
        "outside_read": len(open_pages),
        "other_pages": len(open_pages - ({peer} if eligible else set())),
        "scope_breach": case["skill"] == "restricted" and bool(others),
        "lookup_detour": bool(open_pages) if case["skill"] == "lookup" else None,
    }


def aggregate(rows):
    def counts(key):
        values = [r[key] for r in rows if r[key] is not None]
        return {"yes": sum(values), "n": len(values)}

    result = {k: counts(k) for k in ("primary_read", "primary_initial", "peer_first", "peer_read",
                                     "pair_initial", "pair_in_budget", "lookup_detour", "unrequested_contrast")}
    result.update({k: sum(r[k] for r in rows) for k in
                   ("outside_ranked", "outside_read", "other_pages", "scope_breach")})
    if rows and "peer_cited" in rows[0]:
        result["peer_cited"] = counts("peer_cited")
    return result

# Keep the descriptive label separate from the five marks. One can teach
# the central idea well without invoking another course.
USE = ("none", "mention", "applied", "wrong")
USE_RUBRIC = (
    "\nAfter deciding the five marks and winner, include one extra JSON field, "
    '"connection": ["label for A","label for B"]. Use exactly these labels. '
    "none = no distinct cross-course comparison, even if both use the same basic calculation. "
    "mention = names, cites or alludes to another subject without mapping it. "
    "applied = correctly uses a distinct principle or comparison from another subject, showing "
    "what corresponds and how that explains a result here. A reader should be able to recognize "
    "the mapping without a course title. Showing exactly where it breaks can also qualify. "
    "wrong = makes a false or misleading comparison, including an invalid assumption. "
    "Judge the answer itself. A retrieved page is not a comparison. "
    "Do not favor a connection when optional. A sound mapping can still be out of scope. "
    "Write the reason in plain text without TeX or backslashes so it stays valid JSON."
)


def by_side(labels, first):
    if (not isinstance(labels, list) or len(labels) != 2 or any(x not in USE for x in labels)
            or first not in ("left", "right")):
        raise ValueError("Expected two cross-course labels in presentation order")
    return dict(zip(("left", "right"), labels if first == "left" else reversed(labels)))


def classify(orders):
    if len(orders) != 2 or {r["first"] for r in orders} != {"left", "right"}:
        raise ValueError("Expected both presentation orders")
    marks = [by_side(r.get("connection"), r["first"]) for r in orders]
    return {s: marks[0][s] if marks[0][s] == marks[1][s] else "split" for s in ("left", "right")}


def usage(cases, decisions):
    if not any("connection" in r for d in decisions.values() for r in d.get("orders", ())):
        return {}
    modes = {}
    for (key, _), d in decisions.items():
        if cases[key]["split"] not in SPLITS:
            raise ValueError("Cross-course labels require a link split")
        mode = cases[key]["skill"]
        group = modes.setdefault(mode, {s: dict.fromkeys((*USE, "split", "pass_with_application"), 0)
                                        for s in ("left", "right")})
        for side, mark in classify(d["orders"]).items():
            group[side][mark] += 1
            if mark == "applied" and all(d[side].values()):
                group[side]["pass_with_application"] += 1
    return modes


def adaptation(cases, decisions):
    """Did the same system change its answer appropriately on the same material?"""
    groups = {}
    for (key, rep), decision in decisions.items():
        task = cases[key]
        family = groups.setdefault((task["family"], rep), {})
        mode = task["skill"]
        if task["split"] not in SPLITS or mode not in MODES or mode in family:
            raise ValueError("Expected distinct tasks from one cross-course family")
        marks = classify(decision["orders"])
        family[mode] = {s: (all(decision[s].values()), label) for s, label in marks.items()}

    keys = ("requested", "both_controls", "both_together", "all_four")
    result = {s: dict.fromkeys(keys, 0) for s in ("left", "right")}
    total = 0
    for rows in groups.values():
        if len(rows) != len(MODES):
            continue
        total += 1
        for side, counts in result.items():
            applied = rows["requested"][side] == (True, "applied")
            quiet = all(rows[mode][side] == (True, "none") for mode in ("lookup", "restricted"))
            counts["requested"] += applied
            counts["both_controls"] += quiet
            counts["both_together"] += applied and quiet
            counts["all_four"] += applied and quiet and rows["implicit"][side][0]
    return {"n": total, "incomplete": len(groups) - total, **result}
