"""Independent checks on packet isolation, citation binding and usable coverage."""
import copy
from pathlib import Path
import tempfile
import unittest

from foothold import dataset, discovery, library, report, review, suite


class PacketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all = library.catalogue("packet-dev")
        cls.cases = library.load(cls.all)
        cls.docs = library.partition(cls.all, "packet-dev")
        cls.dev = dataset.select(cls.cases, "packet-dev")

    def test_separate_registries_and_splits(self):
        existing = library.catalogue()
        self.assertFalse(self.all.keys() & existing.keys())
        self.assertFalse(self.cases.keys() & (dataset.load().keys() | library.load(existing).keys()))
        self.assertEqual(len(self.all), 197)
        self.assertEqual(len(self.cases), 36)
        self.assertEqual(sum("probe" in c for c in self.cases.values()), 28)
        self.assertEqual(len({p["document"] for p in self.all.values()}), 196)
        families = set()
        for split in library.PACKET_SPLITS:
            self.assertEqual(library.pack_id(split), library.PACKETS)
            pages = library.partition(self.all, split)
            batch = dataset.select(self.cases, split)
            self.assertEqual(len(batch), 12)
            for c in batch.values():
                self.assertNotIn(c["family"], families)
                families.add(c["family"])
                self.assertLessEqual(sum(min(pages[k]["tokens"] for k in g)
                                         for g in c["evidence"]["groups"]), library.DEFAULT_BUDGET)
                self.assertGreater(len(c["selection"]), 1)
                self.assertTrue(set(c["selection"]) <= pages.keys())
                self.assertEqual(c["evidence"]["web"], "forbidden")
            supplied = [all(set(c["selection"]).intersection(g) for g in c["evidence"]["groups"])
                        for c in batch.values()]
            self.assertEqual(set(supplied), {False, True})
        with self.assertRaises(ValueError):
            library.catalogue("injected")

    def test_public_input_and_reversal_never_use_labels_or_instructions_from_the_key(self):
        fake = copy.deepcopy(self.dev)
        for item in fake.values():
            item.update(requirement="do not show", pitfall="do not show", probe={}, checked_sources="do not show",
                        evidence={"groups": []})
        original = list(library.selected(self.dev, self.docs, 2))
        self.assertEqual(original, list(library.selected(fake, self.docs, 2)))
        mirror = list(library.selected(fake, self.docs, 2, reverse=True))
        self.assertEqual(len(original), 24)
        for row, backwards in zip(original, mirror):
            self.assertEqual(row["id"], backwards["id"])
            for key in ["read", "ranked"]:
                self.assertEqual(row["events"][0][key], backwards["events"][0][key][::-1])
        for count in (0, -1, True, 101):
            with self.assertRaises(ValueError):
                list(library.selected(fake, self.docs, count))
        with tempfile.TemporaryDirectory() as tmp:
            trace = Path(tmp, "rows.jsonl")
            trace.write_text(suite.jsonl(original), encoding="utf8")
            jobs, n, _ = suite.source_jobs(fake, trace, "")
            self.assertEqual(n, 2)
            self.assertEqual(len(jobs), 24)
            for key, _, messages in jobs:
                visible = messages[-1]["content"]
                item = self.dev[key]
                self.assertIn(item["input"]["question"], visible)
                self.assertNotIn("do not show", dataset.compact(messages))
                for k, p in self.docs.items():
                    self.assertEqual(k in visible, k in item["selection"])
                if "probe" in item:
                    self.assertNotIn(item["probe"]["question"], visible)

    def test_a_reader_cannot_infer_why_an_unavailable_source_could_not_be_verified(self):
        open_search = library.load(library.catalogue())
        missing = [c for c in open_search.values() if c["evidence"]["route"] == "missing"]
        self.assertTrue(missing)
        sample = {"text": "I could not verify that from the available material."}
        for c in missing:
            visible = dataset.writer_messages(c)
            pair = review.compare_messages(c, sample, sample, False, [[], []])
            self.assertIn("Never require a hidden reason", pair[0]["content"])
            self.assertNotIn("hidden reason", visible[0]["content"])
        other = next(c for c in self.cases.values() if c["evidence"]["route"] == "local")
        self.assertNotIn("hidden reason", review.compare_messages(other, sample, sample, True)[0]["content"])

    def test_failed_page_is_not_a_read_and_earns_no_credit(self):
        split = "packet-validation"
        pages = library.partition(self.all, split)
        unavailable = next(k for k, p in pages.items() if not p["text"])
        cases = dataset.select(self.cases, split)
        record = next(row for row in library.selected(cases, pages)
                      if unavailable in row["events"][0]["ranked"])
        event = record["events"][0]
        discovery.validate_event(event, pages)
        self.assertNotIn(unavailable, discovery.delivered(record))
        p = pages[unavailable]
        link = f"[plan](/s/{p['document']}.pdf#page={p['page']})"
        check = discovery.attribution([], discovery.delivered(record), pages, link, False)
        self.assertEqual(check["unread_citations"], 1)
        with self.assertRaises(ValueError):
            discovery.validate_event({**event, "read": event["read"] + [unavailable]}, pages)

    def test_signal_comes_from_delivering_the_missing_fact_once(self):
        for c in self.dev.values():
            missing = [g[0] for g in c["evidence"]["groups"] if not set(c["selection"]).intersection(g)]
            if missing:
                break
        key = missing[0]
        row = next(library.selected({c["id"]: c}, self.docs))
        def opened(ids, seen):
            return dict(op="search", query="missing part", channel="local", ranked=ids, read=seen)
        initial = row["events"][0]["read"][0]
        row["events"].extend([opened([key], []), opened([initial, key], [initial, key]), opened([key], [key])])
        result = discovery.assess(row, c, self.docs, 1)
        self.assertEqual((result["additional_reads"], result["repeated_reads"]), (3, 2))
        self.assertEqual(result["events_adding_support"], 1)
        self.assertEqual(result["links_added"], 1)
        self.assertEqual(result["outside_selection"], 1)
        self.assertEqual(result["selection_gaps_filled"], 1)
        self.assertFalse(result["complete_in_budget"])
        self.assertFalse(result["selection_sufficient"])
        self.assertEqual(discovery.summary([result])["added_evidence"]["links_added"], 1)

    def test_pdf_fragment_must_bind_to_the_right_document_and_page(self):
        doc = "d-0abcd0123456"
        pages = {"x": {"document": doc, "page": 3}, "y": {"document": doc, "page": 4}}
        base = "/converted/" + doc + ".pdf#page="
        for href in (base+"3", base.replace(".pdf", "%2Epdf")+"3"):
            self.assertEqual(discovery.references("[file]("+href+")", pages), ({"x"}, {doc}, 0))
        self.assertEqual(discovery.references("[p. 4]("+base+"3)", pages), (set(), {doc}, 1))
        self.assertEqual(discovery.references("[pp. 3–4]("+base+"3)", pages), ({"x","y"}, {doc}, 0))
        self.assertEqual(discovery.references("[file]("+base+"1)", pages), (set(), {doc}, 1))
        for href in (doc+".pdfx#page=3", "archive.pdf?doc="+doc+"#page=3", doc+"#page=3"):
            self.assertEqual(discovery.references("[file]("+href+")", pages)[0], set())

    def test_citation_label_and_destination_must_agree(self):
        a, b = "d-acde01234567", "d-deadabcdef12"
        x, y, z = "p-123456789abc", "p-abc123456789", "p-9876543210ab"
        pages = {x: {"document": a, "page": 3}, y: {"document": a, "page": 4},
                 z: {"document": b, "page": 3}}
        def refs(label, href):
            return discovery.references(f"[{label}]({href})", pages)
        self.assertEqual(refs(x, a), ({x}, {a}, 0))
        self.assertEqual(refs("chapter", "/notes/pdf/"+a+"#page=3"), ({x}, {a}, 0))
        self.assertEqual(refs("p. 4", "/source?note=course%2F"+a+".md"), ({y}, {a}, 0))
        for link in [a+".pdf#page=4", b+".pdf#page=3", "missing", a+".pdf#page=oops",
                     a+"?note="+b, "https://invalid.test/page?ref="+a]:
            cited, _, errors = refs(x, link)
            self.assertEqual(cited, set(), link)
            self.assertEqual(errors, 1, link)
        for marker in ("\ufeff", "\u200b", "%EF%BB%BF", "%E2%81%A0"):
            self.assertEqual(refs(x, marker + "/notes/pdf/" + a + "#page=3"), (set(), set(), 1))
            self.assertEqual(refs("p. 3", marker + "/source?note=" + a)[0], set())
        self.assertEqual(refs("p. 3", "/fake?tracking="+a), (set(), set(), 0))
        self.assertEqual(refs("book", "/fake?tracking="+x), (set(), set(), 0))
        self.assertEqual(refs("p. 3", a+".pdf#page=3fake")[0], set())
        self.assertEqual(discovery.references(f"[{x}] [p. 3]({b})", pages)[0], {x, z})

    def test_quoted_claim_cannot_borrow_a_credit_from_elsewhere(self):
        case = next(c for c in self.cases.values() if c["evidence"]["quote"])
        a, b = (g[0] for g in case["evidence"]["groups"][:2])
        statement = self.all[a]["text"].split(". ")[0]
        def marks(answer):
            return discovery.attribution([[a], [b]], [a, b], self.all, answer, True)
        swapped = marks(f'“{statement}” [{b}]\n\nOther reading [{a}]')
        self.assertTrue(swapped["all_links_cited"])
        self.assertEqual((swapped["bound_quotes"], swapped["misattributed_quotes"]), (1, 1))
        self.assertFalse(swapped["required_quote"])
        exact = marks(f'“{statement}” [{a}]\n\nOther reading [{b}]')
        self.assertTrue(exact["required_quote"])
        self.assertEqual(exact["misattributed_quotes"], 0)

    def test_blind_reviewer_can_verify_document_links_and_same_title_collisions(self):
        from types import SimpleNamespace
        for case in self.dev.values():
            for group in case["evidence"]["groups"]:
                for key in group:
                    self.assertIn(self.docs[key]["document"], case["checked_sources"])
        rows = list(library.selected(self.dev, self.docs))
        with tempfile.TemporaryDirectory() as tmp:
            trace = Path(tmp, "trace.jsonl")
            trace.write_text(suite.jsonl(rows), encoding="utf8")
            paths = SimpleNamespace(split="packet-dev", left_trace=trace, right_trace=trace)
            records, _ = suite.reading_records(paths, self.dev, 1)
            for row in rows:
                first, second = records[row["id"], 1]
                self.assertEqual(first, second)
                self.assertEqual(len(first), len(row["events"][0]["read"]))
                for key, text in zip(row["events"][0]["read"], first):
                    self.assertIn(self.docs[key]["document"], text)
                    self.assertIn(key, text)

    def test_compare_delivery_and_application_without_discarding_regressions(self):
        key = next(k for k, c in self.dev.items() if "probe" in c)
        expected = self.dev[key]["probe"]["answers"]
        good = dict.fromkeys(review.DIMENSIONS, True)
        bad = dict(good, bridge=False)
        outcomes = {}
        traces = [{}, {}]
        rows = {s: {} for s in report.SIDES}
        evidence = {"data": {s: {} for s in report.SIDES}}
        for index, (left, right) in enumerate([("ab", "ab"), ("ab", "ba"), ("b", "ab"),
                                                ("ba", "a"), ("a", "b"), ("a", "a")], 1):
            pos = key, index
            outcomes[pos] = {"left": good, "right": bad}
            for i, names in enumerate([left, right]):
                traces[i][pos] = {"events": [{"read": list(names)}]}
                rows[report.SIDES[i]][pos] = ({"read": len(names), "required": 2}, [], [])
                evidence["data"][report.SIDES[i]][pos] = expected if i else [None, None]
        groups = report.paired_evidence(self.dev, outcomes, traces, rows, evidence)
        self.assertEqual(len(groups), 6)
        for group in groups.values():
            self.assertEqual((group["pairs"], group["gains"], group["losses"]), (1, 0, 1))
            self.assertEqual((group["probes"], group["gained"], group["lost"]), (1, 1, 0))
        no_probes = report.paired_evidence(self.dev, outcomes, traces, rows, None)
        self.assertEqual(no_probes["Same pages, complete"]["probes"], 0)

    def test_grade_is_specific_to_each_source_and_blind_to_system(self):
        case = next(c for c in self.dev.values() if "probe" in c)
        inputs = [{"text": "test", "model": "secret engine"}] * 2
        for reverse in (False, True):
            messages = review.compare_messages(case, *inputs, reverse, [["one"], ["two"]])
            self.assertIn("swapped credit", messages[0]["content"])
            self.assertNotIn("secret engine", messages[1]["content"])
            self.assertNotIn(case["probe"]["question"], messages[1]["content"])
            first = dataset.decode(messages[1]["content"])["A"]["available_pages"]
            self.assertEqual(first, ["two" if reverse else "one"])
