"""Offline, script-free report. Recheck case membership and recompute summaries."""
from html import escape

from . import connections, curves, dataset, measurement, passages, review
from .style import CSS

NAMES = {"left": "Baseline", "right": "Candidate", "tie": "Tie", "split": "Disagreement",
         "source": "Source", "empty": "No explanation"}
SIDES = ("left", "right")
LABELS = ("Answer", "Correctness", "Grounding", "Reasoning", "Scope and clarity", "All five")


def fmt(value):
    if value is None:
        return "—"
    return f"{value:,}" if type(value) is int else escape(str(value))


def table(label, headings, rows):
    cells = "".join(f'<th scope="col">{escape(h)}</th>' for h in headings)
    body = "".join(f'<tr><th scope="row">{fmt(k)}</th>'
                   + "".join(f"<td>{fmt(v)}</td>" for v in values) + "</tr>" for k, *values in rows)
    return (f'<div tabindex="0" class="scroll"><table aria-label="{escape(label)}">'
            f"<thead><tr>{cells}</tr></thead><tbody>{body}</tbody></table></div>")


def read(path, command):
    result = dataset.decode(path.read_text("utf-8-sig"))
    m = result["manifest"]
    from . import library
    base = curves.PACK if m.get("split") in curves.SPLITS else dataset.PACK
    if m.get("split") in passages.SPLITS:
        base = passages.PACK
    expected = library.pack_id(m["split"]) if m.get("split") in library.ALL_SPLITS else base
    if m["pack"] != expected or m["command"] != command:
        raise ValueError(f"Expected a {command} result for this question pack")
    return result, m


def indexed(items, cases, repeats):
    slots = review.expected_slots(cases, repeats)
    rows = {(r["id"], r["repeat"]): r for r in items}
    if set(rows) != set(slots) or len(rows) != len(items):
        raise ValueError("Review items do not match the selected cases and repeats")
    return rows


def attach(paths, cases, samples, repeats):
    if not any(paths):
        return {}
    if not all(paths):
        raise ValueError("Include both answer files or neither")
    files = [dataset.read_answers(p, cases) for p in paths]
    if any(review.check_coverage(cases, a) != repeats for a in files) or samples != dataset.digests(files):
        raise ValueError("Answer files or their order differ from the comparison")
    return dict(zip(SIDES, files))


def probes(paths, cases, m):
    if not any(paths):
        return {}, ""
    if not all(paths[:2]) or bool(paths[2]) != bool(paths[3]):
        raise ValueError("Include both probes and, optionally, both controls")
    relevant = {k: v for k, v in cases.items() if "probe" in v}
    found, rows, settings, twins = {}, [], set(), []
    adjacent = []
    comparisons = {}
    for i, path in enumerate(paths):
        if not path:
            continue
        name = ("left", "right", "empty", "source")[i]
        result, p = read(path, "probe")
        samples = [m["samples"][i]] if i < 2 else []
        if (any(m[k] != p[k] for k in ("ids", "split", "repeats"))
                or p["mode"] != ("answer" if i < 2 else name) or p["samples"] != samples):
            raise ValueError("Reader inputs do not match the comparison")
        settings.add(tuple(p[k] for k in ("shared", "model", "effort", "endpoint_digest", "chatmock")))
        items = indexed(result["items"], relevant, m["repeats"])
        replies = {k: review.responses(dataset.compact(v["response"])) for k, v in items.items()}
        values = measurement.transfer(relevant, replies)
        found[name] = replies
        for kind, modes in values.get("by_relationship", {}).items():
            for mode, count in modes.items():
                comparisons.setdefault((kind, mode), {})[name] = f'{count["whole"]}/{count["n"]}'
        for contrast in values.get("passages", ()):
            counts = contrast["reader"]
            adjacent.append([NAMES[name], contrast["pairs"], counts["first"], counts["second"],
                             counts["both"], counts["lost"], counts["gained"]])
        v = values["values"]
        pairs = f'{values["both"]}/{values["pairs"]}' if values["pairs"] else None
        if values["pairs"]:
            flags = values["twin_flags"]
            twins.append([NAMES[name], values["pairs"], values["both"],
                          flags["same_complete_output"], flags["matches_other_rule"]])
        rows.append([NAMES[name], f'{values["whole"]}/{values["n"]}', pairs, v["missing"], v["wrong"],
                     result["evaluator"]["calls"], result["evaluator"].get("rejected", {}).get("calls", 0),
                     total(result["evaluator"], "total")])
    if len(settings) != 1:
        raise ValueError("Use the same reader, settings and givens for all conditions")
    shared, model, *_ = next(iter(settings))
    blurb = "Shared facts included." if shared else "No shared facts."
    desc = f'<p>{escape(model)} tried each changed problem. {blurb} A full pass needs both answers. ' \
           'A twin pass needs both problems with different rules. Missing and wrong count individual parts. '
    desc += 'Calls and tokens include rejected replies where recorded.</p>'
    headers = ("Evidence", "Full", "Twins", "Missing", "Wrong", "Calls", "Rejected", "Reader tokens")
    change = measurement.reading_changes(relevant, found)
    labels = {"all": "All changed problems", "source_only": "Solved with source only",
              "without_help": "Solved without help", "neither": "Missed under both controls"}
    moves = [[labels[k], v["n"], v["left"], v["right"], len(v["gains"]), len(v["losses"])]
             for k, v in change.items()]
    note = '<h3>Where did the reader improve?</h3>' + table(
        "Reader changes", ("Problems", "Count", "Base", "New", "Gained", "Lost"), moves)
    if "source_only" in change:
        note += ('<p class="muted">The second row counts problems solved with the source and missed '
                 'without help. A reader can guess or supply a missing step. These controls describe '
                 'this run, and results can change with the reader.</p>')
    if comparisons:
        note += ('<h3>Which ideas could the reader use?</h3>'
                 '<p>Open and requested answers face different changed problems. Compare systems '
                 'within the same row. A pass requires both results.</p>' +
                 table("Changed problem by relationship",
                       ["Relationship", "Request", *[NAMES[s] for s in found]],
                       [[kind, mode, *[results[s] for s in found]]
                        for (kind, mode), results in sorted(comparisons.items())]))
    if adjacent:
        note += ('<h3>Could the reader still apply the idea?</h3>'
                 '<p>Each pair uses the same changed problem. Only the paragraph beside the highlight changes. '
                 'Lost and gained refer to the change from neutral text to the nearby story.</p>'
                 + table("Reader results with a nearby story",
                         ("Evidence", "Pairs", "Neutral", "Story", "Both", "Lost", "Gained"), adjacent))
    if twins:
        note += ('<h3>Did the rule make a difference?</h3>'
                 '<p>Each pair asks the same new question under two different rules. '
                 'The last two columns flag pairs for inspection. A reader can give the same two '
                 'values despite the rule change, or give an incorrect result that exactly fits '
                 'the other rule. The columns can overlap. Missing values never count as matches.</p>'
                 + table("Sensitivity to a changed rule",
                         ("Evidence", "Pairs", "Both right", "Same output", "Fits other rule"), twins))
    evidence = {"data": found, "shared": shared, "losses": set(change["all"]["losses"])}
    return evidence, '<h2 id="apply">Changed problems</h2>' + desc + table("Transfer", headers, rows) + note


def total(side, field, stat="sum"):
    return (side.get(field) or {}).get(stat)


def terminology_table(scores):
    if not scores:
        return ""
    rows = [[label, scores["n"], *[scores[s][k] for k in
             ("together", "separate", "short_only", "full_only", "neither")]]
            for s, label in (("left", "Base"), ("right", "New"))]
    return ('<h2>Could the reader unpack the abbreviation?</h2>'
            '<p>Each entry checks one known short form in one answer. Together counts the full name in '
            'parentheses beside the first use or the reverse. Separate means both appear elsewhere or '
            'use different punctuation. Plain words may work just as well. These text matches never '
            'change the grades.</p>'
            + table("First use", ["Version", "Checks", "Together", "Separate", "Short only",
                                  "Full only", "Neither"], rows))


def connection_table(scores):
    if not scores.get("connection_use"):
        return ""
    rows = []
    for mode, sides in scores["connection_use"].items():
        for side in SIDES:
            counts = sides[side]
            rows.append([mode, NAMES[side], *[counts[k] for k in
                         (*connections.USE, "split", "pass_with_application")]])
    joint = scores.get("adaptation")
    panel = ""
    if joint and joint["n"]:
        combined = [[NAMES[s], joint["n"], *[joint[s][k] for k in
                     ("requested", "both_controls", "both_together", "all_four")]] for s in SIDES]
        panel = (table("Did the answer change with the question?",
                       ["System", "Complete sets", "Applied on request", "Both controls",
                        "Both together", "All four"], combined) +
                 '<p>Each set uses one topic and one attempt. The requested comparison must work. '
                 'The local-only and single-fact answers must pass without a cross-course comparison. '
                 '“Both together” requires those three successes on the same topic. “All four” also '
                 'requires the open answer to pass, with or without a connection. All counts require '
                 'all five marks on the relevant answers. Incomplete sets are excluded.</p>')
    if scores.get("by_relationship"):
        checks = []
        for relation, modes in sorted(scores["by_relationship"].items()):
            for mode, score in modes.items():
                checks.append([relation, mode, score["n"], score["left"]["all"], score["right"]["all"],
                               score["left"]["bridge"], score["right"]["bridge"],
                               *[score["verdicts"][key] for key in ("right", "left", "tie", "split")]])
        panel += (table("Where did the explanation improve?",
                        ["Relationship", "Request", "Pairs", "Base full", "New full", "Base link",
                         "New link", "Wins", "Losses", "Ties", "Split"], checks) +
                  '<p>Link counts the reasoning that makes the answer follow. A direct answer can '
                  'earn it without teaching another topic. Wins require agreement in both orders.</p>')
    return (panel + table("How did each answer use the other course?",
                  ["Request", "System", "None", "Mention", "Applied", "Wrong",
                   "Disagreement", "Applied and passed"], rows) +
            '<p>A mention names a connection. An application shows how it works here. '
            'Both reviews must agree on the category. The last column also requires all five marks. '
            'An open question can merit full marks without a comparison. A correct comparison can '
            'still be a detour. These judgments cannot tell which source caused an answer.</p>')


def working_table(scores):
    rows = scores.get("working")
    if not rows:
        return ""
    cells = [[kind, g["n"], g["left"]["supported"], g["right"]["supported"],
              g["left"]["correct_without_step"], g["right"]["correct_without_step"],
              len(g["gained"]), len(g["lost"])] for kind, g in rows.items()]
    return ('<h2>Could the reader see how it works?</h2>'
            '<p>Supported explanations passed correctness, grounding and reasoning in both orders. '
            'The two gap columns count replies that passed correctness but missed the decisive step. '
            'A correct conclusion can still leave out the calculation. Short delivery tasks are scored separately.</p>'
            + table("Worked steps", ["Task", "Pairs", "Base supported", "New supported", "Base gaps",
                                     "New gaps", "Gained", "Lost"], cells))


def passage_table(scores):
    changes = {("quiet", "nearby"): "Add the story", ("nearby", "shift"): "Move the highlight",
               ("nearby", "specific"): "Change the question"}
    rows = []
    for result in scores.get("passages", ()):
        for side in SIDES:
            data = result[side]
            rows.append([changes[result["from"], result["to"]], NAMES[side], result["pairs"],
                         data["first"], data["second"], data["both"], data["lost"], data["gained"]])
    if not rows:
        return ""
    return ('<h3>Did the reply follow the reader?</h3>'
            '<p>Each row compares two questions within one system. First replace a neutral paragraph with '
            'a story. Keeping the story on the page, move the highlight or ask a different question. '
            'Lost counts a full pass on the first task followed by a miss on the second. '
            'Gained counts the reverse. Pairs share questions.</p>'
            + table("Reading contrasts", ("Change", "System", "Pairs", "First", "Second", "Both", "Lost", "Gained"),
                    rows))


def contrast_table(matched):
    labels = {"context": "Same material, different requests", "question": "Same request, different material"}
    data = [[labels[k], r["n"], r["left"], r["right"], r["gained"], r["lost"]]
            for k, r in matched.items() if r["n"]]
    if not data:
        return ""
    return ('<h3>Did the answer adapt?</h3>'
            '<p>Every answer in a group must pass all five checks. Each group holds one input fixed '
            'within a topic and a repetition. Empty context never creates a match. Rows may overlap.</p>'
            + table("Matched changes", ("Held fixed", "Groups", "Base", "New", "Gained", "Lost"), data))


def agreement(cases, decisions, evidence):
    if not evidence:
        return ""
    rows = []
    for side in SIDES:
        counts = [0, 0, 0, 0]
        for pos, answer in evidence["data"][side].items():
            passed = all(decisions[pos][side].values())
            solved = review.outcome(cases[pos[0]], answer) == ["correct", "correct"]
            counts[2*int(not passed) + int(not solved)] += 1
        rows.append([NAMES[side], *counts])
    return ('<h3>Did the reviewer and reader agree?</h3>'
            '<p>Review only means the reply passed all five checks and the reader missed at least one part. '
            'Reader only means the reverse. Neither outcome on its own identifies the cause.</p>'
            + table("Review and application", ("System", "Both", "Review only", "Reader only", "Neither"), rows))


def reading_length(items, files):
    if not files:
        return ""
    lengths = {}
    for pos in items:
        a, b = (files[s][pos]["text"].strip() for s in SIDES)
        if a and b:
            lengths[pos] = (len(a), len(b))
    if not lengths:
        return ""

    rows = []
    for label, subset in (("Text on both sides", lengths),
                          ("Both passed", [p for p in lengths if all(
                              all(items[p][s].values()) for s in SIDES)])):
        if not subset:
            continue
        base, new = (measurement.distribution([lengths[p][i] for p in subset]) for i in (0, 1))
        decisive = [p for p in subset if items[p]["winner"] in SIDES and lengths[p][0] != lengths[p][1]]
        more = sum(items[p]["winner"] == ("right" if lengths[p][1] > lengths[p][0] else "left")
                   for p in decisive)
        rows.append([label, len(subset), base["p50"], new["p50"], base["p95"], new["p95"],
                     more, len(decisive) - more])
    return ('<h3>Did the reviewer favor longer replies?</h3>'
            '<p>Lengths count characters including markup, excluding figure observations. '
            'The last two columns count decisions agreed in both orders when text lengths differed. '
            'Both passed means each reply met all five checks. Length can vary with substance.</p>'
            + table("Length and preference",
                    ("Selection", "Pairs", "Base p50", "New p50", "Base p95", "New p95",
                     "Longer won", "Shorter won"), rows))


def costs(cost, judge):
    rows = []
    for key, title in (("input", "Input"), ("cached", "Cached input"), ("uncached", "Uncached input"),
                       ("output", "Output"), ("reasoning", "Reasoning"), ("total", "Total tokens"),
                       ("tool_calls", "Tool calls"), ("retrieved_estimate", "Retrieved (est.)"),
                       ("elapsed_ms", "Latency (ms)")):
        a, b = (cost[s] for s in SIDES)
        rows.append([title, total(a, key), total(b, key), cost["all"]["larger"].get(key),
                     *(total(side, key, p) for p in ("p50", "p95") for side in (a, b))])
    headers = ("Measure", "Base sum", "New sum", "Larger", "Base p50", "New p50", "Base p95", "New p95")
    out = ['<h2 id="usage">Measured costs</h2>',
           '<p>Larger counts requests where the candidate used more. Cached tokens are included in input '
           'and reasoning in output. A dash means unreported or unavailable.</p>',
           table("Writer costs", headers, rows)]
    if "threads" in cost:
        t = cost["threads"]
        out.append(f'<p>Complete fixed pairs {fmt(t["complete"])} · Incomplete pairs excluded '
                   f'{fmt(t["partial"])}. Total tokens across both turns went from {fmt(total(t, "left"))} '
                   f'to {fmt(total(t, "right"))}.</p>')
        out.append(table("Costs by turn", ("Turn", "Count", "Δ input", "Δ output", "Δ total", "Larger total"),
                         [[title, cost[k]["n"], *(total(cost[k]["delta"], key) for key in ("input", "output", "total")),
                           cost[k]["larger"]["total"]]
                          for k, title in (("first", "Initial or standalone"), ("follow", "Follow-up"))]))
        out.append('<p class="muted">Each change is the candidate sum minus the baseline sum, in tokens.</p>')
    if len(cost.get("by_skill", {})) > 1:
        data = [[skill, d["n"], *(total(d["delta"], k) for k in ("input", "output", "total")),
                 d["larger"]["input"], d["larger"]["total"]] for skill, d in cost["by_skill"].items()]
        out.append('<h3>Token changes by task</h3><p>Positive values mean the candidate used more tokens. '
                   'The last two columns count requests.</p>' + table(
                       "Costs by task", ("Skill", "Pairs", "Δ input", "Δ output", "Δ total", "Larger input", "Larger total"),
                       data))
    for metric, rows in cost.get("increases", {}).items():
        if not rows:
            continue
        title = "Input" if metric == "input" else "Total"
        out.append(f'<h3>{title} increases</h3>' + table(
            title + " increases", ("Question", "Repeat", "Base", "New", "Increase"),
            [[r[k] for k in ("id", "repeat", "left", "right", "delta")] for r in rows[:5]]))
        if len(rows) > 5:
            out.append(f'<p class="muted">Showing the largest five of {len(rows)} observed increases. '
                       'The comparison JSON lists all of them.</p>')
    if cost["flags"]:
        out.append('<p class="warn">Check ' + ", ".join(escape(x) for x in cost["flags"]) + ".</p>")
    out.append(f'<p class="muted">Separate review cost of {fmt(judge["calls"])} calls and '
               f'{fmt(total(judge, "total"))} tokens. No projected savings from future turns.</p>')
    if judge.get("rejected"):
        rejected = judge["rejected"]
        out.append(f'<p>Included in review cost but excluded from scoring '
                   f'· {fmt(rejected["calls"])} rejected · {fmt(total(rejected, "total"))} tokens.</p>')
    return "".join(out)


def paragraph(title, text):
    return f"<h3>{escape(title)}</h3><pre>{escape(text)}</pre>" if text else ""


def paired_evidence(cases, decisions, traces, details, evidence):
    """Separate changed reading from changed answers on the same reading."""
    from .discovery import reading_sequence
    groups = {}
    for pos, choice in decisions.items():
        a, b = [details[s][pos][0] for s in SIDES]
        if not a["required"]:
            continue
        # Count the pages actually sent, including later deliveries. Each
        # answer depends on all of them, even after the measurement budget.
        full = (a["read"] == a["required"], b["read"] == b["required"])
        if reading_sequence(traces[0][pos]) == reading_sequence(traces[1][pos]):
            key = "Same pages, complete" if full[0] else "Same pages, incomplete"
        else:
            key = {(True, True): "Different, both complete", (True, False): "Baseline alone complete",
                   (False, True): "Candidate alone complete", (False, False): "Different, both incomplete"}[full]
        g = groups.setdefault(key, dict(pairs=0, gains=0, losses=0, both=0, neither=0,
                                        probes=0, gained=0, lost=0))
        g["pairs"] += 1
        passed = [all(choice[s][k] for k in ("correct", "grounded", "bridge")) for s in SIDES]
        g["gains"] += int(not passed[0] and passed[1])
        g["losses"] += int(passed[0] and not passed[1])
        g["both" if passed[0] else "neither"] += int(passed[0] == passed[1])
        if evidence and pos in evidence["data"]["left"]:
            solved = [review.outcome(cases[pos[0]], evidence["data"][s][pos]) == ["correct", "correct"]
                      for s in SIDES]
            g["probes"] += 1
            g["gained"] += int(not solved[0] and solved[1])
            g["lost"] += int(solved[0] and not solved[1])
    return groups


def source_report(args, cases, files, manifest, decisions, evidence=None):
    """Recompute from primary traces, including any controls and budget overruns."""
    from . import discovery, library
    paths = [getattr(args, name + "_trace", None) for name in SIDES]
    if not any(paths):
        if "traces" in manifest:
            return "<p>Reviewers saw each writer’s retrieved passages. Add both traces to inspect them.</p>", {}
        return "", {}
    if not all(paths) or manifest["split"] not in library.ALL_SPLITS:
        raise ValueError("Source reporting needs both traces and a library comparison")
    pages = library.partition(library.catalogue(manifest["split"]), manifest["split"])
    records = [discovery.load(p, cases, pages)[0] for p in paths]
    if "traces" in manifest and dataset.digests(records) != manifest["traces"]:
        raise ValueError("Source records differ from the comparison")
    budget = getattr(args, "budget", library.DEFAULT_BUDGET)
    reports = {}
    details = {}
    for side, rows in zip(SIDES, records):
        if set(rows) != set(decisions):
            raise ValueError("Traces must match all comparison slots")
        result = discovery.score(cases, rows, pages, budget, files.get(side))
        reports[side] = result["all"]
        details[side] = {}
        for row in result["items"]:
            pos = row["id"], row["repeat"]
            seen = [library.passage(p, document=manifest["split"] in library.PACKET_SPLITS + library.LINK_SPLITS)
                    for p in discovery.observed_pages(rows[pos], pages)]
            missing = []
            for item in row["links"]:
                if item["state"] == "in_budget":
                    continue
                status = {"absent": "Outside search results", "unread": "Found but never read",
                          "partial": "Only an excerpt reached the writer",
                          "over_budget": "Read after budget ran out"}[item["state"]]
                missing.append(status + "\n" + "\n  or\n".join(
                    library.passage(pages[k]) for k in item["alternatives"]))
            details[side][pos] = (row, seen, missing)
    out = ['<h2>Did the system find the right sources?</h2>',
           f'<p>The first {fmt(budget)} passage tokens count toward coverage. Each required link is a '
           'fact or step supported by one of the accepted originals. Search listings count for rank. '
           'Coverage requires a complete page. Repeated passages spend the budget again.</p>']
    if any(m["partial_reads"] for m in reports.values()):
        out.append('<p>Each excerpt costs a full page against this fixed retrieval budget. '
                   'This upper bound is separate from actual model usage. '
                   'The reading record shows only what reached each writer. Grading references stay separate.</p>')
    if "traces" not in manifest:
        out.append('<p class="warn">The reviewers did not see these traces. The report checks them separately.</p>')
    rows = []
    for side, m in reports.items():
        rows.append([NAMES[side], m["required"], m["hits_at_1"], m["hits_at_3"], m["hits_at_5"],
                     m["read"], m["read_in_budget"], m["complete_in_budget"]["yes"], m["complete_in_budget"]["n"]])
    out.append(table("Retrieval", ["System", "Links", "Top 1", "Top 3", "Top 5", "Read", "In budget",
                                   "All in budget", "Tasks with links"], rows))
    out.append(table("Where did evidence go missing?", ["System", "Missing from results",
                      "Found but unread", "Excerpt only", "Delivered late", "Within budget"],
                     [[NAMES[s], *[m["links"][k] for k in ("absent", "unread", "partial", "over_budget", "in_budget")]]
                      for s, m in reports.items()]))
    rows = []
    for side, m in reports.items():
        a = m["activation"]
        rows.append([NAMES[side], a["initially_complete"]["yes"], a["gap_closed"]["n"], a["gap_closed"]["yes"],
                     a["fanout_tasks"], a["fanout_calls"], a["untagged_actions"]])
    out.append(table("Did a later search close the gap?", ["System", "Complete initially", "Started short",
                      "Became complete", "Tasks with fan-out", "Fan-out calls", "Untagged actions"], rows))
    out.append(table("First delivery within budget", ["System", "Automatic", "Direct tool", "Fan-out", "Unknown"],
                     [[NAMES[s], *[m["first_delivery"][k] for k in ("auto", "direct", "fanout", "unknown")]]
                      for s, m in reports.items()]))
    out.append('<p>Each link counts once. Two channels from one fan-out count as one call. '
               'Untagged actions can hide additional calls. Frequency alone earns no credit.</p>')
    out.append(table("Evidence beyond the initial pages", ["System", "Extra reads", "Repeats",
                                                            "Events adding support", "New links"],
                     [[NAMES[s], *[m["added_evidence"][k] for k in ("additional_reads", "repeated_reads",
                                                                 "events_adding_support", "links_added")]]
                      for s, m in reports.items()]))
    out.append('<p>A new link requires a delivered original that fills a missing part of the question. '
               'This table includes late reads. An extra read can also serve to verify a fact.</p>')
    if all("connections" in m for m in reports.values()):
        rows = []
        for side, m in reports.items():
            c = m["connections"]
            counts = [f'{c[k]["yes"]}/{c[k]["n"]}' if c[k]["n"] else "—"
                      for k in ("peer_first", "peer_read", "pair_initial", "pair_in_budget",
                                   "lookup_detour", "unrequested_contrast")]
            rows.append([NAMES[side], *counts, c["scope_breach"]])
        out.append(table("Did the right connection reach the writer?",
                         ["System", "First other result", "Other page read", "Both initially",
                          "Both within budget", "Lookup detours", "Other course on local task",
                          "Scope violations"], rows))
        out.append('<p>Eligible pairs include explicit comparisons and open questions with a useful '
                   'second course. Open questions with colliding names or conventions have no designated '
                   'second source. A detour counts any outside page received on these or a lookup. '
                   'A restricted search crosses the boundary even if it returns only a title.</p>')
    if all("selection" in m for m in reports.values()):
        out.append(table("Selected documents", ["System", "Selected pages read", "Other pages read",
                                                "Missing links in selection", "Found elsewhere"],
                         [[NAMES[s], *[m["selection"][k] for k in ("selected_read", "outside_selection",
                                                                   "selection_gaps", "selection_gaps_filled")]]
                          for s, m in reports.items()]))
    out.append(table("Passage cost", ["System", "Tokens", "Off target", "Repeated", "Over budget",
                                      "Retrieval p50 (ms)", "Retrieval p95 (ms)"],
                     [[NAMES[side], m["source_tokens"], m["off_target_tokens"], m["duplicate_tokens"],
                       m["over_budget"], (m["latency_ms"] or {}).get("p50"), (m["latency_ms"] or {}).get("p95")]
                      for side, m in reports.items()]))
    out.append('<p>Source cost covers passage text only. Provider totals appear below. Blocked attempts '
               'stay separate from actual searches. Exposure counts queries containing a test identifier.</p>')
    out.append(table("Routing", ["System", "Scope fit", "Unnecessary lookups", "Extra public", "Missed public",
                                 "Blocked", "Out of scope", "Exposed"],
                     [[NAMES[side], m["scope_fit"]["yes"], m["unnecessary_lookup"], m["extra_public"],
                       m["missing_public"], m["blocked"], m["boundary_violation"], m["exposed_queries"]]
                      for side, m in reports.items()]))
    if files:
        rows = []
        for s, m in reports.items():
            a = m["attribution"]
            rows.append([NAMES[s], a["document_links"], a["links_cited"], a["unread_citations"],
                         a["invalid_pages"], a["spans_verified"], a["quoted_spans"],
                         a["bound_quotes"], a["misattributed_quotes"],
                         a["required_quote"]["yes"], a["required_quote"]["n"]])
        out += ['<p>Document credit is broader than a precise page reference. A correct citation cannot '
                'establish that the writer understood the step. Literal answers may omit citations.</p>',
                table("Attribution", ["System", "Document links", "Page links", "Unread", "Invalid page",
                                      "Exact spans", "Quoted spans", "Inline credits", "Wrong credit",
                                      "Quote tasks passed", "Quote tasks"], rows)]
    rows = []
    for side in SIDES:
        counts = [0, 0, 0, 0]
        for pos, (row, _, _) in details[side].items():
            if row["complete_in_budget"] is None:
                continue
            explained = all(decisions[pos][side][k] for k in ("correct", "grounded", "bridge"))
            counts[2 * int(not row["complete_in_budget"]) + int(not explained)] += 1
        rows.append([NAMES[side], *counts])
    out.append('<h3>What happened after retrieval?</h3><p>Found means all evidence fit the budget. '
               'Explained means the reply passed correctness, grounding and reasoning in both orders.</p>')
    out.append(table("Evidence and explanation", ["System", "Both", "Found only", "Explained only", "Neither"], rows))
    paired = paired_evidence(cases, decisions, records, details, evidence)
    if paired:
        out.append('<h3>Did better access lead to a better explanation?</h3>'
                   '<p>Here completeness includes late reads. Same pages requires the same sequence, '
                   'including exact excerpts and repeats. Wording, tools and other context may still differ. Each gain '
                   'is a candidate pass following a baseline miss. A loss is the reverse. '
                   'The reader needs both parts of the changed problem. These comparisons describe '
                   'associations and cannot establish a cause.</p>')
        out.append(table("Paired evidence and application",
                         ["Pages delivered", "Pairs", "Both explained", "Neither", "Gains", "Losses",
                          "Reader pairs", "Reader gains", "Reader losses"],
                         [[key, g["pairs"], g["both"], g["neither"], g["gains"], g["losses"],
                           g["probes"], g["gained"] if g["probes"] else None,
                           g["lost"] if g["probes"] else None] for key, g in sorted(paired.items())]))
    return "".join(out), details


def given_material(case):
    text = case["input"]["context"]
    if case.get("split") not in passages.SPLITS:
        return paragraph("Given material", text)
    before, excerpt = text.split("<mark>")
    selected, after = excerpt.split("</mark>")
    return (f"<h3>Given material</h3><pre>{escape(before)}<mark>{escape(selected)}</mark>"
            f"{escape(after)}</pre>")


def detail(pos, c, r, answers, transfers, sources=None):
    key, rep = pos
    win = r["winner"]
    before, after = (all(r[s].values()) for s in SIDES)
    change = " · lost pass" if before and not after else " · new pass" if after and not before else ""
    missed_probe = pos in transfers.get("losses", set())
    if missed_probe:
        change += " · reader regression"
    tone = "warn" if missed_probe or before and not after else "good" if after and not before else ""
    label = escape(NAMES[win] + change)
    out = [f'<details><summary><span class="badge {tone}">{label}</span>',
           escape(c["input"]["question"]), '</summary>',
           f'<small>{escape(key)} · {escape(c["skill"])} · repeat {fmt(rep)}</small>',
           given_material(c), '<div class="grid answers">']
    for s in SIDES:
        missed = [t for k, t in zip(review.DIMENSIONS, LABELS) if not r[s][k]]
        out.append(f'<div><h3>{NAMES[s]}</h3>')
        if "connection" in r["orders"][0]:
            out.append(paragraph("Cross-course comparison", connections.classify(r["orders"])[s]))
        if missed:
            out.append('<p class="warn">Check ' + ", ".join(missed) + "</p>")
        else:
            out.append('<p class="good">All five passed</p>')
        if answers:
            value = answers[s][pos]
            out.append("<pre>" + escape(value["text"]) + "</pre>")
            out.append(paragraph("Visible figure details", value.get("observations")))
            out.append(f'<p><small>{fmt(measurement.counters(value)["total"])} tokens</small></p>')
        if sources:
            score, passages, missed_links = sources[s][pos]
            out.append(f'<small>Required links in budget {fmt(score["read_in_budget"])} of {fmt(score["required"])}'
                       f' · {fmt(score["source_tokens"])} passage tokens · {fmt(score["public_calls"])} public actions</small>')
            if passages:
                out.append('<details><summary>Read the retrieved passages</summary><pre>' +
                           escape("\n\n".join(passages)) + '</pre></details>')
            if missed_links:
                out.append('<details><summary>Inspect missing evidence</summary><pre>' +
                           escape("\n\n".join(missed_links)) + '</pre></details>')
        out.append("</div>")
    out += ['</div><div class="review">', paragraph("What mattered", c["requirement"])]
    for i, reason in enumerate(r["reasons"]):
        first = "right" if review.right_first(key, rep) != bool(i) else "left"
        other = "left" if first == "right" else "right"
        verdict = NAMES[r["orders"][i]["winner"]]
        out.append(paragraph(f'A = {NAMES[first]} · B = {NAMES[other]} · Verdict {verdict}', reason))
    if transfers and "probe" in c:
        probe = c["probe"]
        if transfers["shared"]:
            out.append(paragraph("Shared facts", probe.get("givens")))
        out.append(paragraph("Changed problem", probe["question"]))
        out.append(paragraph("Expected", dataset.compact(probe["answers"])))
        for name, replies in transfers["data"].items():
            out.append(paragraph(NAMES[name], dataset.compact(replies[pos])))
    out.append("</div></details>")
    return "".join(out)


def stability(summary):
    def points(x):
        return f"{100*x:+.1f}" if abs(x) >= .0005 else "0.0"

    def span(pair):
        return " to ".join(points(n) for n in pair) if pair else None

    stats = []
    for k, title in (("full_pass", "Full pass rate"), ("preference", "Wins minus losses")):
        change = summary[k]
        stats.append([title, points(change["mean"]), span(change["omit_one"]), span(change["middle_95"])])
    desc = (f'<h3>How much does the topic matter?</h3><p>Each of the {fmt(summary["n"])} families '
            'gets equal weight. Changes are in percentage points. Positive values favor the candidate.</p>')
    if summary["draws"]:
        note = (f'The middle 95% covers {fmt(summary["draws"])} resamples of these families. '
                'Repetitions of the same topic stay together. This checks sensitivity to the mix of questions.')
    else:
        note = 'Resampling is omitted for fewer than ten families.'
    headers = ("Change", "Mean", "Omit one family", "Middle 95%")
    return desc + table("Family sensitivity", headers, stats) + f'<p class="muted">{note}</p>'


def plot_report(args, cases, files, manifest, decisions):
    paths = [getattr(args, side + "_plots", None) for side in SIDES]
    if not any(paths):
        return ""
    if not all(paths) or not files or manifest["split"] not in curves.SPLITS:
        raise ValueError("A plot comparison needs a curve split, both answer files and both chart traces")
    audits = {side: curves.assess(cases, files[side], path) for side, path in zip(SIDES, paths)}
    by_slot = {side: {(r["id"], r["repeat"]): r for r in report["results"]} for side, report in audits.items()}
    rows, attention = [], []
    for skill in sorted(audits["left"]["by_skill"]):
        for side in SIDES:
            row = audits[side]["by_skill"][skill]
            clear = sum(all(decisions[pos][side].values()) and not observation["flags"]
                        for pos, observation in by_slot[side].items() if observation["skill"] == skill)
            rows.append([skill, NAMES[side], row["n"], row["drawn"], row["alternate"], row["flagged"], clear])
    for key, rep in sorted(decisions):
        flags = [", ".join(by_slot[s][key, rep]["flags"]) for s in SIDES]
        if any(flags):
            attention.append([key, rep, *(f or "—" for f in flags)])
    out = ['<h2 id="plots">Do the plots agree with the quantities?</h2>',
           '<p>“Both checks” counts replies that pass the blind review and have no flags on the sampled '
           'series. Interpretations may omit a graph or use an equivalent horizontal axis. Short '
           'deliverables should omit it. Check individual '
           'flags for equivalent units, alternative views and charts the adapter could not read.</p>',
           table("Plot checks", ["Request", "System", "Replies", "With chart", "Alternate axis", "Flagged", "Both checks"], rows)]
    if attention:
        out.append(table("Check these observations", ["Question", "Repeat", "Baseline", "Candidate"], attention))
    return "".join(out)


def render(args, book):
    result, m = read(args.comparison, "compare")
    cases = {k: book[k] for k in m["ids"]}
    if len(cases) != len(m["ids"]) or any(c["split"] != m["split"] for c in cases.values()):
        raise ValueError("Comparison IDs do not match the split")
    items = indexed(result["items"], cases, m["repeats"])
    for d in items.values():
        if (d["winner"] not in (*SIDES, "split", "tie") or not isinstance(d["reasons"], list)
                or len(d["reasons"]) != 2
                or any(set(d[s]) != set(review.DIMENSIONS) or
                       any(type(x) is not int or x not in (0, 1) for x in d[s].values()) for s in SIDES)):
            raise ValueError("Invalid comparison record")
        for reason in d["reasons"]:
            dataset.text(reason, "review reason")
        readings = []
        if not isinstance(d.get("orders"), list) or len(d["orders"]) != 2:
            raise ValueError("Each comparison needs both orders")
        for i, (order, reason) in enumerate(zip(d["orders"], d["reasons"])):
            first = "right" if review.right_first(d["id"], d["repeat"]) != bool(i) else "left"
            if order["first"] != first or order["winner"] not in ("left", "right", "tie"):
                raise ValueError("Unexpected review order")
            for side in SIDES:
                if (not isinstance(order[side], list) or len(order[side]) != len(review.DIMENSIONS)
                        or any(type(k) is not int or k not in (0, 1) for k in order[side])):
                    raise ValueError("Invalid review scores")
            readings.append(dict(order, order=first, reason=reason))
        scored = measurement.decision(*readings)
        if any(scored[k] != d[k] for k in (*SIDES, "winner")):
            raise ValueError("Summary disagrees with individual reviews")
    scores = measurement.summarize(cases, items)
    files = attach([args.left, args.right], cases, m["samples"], m["repeats"])
    money = measurement.paired_cost(cases, *files.values()) if files else result["writer"]
    terms = measurement.first_mentions(cases, *files.values()) if files else result.get("first_mentions")
    if files and terms != result.get("first_mentions", {}):
        raise ValueError("First-mention counts differ from attached replies")
    evidence, applications = probes([args.probe_left, args.probe_right, args.empty, args.source], cases, m)
    sources, panels = source_report(args, cases, files, m, items, evidence)
    out = ['<!doctype html><html lang="en"><meta charset="utf-8">',
           '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; '
           'base-uri \'none\'; form-action \'none\'">',
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           '<title>Foothold · Paired report</title>', f'<style>{CSS}</style><body>',
           f'<header><b>Foothold / {escape(m["version"])}</b><nav><a href="#scores">Scores</a>',
           '<a href="#apply">Application</a>' if applications else "",
           '<a href="#usage">Cost</a><a href="#cases">Cases</a></nav></header>',
           f'<main><h1>{len(items)} paired review{"s" if len(items) != 1 else ""}</h1>',
           f'<p>{escape(m["split"].capitalize())} · {len(cases)} question{"s" if len(cases) != 1 else ""} · '
           f'{fmt(m["repeats"])} generation{"s" if m["repeats"] != 1 else ""} per question · '
           f'{escape(m["model"])} reviewed both orders</p><dl>']
    for side in ("right", "left", "tie", "split"):
        title = {"left": "Baseline wins", "right": "Candidate wins"}.get(side, NAMES[side])
        out.append(f'<div><dt>{title}</dt><dd>{scores["verdicts"][side]}</dd></div>')
    out.append("</dl>")
    presentation = scores["presentation"]
    if presentation:
        out.append(f'<p class="muted">Across both orders, the first answer won '
                   f'{fmt(presentation.get("first", 0))} reviews and the second won '
                   f'{fmt(presentation.get("second", 0))}. Ties accounted for {fmt(presentation.get("tie", 0))}.</p>')
    out.extend(['<p class="muted">A win or tie requires agreement in both orders. '
                'A disagreement can include one tie.</p><h2 id="scores">Where did the answers change?</h2>',
                f'<p>The candidate passed all five checks in {scores["right"]["all"]} of {scores["n"]} '
                f'comparisons. The baseline passed in {scores["left"]["all"]}. Each check must pass in '
                'both reviews.</p><div class="grid">',
                table("Dimensions", ["Dimension", "Base", "New", "Gained", "Lost"],
                      [[t, scores["left"][k], scores["right"][k],
                        scores["changes"][k]["gain"], scores["changes"][k]["loss"]]
                       for k, t in zip(review.DIMENSIONS, LABELS)] +
                      [[LABELS[-1], scores["left"]["all"], scores["right"]["all"],
                        len(scores["improvements"]), len(scores["regressions"])]]),
                table("Full passes", ["Skill", "Pairs", "Baseline", "Candidate"],
                      [[s, v["n"], v["left"]["all"], v["right"]["all"]]
                       for s, v in scores["by_skill"].items()]), "</div>",
                working_table(scores), sources, connection_table(scores), plot_report(args, cases, files, m, items),
                terminology_table(terms),
                passage_table(scores), contrast_table(scores["matched"]), stability(scores["stability"]), applications,
                agreement(cases, items, evidence), reading_length(items, files),
                costs(money, result["evaluator"]), '<h2 id="cases">Read the cases</h2>',
                '<p>Regressions come first. Open a question to check both reviews.</p>'])

    def priority(pos):
        r = items[pos]
        return (not (all(r["left"].values()) and not all(r["right"].values())
                     or pos in evidence.get("losses", set())),
                all(r["right"].values()), r["winner"] != "left", pos)

    out.extend(detail(pos, cases[pos[0]], items[pos], files, evidence, panels) for pos in sorted(items, key=priority))
    out.append(f'</main><footer>Pack {m["pack"]}<br>Model reviews and reader trials estimate usability. '
               'They do not measure human learning.</footer></body></html>\n')
    return "".join(out)
