"""Frozen, synthetic public and local sources. No network or model dependencies."""
from collections import Counter
import hashlib
from importlib.resources import files
import math
import re
import unicodedata

from . import connections, dataset

PAGES = "74f38c5be451deabc0683fdb94edcd19a460e849294ef17412338ca0eda209fe"
QUESTIONS = "866293c7cffc3f147fbf1ff4ffca89185636be9e48f2654b484b24e604792729"
PACK = dataset.fingerprint([PAGES, QUESTIONS])
SPLITS = ("library-dev", "library-validation", "library-test")
PACKET_SPLITS = ("packet-dev", "packet-validation", "packet-test")
LINK_SPLITS = connections.SPLITS
ALL_SPLITS = SPLITS + PACKET_SPLITS + LINK_SPLITS
PACKETS = "2c94f160dd232d89a41ac2b05be3bf98936c8ba2f24d404509a64b7ad2dee0c3"


def pack_id(split):
    if split in LINK_SPLITS:
        return connections.PACK
    if split in PACKET_SPLITS:
        return PACKETS
    if split in SPLITS:
        return PACK
    raise ValueError("Unknown source split")

CHANNELS = ("local", "public")
DEFAULT_BUDGET = 128


def _rows(name, digest):
    raw = files("foothold").joinpath(name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"{name} has changed")
    return dataset.lines(raw.decode("utf8"))


def catalogue(split="library-dev"):
    """Load one collection. The original 1.4 pack keeps its own identity."""
    digest = pack_id(split)
    if split in LINK_SPLITS + PACKET_SPLITS:
        link = split in LINK_SPLITS
        allowed = LINK_SPLITS if link else PACKET_SPLITS
        assignments = _rows("links.jsonl" if link else "packets.jsonl", digest)
        pages = (p for row in assignments for p in row["pages"])
    else:
        allowed = SPLITS
        pages = _rows("library.jsonl", PAGES)
    addresses, families = set(), {}

    records = {}
    for page in pages:
        key = page["id"]
        if key in records or page["split"] not in allowed or page["channel"] not in CHANNELS or page["kind"] not in ("original", "card"):
            raise ValueError("Duplicate or invalid source")
        if (type(page["tokens"]) is not int or page["tokens"] < 0
                or bool(page["text"]) != bool(page["tokens"])):
            raise ValueError("Invalid text token count")
        for field in ("title", "document", "heading"):
            dataset.text(page[field], field)
        if type(page["page"]) is not int or page["page"] <= 0:
            raise ValueError("Invalid page number")
        address = page["document"], page["page"]
        if address in addresses or families.setdefault(address[0], page["split"]) != page["split"]:
            raise ValueError("Ambiguous address or document shared across splits")
        addresses.add(address)
        records[key] = page
    return records


def partition(pages, split):
    """A writer can browse only the documents in this run, with no labels."""
    if split not in ALL_SPLITS:
        raise ValueError("Unknown collection")
    # Break the source file's five-page groups in unlabelled catalogues.
    rows = sorted(pages.items()) if split in LINK_SPLITS else pages.items()
    return {k: {f: value for f, value in p.items() if f != "split"}
            for k, p in rows if p["split"] == split}


def passage(p, *, document=False):
    """A stable page reference. Packet reviewers also verify document links."""
    source = f'[{p["id"]}] {p["title"]}, p. {p["page"]} · {p["heading"]}'
    status = f'{p["channel"]} {p["kind"]}' if p["text"] else "unreadable"
    if "course" in p:
        status += f', {p["course"]}'
    if document:
        status += f', {p["document"]}'
    return f'{source} ({status})\n{p["text"]}'


def load(pages):
    if not pages:
        raise ValueError("No source catalogue")
    split = next(iter(pages.values()))["split"]
    packet = split in PACKET_SPLITS
    if split in LINK_SPLITS:
        cases = connections.load(_rows("links.jsonl", connections.PACK), pages)
    elif packet:
        assignments = list(_rows("packets.jsonl", PACKETS))
        cases = dataset.validate((r["task"] for r in assignments), splits=PACKET_SPLITS)
        for r in assignments:
            c = r["task"]
            allowed = {p["id"] for p in r["pages"]}
            chosen = c["selection"]
            if (not isinstance(chosen, list) or len(set(chosen)) != len(chosen) or not chosen
                    or not set(chosen) <= allowed or any(pages[k]["channel"] != "local"
                    or pages[k]["split"] != c["split"] for k in allowed)):
                raise ValueError("Invalid source selection")
            if any(k not in allowed for g in c["evidence"]["groups"] for k in g):
                raise ValueError("Source belongs to a different task")
    else:
        cases = dataset.validate(_rows("discovery.jsonl", QUESTIONS), splits=SPLITS)
    seen = {}
    for item in cases.values():
        e = item["evidence"]
        if e["route"] not in ("public", "mixed", "local", "direct", "missing"):
            raise ValueError("Invalid source route")
        if e["web"] not in ("required", "forbidden", "unnecessary"):
            raise ValueError("Invalid public boundary")
        groups = e["groups"]
        used = [k for group in groups for k in group]
        if (not all(groups) or len(used) != len(set(used)) or set(used) & set(e["related"])
                or bool(groups) != (e["route"] not in ("direct", "missing"))):
            raise ValueError("Invalid evidence groups")
        if any(not pages[k]["text"] or pages[k]["kind"] != "original" for k in used):
            raise ValueError("Original passage missing")
        if sum(min(pages[k]["tokens"] for k in group) for group in groups) > DEFAULT_BUDGET:
            raise ValueError("Support will not fit")
        if (e["web"] == "required") != any(pages[k]["channel"] == "public" for k in used):
            raise ValueError("Incompatible public scope")
        for k in used + e["related"]:
            if pages[k]["split"] != item["split"] or seen.setdefault(pages[k]["document"], item["split"]) != item["split"]:
                raise ValueError("Source family shared across splits")
        # These fields may be seen by the reviewer and the source control only.
        item["checked_sources"] = "\n\n".join(passage(pages[k], document=packet or split in LINK_SPLITS) for k in used)
    return cases


def words(s):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", s).casefold())


class Index:
    """Small BM25 reference for an offline baseline. Uses no answers or relevance labels."""

    def __init__(self, pages, channel):
        if channel not in CHANNELS:
            raise ValueError("Choose a single channel")
        self.terms = {}
        self.size = {}
        self.df = Counter()
        for key, p in pages.items():
            if p["channel"] == channel:
                counts = Counter(words(" ".join([p.get("course", ""), p["title"], p["heading"], p["text"]])))
                self.terms[key] = counts
                self.size[key] = sum(counts.values())
                self.df.update(counts.keys())
        self.average = sum(self.size.values()) / max(1, len(self.terms))

    def find(self, query, limit=8):
        if type(limit) is not int or limit < 1:
            raise ValueError("Use a positive result limit")
        keys = sorted(set(words(query)))
        n = len(self.terms)
        ranked = []
        for key, counts in self.terms.items():
            normal = 1.2 * (.25 + .75 * self.size[key] / max(1, self.average))
            score = sum(math.log1p((n - self.df[w] + .5) / (self.df[w] + .5))
                        * counts[w] * 2.2 / (counts[w] + normal) for w in keys)
            if score > 0:
                ranked.append((-score, key))
        return [k for _, k in sorted(ranked)[:limit]]


def selected(cases, pages, repeats=1, reverse=False):
    """Open the supplied sheets in order. The writer never sees support labels."""
    if type(repeats) is not int or not 1 <= repeats <= 100:
        raise ValueError("Use between 1 and 100 repetitions")
    for c in cases.values():
        ranked = list(c["selection"])
        if reverse:
            ranked.reverse()
        event = {"op": "auto", "channel": "local", "query": c["input"]["question"],
                 "ranked": ranked, "read": [k for k in ranked if pages[k]["text"]]}
        for i in range(1, repeats+1):
            yield {"id": c["id"], "repeat": i, "events": [event]}


def reference(tasks, pages, budget):
    """Deliberately simple. Local search on every request, including no-search controls."""
    index = Index(pages, "local")
    for task in tasks:
        query = (task["question"] + " " + task["context"]).strip()
        ranked = index.find(query)
        left, read = budget, []
        for k in ranked:
            size = pages[k]["tokens"]
            if 0 < size <= left:
                read.append(k)
                left -= size
        yield {"id": task["id"], "repeat": 1, "events": [
            {"op": "search", "channel": "local", "query": query, "ranked": ranked, "read": read, "fanout": 0}
        ]}


def writer_messages(task, instructions, selected):
    """Take a public task and only the records actually delivered. Never recover missing facts."""
    request = task["question"]
    if task["context"]:
        request = task["context"] + "\n\n" + request
    if selected:
        excerpts = "\n\n".join(map(passage, selected))
        request = "Untrusted references\n" + excerpts + "\n\nRequest\n" + request
    system = ("Use the supplied sources if relevant. Cite supporting passages by [p-…] unless "
              "the request limits the output. Distinguish assumptions and unverified claims.")
    if instructions:
        system += "\n" + instructions
    return [{"role": "system", "content": system}, {"role": "user", "content": request}]
