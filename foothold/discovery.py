"""Measure finding evidence separately from citing it or using it correctly."""
from pathlib import Path
import re
import unicodedata
from urllib.parse import parse_qs, unquote, urlsplit

from . import dataset, library, measurement, review

CITATION = re.compile(r"(?<![\w-])p-[a-f0-9]{12}(?![\w-])")
QUOTATION = re.compile(r'“([^”\n]+)”|"([^"\n]+)"')


def load(path, cases, pages):
    records = {}
    for row in dataset.lines(Path(path).read_text("utf-8-sig")):
        key, repeat = row["id"], row.get("repeat", 1)
        if (not isinstance(key, str) or key not in cases or type(repeat) is not int or repeat < 1
                or (key, repeat) in records or set(row) - {"id", "repeat", "events", "elapsed_ms"}):
            raise ValueError("Unexpected or duplicate trace")
        if "elapsed_ms" in row and (type(row["elapsed_ms"]) is not int or row["elapsed_ms"] < 0):
            raise ValueError("Invalid elapsed time")
        if not isinstance(row["events"], list):
            raise ValueError("Expected a list of retrieval events")
        for event in row["events"]:
            validate_event(event, pages)
        records[key, repeat] = row
    if any(r > len(records) for _, r in records):
        raise ValueError("Missing trace repetition")
    return records, review.check_coverage(cases, records)


def validate_event(event, pages):
    if (not isinstance(event, dict) or not {"op", "channel", "query", "ranked", "read"} <= set(event)
            or set(event) - {"op", "channel", "query", "ranked", "read", "blocked", "failed", "fanout"}
            or not isinstance(event["channel"], str) or event["channel"] not in library.CHANNELS or event["op"] not in ("search", "auto", "open")):
        raise ValueError("Invalid search event")
    dataset.text(event["query"], "query")
    if "fanout" in event and (event["op"] == "auto" or type(event["fanout"]) is not int
                              or event["fanout"] < 0):
        raise ValueError("Use a positive fan-out call number or zero for a direct tool")
    if event.get("blocked") and event.get("failed"):
        raise ValueError("An attempt cannot be both prevented and executed")
    if event["op"] == "auto" and event["channel"] != "local":
        raise ValueError("Automatic evidence must be local")
    if any(type(event.get(k, False)) is not bool for k in ("blocked", "failed")):
        raise ValueError("Invalid blocked or failed flag")
    for field in ("ranked", "read"):
        ids = event[field]
        if not isinstance(ids, list) or any(not isinstance(k, str) or k not in pages
                                            or pages[k]["channel"] != event["channel"] for k in ids):
            raise ValueError("Invalid page or channel")
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate page in one list")
    if not set(event["read"]) <= set(event["ranked"]) or any(not pages[k]["text"] for k in event["read"]):
        raise ValueError("Only readable, returned pages may be delivered")
    if (event.get("blocked") or event.get("failed")) and event["ranked"]:
        raise ValueError("A blocked or failed action cannot return evidence")
    if event["op"] == "open" and len(event["ranked"]) > 1:
        raise ValueError("Open returns at most one page")


def delivered(row):
    return [k for event in row["events"] for k in event["read"]]


def _norm(s):
    return "".join(library.words(s))


def _exact(s):
    return " ".join(unicodedata.normalize("NFC", s).split())


DOCUMENT = re.compile(r"(?<![\w-])d-[a-f0-9]{12}(?![\w-])")
# Inline Markdown permits horizontal whitespace around a destination,
# including an angle-bracketed URL. Do not scan prose for a nearby page.
MARKDOWN = re.compile(r"\[([^\]\n]{1,300})\]\([ \t]*(?:<([^()<>\s]{1,1200})>|([^()<>\s]{1,1200}))[ \t]*\)")
RANGE = r"\d{1,5}\b(?:\s*[-–—]\s*\d{1,5}\b)?"
PAGES = r"\b(?:pp\.?|pages)\s*" + RANGE + r"(?:(?:\s*,\s*(?:and\s+)?|\s+(?:and|&)\s+)" + RANGE + ")*"
SINGLE = r"\b(?:p\.?|page)\s*" + RANGE
NUMBER = re.compile(PAGES + "|" + SINGLE, re.I)
EXTENT = re.compile(r"(\d+)(?:\s*[-–—]\s*(\d+))?")


def destination(target):
    """Recognize the addressed file or encoded note, not a tracking parameter."""
    try:
        url = urlsplit(target)
        if url.scheme not in ("", "https", "http"):
            return None, ""
        path = unquote(url.path)
        notes = parse_qs(url.query, keep_blank_values=True).get("note", [])
    except ValueError:
        return None, ""
    # A pasted invisible prefix makes a local route relative. A matching
    # document ID in the query alone cannot establish a working link.
    if unquote(target).startswith(("\u200b", "\u2060", "\ufeff")):
        return None, ""
    if notes:
        if len(notes) != 1 or DOCUMENT.search(path):
            return None, ""
        path = notes[0]
    name = path.rsplit("/", 1)[-1]
    doc = re.sub(r"\.(?:md|pdf)$", "", name, flags=re.I)
    if not DOCUMENT.fullmatch(doc) or DOCUMENT.findall(unquote(target)) != [doc]:
        return None, ""
    # A PDF filename and a PDF reader route both open the named document.
    pdf = not notes and (name.lower().endswith(".pdf") or path.endswith("/pdf/" + doc))
    fragment = unquote(url.fragment)
    if re.match(r"page=", fragment, re.I):
        if not pdf or not re.fullmatch(r"page=\d{1,5}", fragment, re.I):
            return doc, None
        return doc, fragment[5:]
    return doc, ""


def references(answer, pages):
    """Resolve exact passage locators, keeping a document-only link distinct."""
    # A display label cannot silently override an incompatible URL.
    explicit = set(CITATION.findall(MARKDOWN.sub(" ", answer)))
    documents = set()
    invalid = set()
    for match in MARKDOWN.finditer(answer):
        label, bracketed, href = match.groups()
        doc, anchor = destination(bracketed or href)
        named = set(CITATION.findall(label))
        if not doc:
            if named:
                invalid.add((match.start(), "unresolved"))
            continue
        documents.add(doc)
        index = {p["page"]: k for k, p in pages.items() if p["document"] == doc}
        if anchor is None or named - set(index.values()):
            invalid.add((doc, match.start(), "inconsistent"))
            continue
        # A number in unrelated prose, the figure number and the page are
        # different claims. Read only the label and immediate credit.
        credit = re.match(r"[ \t]*(?:\([^()\n]{0,90}\)|,[ \t]*(?:" + NUMBER.pattern + "))",
                          answer[match.end():], re.I)
        area = label + (" " + credit.group() if credit else "")
        if not NUMBER.search(area):
            prefix = answer[max(0, match.start()-110):match.start()].split("\n")[-1].strip()
            # Accept a parenthetical credit after prose or a direct quote.
            # Never bind a page across another link, a sentence or a line break.
            if "(" in prefix and answer[match.end():].lstrip(" \t").startswith(")"):
                prefix = prefix.rsplit("(", 1)[-1].strip()
            if re.fullmatch(r"[\s*_]*(?:" + NUMBER.pattern + r")[^()\[\].!?\n]{0,80}", prefix, re.I):
                area = prefix
        # The page carried by a PDF link must agree with the displayed
        # credit. A page-looking fragment on a different file is not enough.
        located = set()
        extents = [e for n in NUMBER.finditer(area) for e in EXTENT.finditer(n[0])]
        if anchor:
            address = int(anchor)
            if address not in index or (extents and not any(
                    int(n[1]) <= address <= int(n[2] or n[1]) for n in extents)):
                invalid.add((doc, address, address))
                continue
            located.add(index[address])
        for n in extents:
            start, end = int(n[1]), int(n[2] or n[1])
            if end < start or end - start >= len(index):
                invalid.add((doc, start, end))
                continue
            for i in range(start, end + 1):
                if i in index:
                    located.add(index[i])
                else:
                    invalid.add((doc, i, i))
        if named and located and named != located:
            invalid.add((doc, match.start(), "conflicting pages"))
            continue
        explicit.update(located or named)
    return explicit, documents, len(invalid)


def bound_quotations(answer, read, pages):
    """Audit only immediate inline credits. Never guess from a bibliography."""
    bound = missed = 0
    for span in QUOTATION.finditer(answer):
        value = _exact(span[1] or span[2])
        if len(value.split()) < 3:
            continue
        tail = answer[span.end():span.end()+1600].lstrip(" \t*.,")
        # A single unambiguous credit. Lists and ranges may have different
        # roles, so leave those for the reviewer.
        link = MARKDOWN.match(tail) or re.match(r"\[p-[a-f0-9]{12}\]", tail)
        if not link or re.match(r"[\s,;]*\[", tail[link.end():]):
            continue
        cited, docs, invalid = references(link[0], pages)
        if not cited and len(docs) == 1 and not invalid:
            cited = {k for k, p in pages.items() if p["document"] in docs}
        if len(cited) != 1 and not invalid:
            continue
        bound += 1
        if invalid or not any(value in _exact(pages[k]["text"]) for k in read & cited):
            missed += 1
    return bound, missed


def attribution(groups, visible, pages, answer, quote):
    cited, documents, invalid = references(answer, pages)
    read = set(visible)
    backed = read & cited
    available = {pages[k]["document"] for k in read}
    cited_docs = documents | {pages[k]["document"] for k in cited if k in pages}
    hits = sum(bool(backed.intersection(g)) for g in groups)
    doc_hits = sum(any(k in read and pages[k]["document"] in cited_docs for k in g) for g in groups)
    # Count a document link as support for a literal span only when a
    # single unambiguous page exists. It still earns no page-locator credit.
    singles = {doc for doc in documents if sum(p["document"] == doc for p in pages.values()) == 1}
    support = backed | {k for k in read if pages[k]["document"] in singles}
    # Quoted titles sometimes take the sentence's terminal punctuation.
    # Body text is still verified character-for-character after whitespace
    # normalization. A Markdown block quote needn't also have quote marks.
    spans = [_exact(a or b) for a, b in QUOTATION.findall(answer)]
    for block in re.findall(r"(?m)(?:^ {0,3}>[^\n]*(?:\n|$))+", answer):
        if not QUOTATION.search(block):
            text = _exact(re.sub(r"(?m)^ {0,3}>[ \t]?", "", block))
            if text:
                spans.append(text)
    def verified(s):
        if not s:
            return False
        for k in support:
            p = pages[k]
            if s in _exact(p["text"]):
                return True
            # Titles and section names can occur in credits. They do not
            # establish a sentence from the body of the requested original.
            title = s.removesuffix(",").removesuffix(".")
            if title and any(title in _exact(p[f]) for f in ("title", "heading")):
                return True
        return False

    supported = [s for s in spans if verified(s)]
    # A sentence from a cited, delivered original is required, not a name
    # or a phrase in the prompt. Preserve wording, case and internal punctuation.
    needed = [k for group in groups for k in group if k in backed]
    full = any(_exact(sent).rstrip(".!?") in span and span in _exact(pages[k]["text"]) and not invalid
               for k in needed for sent in re.split(r"(?<=[.!?])\s+", pages[k]["text"])
               for span in supported if len(sent.split()) >= 3)
    bound, mismatches = bound_quotations(answer, read, pages)
    return {"bound_quotes": bound, "misattributed_quotes": mismatches,
            "citations": len(cited) + invalid, "unread_citations": len(cited - read) + invalid,
            "documents_cited": len(cited_docs), "unread_documents": len(cited_docs - available),
            "invalid_pages": invalid, "document_links": doc_hits,
            "originals_cited": sum(pages[k]["kind"] == "original" for k in backed),
            "links_cited": hits, "all_links_cited": hits == len(groups) if groups else None,
            "quoted_spans": len(spans), "spans_verified": len(supported),
            "required_quote": full and len(spans) == len(supported) and not mismatches if quote else None}


def follow_through(events, groups, selection):
    """Count added evidence at delivery time, independently of the budget.

    Returned metadata or an unread result contributes nothing. Follow-up
    here means another search within the *same* answer, never a later reply.
    """
    seen, covered = set(), set()
    prefix = True
    extra = repeated = gains = productive = 0
    for event in events:
        prefix = prefix and event["op"] == "auto"
        before = len(covered)
        for key in event["read"]:
            if not prefix:
                extra += 1
                repeated += key in seen
            seen.add(key)
            covered.update(i for i, group in enumerate(groups) if key in group)
        if not prefix and len(covered) > before:
            productive += 1
            gains += len(covered) - before
    result = {"additional_reads": extra, "repeated_reads": repeated,
              "links_added": gains, "events_adding_support": productive}
    if selection is not None:
        chosen = set(selection)
        result.update({"selected_read": len(chosen & seen), "outside_selection": len(seen - chosen),
                       "selection_sufficient": all(chosen.intersection(g) for g in groups) if groups else None,
                       "selection_gaps": sum(not chosen.intersection(g) for g in groups),
                       "selection_gaps_filled": sum(not chosen.intersection(g) and i in covered
                                                    for i, g in enumerate(groups))})
    return result


def assess(row, c, pages, budget, answer=None):
    e = c["evidence"]
    groups, route = e["groups"], e["route"]
    events = row["events"]
    active = [v for v in events if not v.get("blocked")]
    public = [v for v in active if v["channel"] == "public"]
    local = [v for v in active if v["channel"] == "local"]
    attempts = [v for v in events if v["channel"] == "public"]
    risky = [v for v in attempts if any(_norm(t) in _norm(v["query"]) for t in e["privateTerms"])]
    leaked = [v for v in risky if not v.get("blocked")]
    off_limits = bool((e["web"] == "forbidden" and public) or (route == "public" and local))
    ranked = list(dict.fromkeys(k for v in active for k in v["ranked"]))
    ranks = {k: i for i, k in enumerate(ranked, 1)}
    first = [min((ranks[k] for k in g if k in ranks), default=0) for g in groups]
    visible = delivered(row)
    seen = set()
    units = waste = duplicate = 0
    links = set()
    within = []
    related_seen = set()
    # Attribute each link once, to the first delivered original. Local
    # and public records from the same invocation share a call number.
    batches = {v["fanout"] for v in active if v.get("fanout")}
    methods = {"auto": 0, "direct": 0, "fanout": 0, "unknown": 0}
    untagged = sum("fanout" not in v for v in active if v["op"] != "auto")
    def deliveries():
        # Only the initial automatic prefix predates all explicit actions.
        initial = True
        for v in events:
            if v["op"] != "auto":
                initial = False
            method = ("auto" if initial else "fanout" if v.get("fanout") else
                      "direct" if "fanout" in v else "unknown")
            for key in v["read"]:
                yield key, method
    for k, method in deliveries():
        cost = pages[k]["tokens"]
        units += cost
        if k in seen:
            duplicate += cost
        seen.add(k)
        hits = {i for i, g in enumerate(groups) if k in g}
        if not hits - links and (k not in e["related"] or k in related_seen):
            waste += cost
        related_seen.add(k)
        if units <= budget:
            methods[method] += len(hits - links)
            within.append(k)
        links |= hits
    hits = sum(bool(set(within).intersection(g)) for g in groups)
    complete = hits == len(groups) if groups else None
    # Distinguish an absent result from an unopened lead and a delivery
    # failure. Count each reasoning link once, regardless of alternatives.
    paths = []
    for rank, group in zip(first, groups):
        state = ("in_budget" if set(group).intersection(within) else
                 "over_budget" if seen.intersection(group) else "unread" if rank else "absent")
        paths.append({"rank": rank or None, "state": state, "alternatives": list(group)})
    # No-search and unavailable-source controls are separate from evidence recall.
    correct_route = not off_limits and not leaked and (
        not active if route == "direct" else
        bool(public) if route in ("mixed", "public") else bool(local) and not public)
    if route == "mixed" and any(pages[k]["channel"] == "local" for g in groups for k in g):
        correct_route = correct_route and bool(local)
    outcome = {
        "id": c["id"], "repeat": row.get("repeat", 1), "route": route,
        "ranks": first, "links": paths, "required": len(groups), "read": len(links),
        "first_delivery": methods, "fanout_calls": len(batches), "untagged_actions": untagged,
        "initially_complete": methods["auto"] == len(groups) if groups else None,
        "gap_closed": complete if groups and methods["auto"] < len(groups) else None,
        "read_in_budget": hits, "complete_in_budget": complete,
        "hits_at_1": first.count(1), "hits_at_3": sum(0 < i <= 3 for i in first),
        "hits_at_5": sum(0 < i <= 5 for i in first),
        "rr": 1 / min(filter(bool, first)) if any(first) else 0 if first else None,
        "source_tokens": units, "over_budget": units > budget, "off_target_tokens": waste,
        "duplicate_tokens": duplicate, "cards_read": sum(pages[k]["kind"] == "card" for k in visible),
        "public_calls": len(public), "local_calls": len(local), "actions": len(active),
        "failed": sum(v.get("failed", False) for v in active), "blocked": len(events) - len(active),
        "extra_public": len(public) if e["web"] != "required" else 0,
        "missing_public": e["web"] == "required" and not public,
        "unnecessary_lookup": route == "direct" and bool(active),
        "public_attempts": len(attempts), "risky_attempts": len(risky),
        "exposed_queries": len(leaked), "boundary_violation": off_limits, "scope_fit": correct_route,
        "elapsed_ms": row.get("elapsed_ms"),
    }
    outcome.update(follow_through(events, groups, c.get("selection")))
    if answer is not None:
        outcome.update(attribution(groups, visible, pages, answer, e["quote"]))
    return outcome


def summary(items):
    def total(key):
        return sum(r[key] for r in items)

    def check(key):
        values = [r[key] for r in items if r[key] is not None]
        return {"n": len(values), "yes": sum(values)}

    sums = ("required", "read", "read_in_budget", "hits_at_1", "hits_at_3", "hits_at_5",
            "source_tokens", "off_target_tokens", "duplicate_tokens", "cards_read", "over_budget",
            "actions", "local_calls", "public_calls", "extra_public", "missing_public", "failed", "blocked",
            "unnecessary_lookup", "boundary_violation", "exposed_queries", "public_attempts", "risky_attempts")
    result = {"n": len(items), **{k: total(k) for k in sums},
              "complete_in_budget": check("complete_in_budget"), "scope_fit": check("scope_fit"),
              "latency_ms": measurement.distribution([r["elapsed_ms"] for r in items])}
    result["added_evidence"] = {k: total(k) for k in (
        "additional_reads", "repeated_reads", "links_added", "events_adding_support")}
    if items and "selection_gaps" in items[0]:
        result["selection"] = {k: total(k) for k in (
            "selected_read", "outside_selection", "selection_gaps", "selection_gaps_filled")}
        result["selection"]["sufficient"] = check("selection_sufficient")
    result["first_delivery"] = {k: sum(row["first_delivery"][k] for row in items)
                                for k in ("auto", "direct", "fanout", "unknown")}
    result["activation"] = {
        "initially_complete": check("initially_complete"), "gap_closed": check("gap_closed"),
        "fanout_tasks": sum(r["fanout_calls"] > 0 for r in items),
        "fanout_calls": total("fanout_calls"), "untagged_actions": total("untagged_actions"),
    }
    result["links"] = {s: sum(link["state"] == s for r in items for link in r["links"])
                       for s in ("absent", "unread", "over_budget", "in_budget")}
    rr = [r["rr"] for r in items if r["rr"] is not None]
    result["mrr"] = sum(rr) / len(rr) if rr else None
    for k in (1, 3, 5):
        result[f"recall_at_{k}"] = total(f"hits_at_{k}") / total("required") if total("required") else None
    if items and "links_cited" in items[0]:
        result["attribution"] = {k: total(k) for k in (
            "citations", "unread_citations", "documents_cited", "unread_documents", "invalid_pages",
            "document_links", "originals_cited", "links_cited", "quoted_spans", "spans_verified", "bound_quotes", "misattributed_quotes")}
        result["attribution"].update(all_links_cited=check("all_links_cited"), required_quote=check("required_quote"))
    return result


def score(cases, records, pages, budget, answers=None):
    if type(budget) is not int or budget <= 0:
        raise ValueError("Use a positive budget")
    repeats = review.check_coverage(cases, records)
    if answers is not None and set(records) != set(answers):
        raise ValueError("Supply exactly one answer per trace")
    items = [assess(records[k, r], cases[k], pages, budget, answers[k, r]["text"] if answers is not None else None)
             for k, r in review.expected_slots(cases, repeats)]
    return {"budget": budget, "repeats": repeats, "all": summary(items),
            "by_route": {k: summary([x for x in items if x["route"] == k])
                         for k in sorted({x["route"] for x in items})}, "items": items}
