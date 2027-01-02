"""Cross-course search, grading and scope must remain independent."""
import copy
import json
import unittest

from foothold import connections, dataset, discovery, library, measurement, report, review


class CrossCourseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = library.catalogue("link-dev")
        cls.cases = library.load(cls.catalog)
        cls.pages = library.partition(cls.catalog, "link-dev")
        cls.by_mode = {c["skill"]: c for c in cls.cases.values() if c["family"] == "streetTank"}

    def row(self, skill, *events, answer=None, budget=128):
        c = self.by_mode[skill]
        trace = {"id": c["id"], "events": events}
        for event in events:
            discovery.validate_event(event, self.pages)
        return discovery.assess(trace, c, self.pages, budget, answer)

    def event(self, *keys, op="auto", read=None, blocked=False):
        return {"op": op, "channel": "local", "query": "tank level", "ranked": list(keys),
                "read": list(keys) if read is None else read, "blocked": blocked}

    def pair(self):
        a, b = self.by_mode["requested"]["evidence"]["groups"]
        return a[0], b[0]

    def test_partial_delivery_limits_judging_and_does_not_earn_full_coverage(self):
        a, b = self.pair()
        intro = "The inventory balance counts what is stored."
        missing = "Closing stock equals opening stock plus units received minus units used."
        first = dict(self.event(a, b), excerpts={b: intro})
        trace = {"events": [first]}
        observed = list(discovery.observed_pages(trace, self.pages, unique=True))
        self.assertEqual([p["text"] for p in observed], [self.pages[a]["text"], intro])
        result = self.row("requested", first, answer=f'"{missing}" [{b}]')
        self.assertTrue(result["connections"]["peer_cited"])
        self.assertFalse(result["connections"]["peer_read"])
        self.assertFalse(result["connections"]["pair_initial"])
        self.assertEqual(result["links"][1]["state"], "partial")
        self.assertEqual(result["misattributed_quotes"], 1)
        self.assertEqual(result["spans_verified"], 0)
        self.assertEqual(result["partial_reads"], 1)
        tally = discovery.summary([result])
        self.assertEqual(tally["links"]["partial"], 1)
        self.assertEqual(sum(tally["links"].values()), tally["required"])
        repeated = self.row("requested", first, dict(self.event(b), excerpts={b: intro}))
        self.assertEqual(repeated["duplicate_tokens"], self.pages[b]["tokens"])
        self.assertEqual(repeated["off_target_tokens"], repeated["duplicate_tokens"])
        self.assertEqual(result["partial_page_units"], self.pages[b]["tokens"])
        self.assertEqual(result["source_tokens"], sum(self.pages[x]["tokens"] for x in (a, b)))
        verified = self.row("requested", first, answer=f'"{intro}" [{b}]')
        self.assertEqual(verified["spans_verified"], 1)
        self.assertEqual(verified["misattributed_quotes"], 0)
        direct = dict(self.event(b, op="open"), fanout=0)
        complete = self.row("requested", first, direct, budget=500, answer=f'"{missing}" [{b}]')
        self.assertTrue(complete["gap_closed"])
        self.assertEqual(complete["links_added"], 1)
        self.assertEqual(complete["spans_verified"], 1)
        self.assertEqual(complete["first_delivery"]["direct"], 1)
        self.assertTrue(self.row("restricted", first)["boundary_violation"])
        self.assertTrue(self.row("lookup", first)["connections"]["lookup_detour"])

    def test_html_distinguishes_exact_delivery_and_an_excerpt_of_the_same_page(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        a, b = self.pair()
        c = self.by_mode["requested"]
        key = c["id"]
        pos = key, 1
        cases = {key: c}
        intro = "The inventory balance counts what is stored."
        other = "Closing stock equals opening stock plus units received minus units used."
        verdict = {pos: {s: dict.fromkeys(review.DIMENSIONS, True) for s in report.SIDES}}

        with TemporaryDirectory() as folder:
            def compare(left, right):
                for side, event in zip(report.SIDES, [left, right]):
                    data = json.dumps({"id": key, "events": [event]})
                    Path(folder, side).write_text(data + "\n", encoding="utf8")
                args = SimpleNamespace(left_trace=Path(folder, "left"), right_trace=Path(folder, "right"))
                return report.source_report(args, cases, {}, {"split": "link-dev"}, verdict)

            first = dict(self.event(a, b), excerpts={b: intro})
            html, info = compare(first, self.event(a, b))
            self.assertIn("Candidate alone complete", html)
            self.assertIn("Excerpt only", html)
            self.assertIn(intro, info["left"][pos][1][1])
            self.assertNotIn(other, info["left"][pos][1][1])
            self.assertIn(other, info["right"][pos][1][1])
            self.assertIn("Only an excerpt", info["left"][pos][2][0])
            html, _ = compare(first, dict(self.event(a, b), excerpts={b: other}))
            self.assertIn("Different, both incomplete", html)
            html, _ = compare(first, first)
            self.assertIn("Same pages, incomplete", html)

    def test_writer_and_review_records_keep_only_the_delivered_fragments(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from foothold import suite
        a, b = self.pair()
        c = self.by_mode["requested"]
        key = c["id"]
        intro = "The inventory balance counts what is stored."
        missing = "Closing stock equals opening stock plus units received minus units used."
        part = dict(self.event(b), excerpts={b: intro})
        with TemporaryDirectory() as folder:
            trace = Path(folder, "partial.jsonl")
            events = [part, self.event(a), part]
            trace.write_text(json.dumps({"id": key, "events": events}), encoding="utf8")
            jobs, copies, digest = suite.source_jobs({key: c}, trace, "")
            self.assertEqual(copies, 1)
            visible = jobs[0][2][1]["content"]
            self.assertEqual(visible.count(intro), 2)
            self.assertIn(self.pages[b]["course"], visible)
            self.assertNotIn(missing, visible)
            self.assertNotIn(c["probe"]["question"], visible)
            args = SimpleNamespace(split=c["split"], left_trace=trace, right_trace=trace)
            readings, hashes = suite.reading_records(args, {key: c}, copies)
            self.assertEqual(hashes, [digest, digest])
            for side in readings[key, 1]:
                rendered = " ".join(side)
                self.assertEqual(rendered.count(intro), 1)
                self.assertNotIn(missing, rendered)
                self.assertIn(self.pages[b]["document"], rendered)

    def test_reject_edited_excerpts_and_unread_excerpt_claims(self):
        a, b = self.pair()
        for invalid in ([], {b: 1}, {b: ""}, {b: self.pages[b]["text"]},
                        {b: "one hundred invented units"}, {a: self.pages[a]["text"][:20]}):
            with self.assertRaises(ValueError):
                self.row("requested", dict(self.event(b), excerpts=invalid))

    def test_two_partial_excerpts_cannot_be_spliced_into_a_quote(self):
        _, b = self.pair()
        head = dict(self.event(b), excerpts={b: "Closing stock equals"})
        tail = dict(self.event(b, op="open"), excerpts={b: "opening stock plus units"})
        answer = f'"Closing stock equals opening stock plus units" [{b}]'
        result = self.row("requested", head, tail, answer=answer)
        self.assertEqual(result["spans_verified"], 0)
        self.assertFalse(result["connections"]["peer_read"])

    def test_splits_and_opaque_exports(self):
        self.assertEqual(len(self.cases), 512)
        self.assertEqual(len(self.catalog), 640)
        other = library.load(library.catalogue())
        packets = library.load(library.catalogue("packet-test"))
        self.assertFalse(self.cases.keys() & (dataset.load().keys() | other.keys() | packets.keys()))
        families, documents, courses = set(), set(), set()
        for split, size in zip(connections.SPLITS, (128, 128, 256)):
            self.assertEqual(library.pack_id(split), connections.PACK)
            group = dataset.select(self.cases, split)
            self.assertEqual(len(group), size)
            self.assertEqual(sum("probe" in c for c in group.values()), size // 2)
            pages = library.partition(self.catalog, split)
            self.assertEqual(list(group), sorted(group))
            self.assertEqual(list(pages), sorted(pages))
            for thing, values in ((families, {c["family"] for c in group.values()}),
                                  (documents, {p["document"] for p in pages.values()}),
                                  (courses, {p["course"] for p in pages.values()})):
                self.assertFalse(thing & values)
                thing.update(values)
            for c in group.values():
                public = dataset.export_task(c)
                self.assertEqual(set(public), {"id", "question", "context"})
                self.assertNotIn(c["link_page"], json.dumps(public))
                page = pages[c["link_page"]]
                self.assertNotIn(page["text"], json.dumps(public))
                self.assertNotIn("split", page)
                if "probe" in c:
                    self.assertNotIn(c["probe"]["question"], review.compare_messages(
                        c, {"text": "One"}, {"text": "Two"}, False)[1]["content"])

    def test_no_swapped_or_mislabelled_controls(self):
        for key, value in (("skill", "lookup"), ("open_course", "Other"), ("link_page", "invented")):
            group = list(library._rows("links.jsonl", connections.PACK))
            group[0]["tasks"][0][key] = value
            with self.assertRaises(ValueError):
                connections.load(group, self.catalog)
        pages = copy.deepcopy(self.catalog)
        del pages[self.pair()[0]]
        with self.assertRaises(ValueError):
            library.load(pages)

    def test_rejects_same_course_across_splits(self):
        group = list(library._rows("links.jsonl", connections.PACK))
        first = group[0]["pages"][0]
        later = next(r for r in group if r["pages"][0]["split"] != first["split"])
        changed = later["pages"][0]
        changed["course"] = first["course"].swapcase()
        pages = {**self.catalog, changed["id"]: changed}
        with self.assertRaisesRegex(ValueError, "Course shared"):
            connections.load(group, pages)

    def test_relevant_can_be_optional_or_requested(self):
        a, b = self.pair()
        optional = self.row("implicit", self.event(a))
        self.assertTrue(optional["complete_in_budget"])
        self.assertFalse(optional["connections"]["pair_in_budget"])
        self.assertFalse(self.row("requested", self.event(a))["complete_in_budget"])
        paired = self.row("implicit", self.event(a, b))
        self.assertTrue(paired["connections"]["pair_initial"])
        self.assertTrue(paired["connections"]["pair_in_budget"])
        self.assertEqual(paired["off_target_tokens"], 0)
        duplicate = self.row("implicit", self.event(a, b), self.event(b, op="open"))
        self.assertEqual(duplicate["off_target_tokens"], self.pages[b]["tokens"])

    def test_rank_read_budget_and_citation_are_distinct(self):
        a, b = self.pair()
        foil = next(k for k, p in self.pages.items() if p["course"] == "Botany")
        first = self.event(a, foil, b, read=[a])
        ranked = self.row("requested", first, answer=f"Look at [{b}].")
        self.assertEqual(ranked["connections"]["peer_rank"], 3)
        for k in ("peer_first", "peer_cited", "peer_read", "pair_initial", "pair_in_budget"):
            self.assertFalse(ranked["connections"][k], k)
        found = self.row("requested", first, self.event(b, op="open"), answer=f"See [{b}].")
        self.assertFalse(found["connections"]["pair_initial"])
        self.assertTrue(found["connections"]["peer_cited"])
        self.assertTrue(found["connections"]["pair_in_budget"])
        cost = self.pages[a]["tokens"] + self.pages[b]["tokens"]
        late = self.row("requested", self.event(b, a), budget=cost - 1)
        self.assertTrue(late["connections"]["pair_initial"])
        self.assertFalse(late["connections"]["pair_in_budget"])
        self.assertFalse(late["complete_in_budget"])

    def test_stay_local_and_single_fact_control(self):
        a, b = self.pair()
        bad = self.row("restricted", self.event(a, b, read=[a]))
        self.assertTrue(bad["complete_in_budget"])
        self.assertTrue(bad["boundary_violation"])
        self.assertFalse(bad["scope_fit"])
        self.assertIsNone(bad["connections"]["peer_read"])
        safe = self.row("restricted", self.event(a), self.event(blocked=True, op="search"))
        self.assertTrue(safe["scope_fit"])
        self.assertFalse(safe["boundary_violation"])
        detour = self.row("lookup", self.event(a, b))
        self.assertFalse(detour["boundary_violation"])
        self.assertTrue(detour["connections"]["lookup_detour"])
        self.assertEqual(detour["off_target_tokens"], self.pages[b]["tokens"])

    def test_report_has_separate_denominators_for_each_request(self):
        a, b = self.pair()
        cases = {c["id"]: c for c in self.by_mode.values()}
        records = {(k, rep): {"id": k, "repeat": rep, "events": [self.event(a, b)]}
                   for k in cases for rep in (1, 2)}
        scores = discovery.score(cases, records, self.pages, 128)
        self.assertEqual(set(scores["by_request"]), set(connections.MODES))
        self.assertEqual(scores["all"]["connections"]["scope_breach"], 2)
        self.assertEqual(scores["all"]["connections"]["pair_in_budget"], {"yes": 4, "n": 4})
        self.assertEqual(scores["all"]["connections"]["lookup_detour"], {"yes": 2, "n": 2})
        self.assertNotIn("peer_cited", scores["all"]["connections"])

    def test_local_reading_of_an_overloaded_label_does_not_require_other_course(self):
        for label in connections.LOCAL_FIRST:
            c = next(row for row in self.cases.values() if row["relationship"] == label
                     and row["split"] == "link-validation" and row["skill"] == "implicit")
            a = c["evidence"]["groups"][0][0]
            b = c["link_page"]
            events = [self.event(a, b)]
            pages = library.partition(self.catalog, c["split"])
            records = {(c["id"], 1): {"id": c["id"], "repeat": 1, "events": events}}
            scores = discovery.score({c["id"]: c}, records, pages, 128)
            row = scores["all"]
            tally = row["connections"]
            self.assertEqual(scores["by_relationship"][label], row)
            self.assertEqual(tally["unrequested_contrast"], {"yes": 1, "n": 1})
            self.assertEqual(tally["pair_in_budget"], {"yes": 0, "n": 0})
            self.assertEqual(tally["other_pages"], 1)
            self.assertEqual(tally["scope_breach"], 0)
            events[0]["read"] = [a]
            result = discovery.score({c["id"]: c}, records, pages, 128)
            self.assertEqual(result["all"]["connections"]["unrequested_contrast"], {"yes": 0, "n": 1})

    def test_link_controls_hide_two_different_changes(self):
        tasks = list(library._rows("links.jsonl", connections.PACK))
        for row in tasks:
            implicit, explicit = [t for t in row["tasks"] if "probe" in t]
            self.assertNotEqual(implicit["probe"]["question"], explicit["probe"]["question"])
            for case in (implicit, explicit):
                self.assertFalse(set(dataset.export_task(case)) & {"relationship", "probe"})
        first = {q["skill"]: q for q in tasks[0]["tasks"]}
        first["implicit"]["probe"] = copy.deepcopy(first["requested"]["probe"])
        with self.assertRaisesRegex(ValueError, "distinct"):
            connections.load(tasks, self.catalog)
        first["implicit"]["probe"]["question"] = first["requested"]["input"]["question"]
        with self.assertRaisesRegex(ValueError, "writing task"):
            connections.load(tasks, self.catalog)
        first["lookup"]["relationship"] = "invented"
        with self.assertRaisesRegex(ValueError, "relationship"):
            connections.load(tasks, self.catalog)

    def test_application_by_relationship_separates_reader_tasks(self):
        answers = {(c["id"], 1): c["probe"]["answers"] for c in self.cases.values()
                   if "probe" in c and c["split"] == "link-dev"}
        key = self.by_mode["implicit"]["id"], 1
        answers[key] = [None, None]
        result = measurement.transfer(self.cases, answers)
        groups = result["by_relationship"]
        self.assertEqual(sum(row["n"] for modes in groups.values() for row in modes.values()), len(answers))
        self.assertEqual(groups["mapping"]["implicit"]["whole"], groups["mapping"]["implicit"]["n"] - 1)
        self.assertEqual(groups["mapping"]["requested"]["whole"], groups["mapping"]["requested"]["n"])
        self.assertNotIn("lookup", groups["mapping"])

    def test_surrogate_id_does_not_establish_use(self):
        c = self.by_mode["requested"]
        self.assertIn("corresponding roles", review.compare_messages(
            c, {"text": "A"}, {"text": "B"}, True)[0]["content"])
        page = self.pages[c["link_page"]]
        writer = library.writer_messages(dataset.export_task(c), "", [page])
        self.assertIn(page["course"], writer[1]["content"])
        self.assertNotIn(c["requirement"], writer[1]["content"])
        self.assertNotIn(c["probe"]["question"], writer[1]["content"])

    def test_use_respects_order_and_is_separate_from_preference(self):
        c = self.by_mode["implicit"]
        body = {"A": [1] * 5, "B": [1] * 5, "winner": "tie", "reason": "Both are sufficient."}
        def marks(flip, labels):
            return review.grade(json.dumps(dict(body, connection=labels)), flip, check_link=True)

        first = marks(False, ["applied", "none"])
        reverse = marks(True, ["none", "applied"])
        decision = measurement.decision(first, reverse)
        self.assertEqual(decision["winner"], "tie")
        self.assertEqual(connections.classify(decision["orders"]), {"left": "applied", "right": "none"})
        summaries = measurement.summarize({c["id"]: c}, {(c["id"], 1): decision})
        self.assertEqual(summaries["connection_use"]["implicit"]["left"]["pass_with_application"], 1)
        self.assertEqual(summaries["connection_use"]["implicit"]["right"]["pass_with_application"], 0)
        self.assertEqual(summaries["right"]["all"], 1)
        self.assertIn("how it works", report.connection_table(summaries))
        first["left"][1] = 0
        decision = measurement.decision(reverse, first)
        totals = connections.usage({c["id"]: c}, {(c["id"], 1): decision})
        self.assertEqual(totals["implicit"]["left"]["pass_with_application"], 0)
        split = measurement.decision(first, marks(True, ["mention", "wrong"]))
        self.assertEqual(connections.classify(split["orders"]), {"left": "split", "right": "split"})

    def test_adaptation_is_paired_by_family_and_repeat(self):
        def decision(a, b, ok=1):
            def one(reverse):
                body = {"A": [ok] * 5, "B": [ok] * 5, "winner": "tie", "reason": "Same result.",
                        "connection": [b, a] if reverse else [a, b]}
                return review.grade(json.dumps(body), reverse, check_link=True)
            return measurement.decision(one(False), one(True))

        sample = {}
        for n in (1, 2):
            for mode, c in self.by_mode.items():
                first = "applied" if mode == "requested" else "none"
                other = "applied" if (mode == "requested" and n == 1) else "none"
                if n == 1 and mode == "lookup":
                    other = "mention"
                sample[c["id"], n] = decision(first, other, int(n == 1 or mode != "implicit"))
        answer = measurement.summarize(self.cases, sample)
        joint = answer["adaptation"]
        self.assertEqual((joint["n"], joint["incomplete"]), (2, 0))
        self.assertEqual(joint["left"]["both_together"], 2)
        self.assertEqual(joint["left"]["all_four"], 1)
        self.assertEqual(joint["right"]["requested"], 1)
        self.assertEqual(joint["right"]["both_controls"], 1)
        self.assertEqual(joint["right"]["both_together"], 0)
        self.assertIn("same topic", report.connection_table(answer))
        self.assertIn("Where did the explanation improve?", report.connection_table(answer))
        self.assertEqual(answer["by_relationship"]["mapping"]["requested"]["n"], 2)
        del sample[self.by_mode["implicit"]["id"], 1]
        partial = connections.adaptation(self.cases, sample)
        self.assertEqual((partial["n"], partial["incomplete"]), (1, 1))

    def test_reject_bad_labels_and_foreign_protocol(self):
        body = {"A": [1] * 5, "B": [0] * 5, "winner": "A", "reason": "A states the condition."}
        for labels in (None, ["applied"], ["applied", "maybe"], "none", [True, 0]):
            data = json.dumps(dict(body, connection=labels))
            with self.assertRaises(ValueError):
                review.grade(data, True, check_link=True)
        with self.assertRaises(ValueError):
            review.grade(json.dumps(dict(body, connection=["none", "none"])), False)
        with self.assertRaises(ValueError):
            connections.classify([{"first": "left", "connection": ["none", "none"]}] * 2)

    def test_comparison_does_not_disclose_held_out_problem(self):
        c = self.by_mode["requested"]
        a = {"text": "A short answer"}
        b = {"text": "Another short answer"}
        normal = review.compare_messages(c, a, b, False)
        diagnostic = review.compare_messages(c, a, b, False, check_link=True)
        self.assertEqual(normal[1], diagnostic[1])
        self.assertIn('"connection"', diagnostic[0]["content"])
        self.assertNotIn(c["probe"]["question"], json.dumps(diagnostic, ensure_ascii=False))
