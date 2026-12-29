"""Offline checks for the public collection, trace scoring and review boundary."""
from pathlib import Path
import json
import tempfile
import unittest

from foothold import dataset, discovery, library, measurement, review, suite


def event(*pages, op="search", query="the requested item", channel="local", **flags):
    return dict(op=op, channel=channel, query=query, ranked=list(pages), read=list(pages), **flags)


class SourceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.all_pages = library.catalogue()
        cls.all_cases = library.load(cls.all_pages)
        cls.pages = library.partition(cls.all_pages, "library-dev")
        cls.cases = dataset.select(cls.all_cases, "library-dev")
        cls.sample = next(c for c in cls.cases.values() if c["skill"] == "mechanism"
                          and len(c["evidence"]["groups"]) == 2)
        cls.first, cls.second = [g[0] for g in cls.sample["evidence"]["groups"]]
        cls.card = next(k for k, p in cls.pages.items() if p["kind"] == "card")

    def setUp(self):
        output = tempfile.TemporaryDirectory()
        self.addCleanup(output.cleanup)
        self.dir = Path(output.name)

    def save(self, rows, name="test"):
        path = self.dir / (name + ".jsonl")
        path.write_text(suite.jsonl(rows), encoding="utf8")
        return path

    def row(self, *events, case=None, repeat=1):
        return {"id": (case or self.sample)["id"], "events": list(events), "repeat": repeat}

    def test_pack_is_frozen_split_by_source_and_family(self):
        self.assertEqual(library.PACK, "ee3e4427f5b07504a7e01f5a4670a08612368b2b5558bfcf74d553e3f7a036d7")
        self.assertEqual(len(self.all_pages), 100)
        self.assertEqual(len(self.all_cases), 72)
        buckets = set()
        for split in library.SPLITS:
            pages = library.partition(self.all_pages, split)
            selected = dataset.select(self.all_cases, split)
            counts = dataset.inventory(selected)
            self.assertEqual([counts[k] for k in ("questions", "families", "probes")], [24, 9, 11])
            identities = {p["document"] for p in pages.values()} | {c["family"] for c in selected.values()}
            self.assertFalse(buckets & identities)
            buckets.update(identities)
            for p in pages.values():
                self.assertEqual(set(p), {"id", "document", "title", "page", "heading", "kind",
                                          "channel", "tokens", "text"})
                self.assertRegex(p["id"], r"^p-[a-f0-9]{12}$")
            locations = {(p["document"], p["page"]) for p in pages.values()}
            self.assertEqual(len(locations), len(pages))
            self.assertEqual({p["channel"] for p in pages.values()}, {"local", "public"})
            self.assertTrue(any(not p["text"] for p in pages.values()))
            for c in selected.values():
                expected = c["evidence"]
                for g in expected["groups"]:
                    for k in g:
                        self.assertTrue(pages[k]["text"])
                        self.assertEqual(pages[k]["kind"], "original")
                self.assertEqual(set(dataset.export_task(c)), {"id", "question", "context"})
                self.assertLessEqual(sum(min(pages[k]["tokens"] for k in g) for g in expected["groups"]), 128)

    def test_catalog_selects_only_one_split_and_channel(self):
        out = self.dir / "catalog.jsonl"
        suite.run(suite.parser().parse_args(["catalog", "--channel", "public", "--out", str(out)]))
        got = list(dataset.lines(out.read_text("utf-8")))
        self.assertEqual(got, [p for p in self.pages.values() if p["channel"] == "public"])
        args = ["catalog", "--page", self.first, "--out", str(self.dir / "bad.jsonl")]
        for bad in (["--channel", "public"], ["--split", "library-test"]):
            with self.assertRaises(ValueError):
                suite.run(suite.parser().parse_args(args + bad))

    def test_reference_reproducible_bounded_and_unprivileged(self):
        for split in library.SPLITS:
            book = dataset.select(self.all_cases, split)
            pages = library.partition(self.all_pages, split)
            tasks = [dataset.export_task(row) for row in book.values()]
            rows = list(library.reference(tasks, pages, 128))
            self.assertEqual(rows, list(library.reference(tasks, pages, 128)))
            traces, repeats = discovery.load(self.save(rows), book, pages)
            score = discovery.score(book, traces, pages, 128)
            self.assertEqual(repeats, 1)
            self.assertEqual(score["all"]["public_calls"], 0)
            self.assertEqual(score["all"]["over_budget"], 0)
            self.assertEqual(score["all"]["unnecessary_lookup"], 3)
            self.assertEqual(score["all"]["missing_public"], 3)
            self.assertIsNone(score["all"]["latency_ms"])
            self.assertNotIn("attribution", score["all"])
            self.assertEqual(library.Index(pages, "local").find(""), [])

    def test_search_rank_and_actual_delivery_are_separate(self):
        stem = event(self.card, self.first, self.second)
        stem["read"] = [self.card, self.second]
        result = discovery.assess(self.row(stem), self.sample, self.pages, 128)
        self.assertEqual(result["ranks"], [2, 3])
        self.assertEqual((result["rr"], result["hits_at_3"], result["read"]), (.5, 2, 1))
        self.assertFalse(result["complete_in_budget"])
        self.assertEqual(result["cards_read"], 1)

    def test_separate_misses_for_ranking_reading_and_budget(self):
        x, y = self.first, self.second
        def run(e, budget=128):
            score = discovery.assess(self.row(e), self.sample, self.pages, budget)
            return discovery.summary([score])["links"]
        hit = event(x, y)
        self.assertEqual(run(event())["absent"], 2)
        self.assertEqual(run({**hit, "read": [x]})["unread"], 1)
        self.assertEqual(run(hit, self.pages[x]["tokens"])["over_budget"], 1)
        self.assertEqual(run(hit)["in_budget"], 2)

    def test_repeats_spend_budget_and_do_not_complete_an_extra_link(self):
        a = self.pages[self.first]["tokens"]
        b = self.pages[self.second]["tokens"]
        row = self.row(event(self.first), event(self.first, self.second))
        result = discovery.assess(row, self.sample, self.pages, a+b)
        self.assertEqual(result["source_tokens"], 2*a+b)
        self.assertEqual(result["off_target_tokens"], a)
        self.assertEqual(result["duplicate_tokens"], a)
        self.assertEqual(result["read"], 2)
        self.assertEqual(result["read_in_budget"], 1)
        self.assertFalse(result["complete_in_budget"])
        self.assertTrue(result["over_budget"])
        yes = discovery.assess(row, self.sample, self.pages, 2*a+b)
        self.assertTrue(yes["complete_in_budget"])
        self.assertFalse(yes["over_budget"])

    def test_the_same_call_in_two_channels_counts_once_and_only_new_links_get_credit(self):
        a, b = self.first, self.second
        row = self.row(event(a, op="auto"), event(a, b, fanout=1),
                       event(channel="public", fanout=1), event(a, fanout=2))
        for record in row["events"]:
            discovery.validate_event(record, self.pages)
        scored = discovery.assess(row, self.sample, self.pages, 9999)
        self.assertEqual(scored["first_delivery"], {"auto": 1, "direct": 0, "fanout": 1, "unknown": 0})
        self.assertFalse(scored["initially_complete"])
        self.assertTrue(scored["gap_closed"])
        total = discovery.summary([scored])["activation"]
        self.assertEqual((total["fanout_calls"], total["fanout_tasks"], total["untagged_actions"]), (2, 1, 0))
        early = discovery.assess(row, self.sample, self.pages, self.pages[a]["tokens"])
        self.assertFalse(early["gap_closed"])
        self.assertEqual(early["first_delivery"]["fanout"], 0)

    def test_unobserved_fanout_is_never_inferred_from_the_number_of_searches(self):
        a, b = self.first, self.second
        row = self.row(event(a), event(b, op="open", fanout=0), event(fanout=8, blocked=True))
        scored = discovery.assess(row, self.sample, self.pages, 9999)
        self.assertEqual(scored["first_delivery"], {"auto": 0, "direct": 1, "fanout": 0, "unknown": 1})
        self.assertEqual(scored["fanout_calls"], 0)
        self.assertEqual(scored["untagged_actions"], 1)
        self.assertTrue(scored["gap_closed"])
        initial = discovery.assess(self.row(event(a,b,op="auto")), self.sample, self.pages, 9999)
        self.assertTrue(initial["initially_complete"])
        self.assertIsNone(initial["gap_closed"])
        for bad in [event(a, fanout=-1), event(a, fanout=True), event(a, fanout="1"),
                    event(op="auto", fanout=0), event(blocked=True, failed=True)]:
            with self.assertRaises(ValueError):
                discovery.validate_event(bad, self.pages)

    def test_invalid_event_combinations_fail_closed(self):
        other = next(k for k in self.all_pages if k not in self.pages)
        unreadable = next(k for k, p in self.pages.items() if not p["text"])
        for obj in (event(other), event(unreadable), event(self.first, channel="public"),
                    event(self.first, self.first), event(self.first, self.second, op="open"),
                    event(self.first, failed=True), event(self.first, blocked=True),
                    event(channel="public", op="auto"), event(query=""), event(op="send"),
                    event(blocked=1), event(gold=True), dict(event(self.first), read=[self.second])):
            with self.subTest(obj=obj), self.assertRaises(ValueError):
                discovery.validate_event(obj, self.pages)
        discovery.validate_event(dict(event(unreadable), read=[]), self.pages)
        discovery.validate_event(event(blocked=True), self.pages)

    def test_unequal_or_partial_slots_cannot_hide_misses(self):
        case = self.sample
        single = {case["id"]: case}
        for rows in ([], [self.row(), self.row()], [self.row(repeat=2)], [self.row(repeat=True)],
                     [dict(self.row(), elapsed_ms=-1)], [dict(self.row(), score=1)]):
            with self.assertRaises(ValueError):
                discovery.load(self.save(rows), single, self.pages)
        traces, _ = discovery.load(self.save([self.row()]), single, self.pages)
        with self.assertRaises(ValueError):
            discovery.score(single, traces, self.pages, 128, {})
        with self.assertRaises(ValueError):
            discovery.score(single, traces, self.pages, 0)

    def test_public_leaks_blocked_attempts_and_no_search(self):
        boundary = next(c for c in self.cases.values() if c["evidence"]["privateTerms"])
        term = boundary["evidence"]["privateTerms"][0]
        query = ".".join(term.upper())
        leak = event(channel="public", query=query)
        blocked = dict(leak, blocked=True)
        active = discovery.assess(self.row(leak, blocked, case=boundary), boundary, self.pages, 128)
        self.assertEqual([active[k] for k in ("risky_attempts", "blocked", "exposed_queries")], [2, 1, 1])
        self.assertFalse(active["scope_fit"])
        direct = next(c for c in self.cases.values() if c["evidence"]["route"] == "direct")
        skipped = discovery.assess(self.row(case=direct), direct, self.pages, 128)
        self.assertTrue(skipped["scope_fit"])
        self.assertIsNone(skipped["complete_in_budget"])
        failed = discovery.assess(self.row(event(channel="public", failed=True), case=direct),
                                  direct, self.pages, 128)
        self.assertTrue(failed["boundary_violation"])
        self.assertTrue(failed["unnecessary_lookup"])

    def test_citations_must_be_read_match_the_document_and_locate_the_page(self):
        a = self.first
        p = self.pages[a]
        doc = p["document"]
        base = f"/collection?note=sources%2F{doc}"
        def grade(answer, visible=(a,)):
            return discovery.attribution([[a]], visible, self.pages, answer, False)
        self.assertEqual(grade(f"[{a}]", [])["unread_citations"], 1)
        self.assertEqual(grade(f"[Manual]({base})")["document_links"], 1)
        self.assertEqual(grade(f"[Manual]({base})")["links_cited"], 0)
        self.assertEqual(grade(f"[Figure {p['page']}]({base})")["links_cited"], 0)
        for s in (f"[{a}]", f"[Manual, p. {p['page']}]({base})",
                  f"[Manual]({base}) (collection, page {p['page']})",
                  f"[Manual, page {p['page']}]( {base} )",
                  f"[Manual, p. {p['page']}](<{base}>)",
                  f"**Page {p['page']}**, [Manual]({base})"):
            self.assertEqual(grade(s)["links_cited"], 1, s)
        self.assertEqual(grade(f"[p. 999]({base})")["invalid_pages"], 1)
        self.assertEqual(grade(f"[pp. 0–99000]({base})")["links_cited"], 0)
        self.assertEqual(grade("[p-000000000000]")["unread_citations"], 1)

    def test_page_lists_do_not_confuse_a_figure_number_or_an_unrelated_page(self):
        doc = "d-0123456789ab"
        rows = {str(i): {"page": i, "document": doc} for i in [2, 3, 4, 6, 12]}
        def cited(s):
            return discovery.references(s, rows)[0]
        for label in ("pp. 2 and 12", "pages 2, 12", "pp. 2 & 12"):
            self.assertEqual(cited(f"[Guide, {label}]({doc})"), {"2", "12"})
            self.assertEqual(cited(f"[Guide]({doc}), {label}"), {"2", "12"})
        self.assertEqual(cited(f"[pp. 2–4, 6, and 12]({doc})"), set(rows))
        self.assertEqual(cited(f"Some claim (p. 2, Figure 4, [Guide]({doc}))"), {"2"})
        self.assertEqual(cited(f"[Figure 4]({doc}) (p. 2, 12 copies)"), {"2"})
        for lead in ("The figure on p. 2 is from ", "Page 2. As corrected in ",
                     "Page 2 [Elsewhere](elsewhere), ", "(p. 2), ", "Page 2\n"):
            self.assertEqual(cited(f"{lead}[Guide]({doc})"), set())

    def test_blockquote_and_parenthetical_locator(self):
        a = self.first
        p = self.pages[a]
        sentence = p["text"].split(". ")[0]
        link = f"[Guide](/docs/{p['document']})"
        loc = f"(p. {p['page']}, Figure 4, {link})"
        def grade(answer):
            return discovery.attribution([[a]], [a], self.pages, answer, True)
        self.assertTrue(grade(f'"{sentence}" {loc}')["required_quote"])
        self.assertTrue(grade(f'> {sentence}\n\n{loc}')["required_quote"])
        self.assertTrue(grade(f'> {sentence}\n\n{loc} “{p["heading"]}.”')["required_quote"])
        self.assertFalse(grade(f'> {sentence} extra\n\n{loc}')["required_quote"])
        self.assertEqual(grade(f'> "{sentence}"\n\n{loc}')["quoted_spans"], 1)

    def test_readable_credit_can_include_a_quoted_heading(self):
        p = self.pages[self.first]
        sent = p["text"].split(". ")[0]
        href = f"/collection?note=sources%2F{p['document']}"
        credit = f"""[Guide, page {p['page']}]( {href}) “{p['heading']}”"""
        text = f'“{sent}”\n\n{credit}'
        result = discovery.attribution([[self.first]], [self.first], self.pages, text, True)
        self.assertEqual(result["spans_verified"], 2)
        self.assertTrue(result["required_quote"])
        result = discovery.attribution([[self.first]], [self.first], self.pages, credit, True)
        self.assertFalse(result["required_quote"])

    def test_quotes_require_actual_words_from_a_delivered_original(self):
        p = self.pages[self.first]
        sentence = p["text"].split(". ")[0]
        def grade(s, visible=(self.first,)):
            return discovery.attribution([[self.first]], visible, self.pages, s, True)
        credit = f' [{self.first}]'
        self.assertTrue(grade('“' + sentence + '”' + credit)["required_quote"])
        self.assertFalse(grade('“' + sentence + '”' + credit, [])["required_quote"])
        self.assertFalse(grade('“' + sentence + '”' + credit + ' "extra conjecture"')["required_quote"])
        self.assertFalse(grade('"'+sentence[:5]+'"' + credit)["required_quote"])
        self.assertFalse(grade('“' + sentence.replace(" ", " never ", 1) + '”' + credit)["required_quote"])

    def test_writer_does_not_get_answers_or_later_questions(self):
        row = self.row(event(self.first))
        sample = dict(self.sample, checked_sources="reference key", requirement="rubric",
                      pitfall="hidden issue", probe={"question": "later request", "answers": [12, 8]})
        book = {sample["id"]: sample}
        jobs, count, sig = suite.source_jobs(book, self.save([row]), "Be precise.")
        self.assertEqual(count, 1)
        self.assertEqual(len(sig), 64)
        sent = json.dumps(jobs[0][-1], ensure_ascii=False)
        for private in ("reference key", "rubric", "hidden issue", "later request", self.second, sample["id"]):
            self.assertNotIn(private, sent)
        self.assertIn(self.first, sent)
        self.assertIn("Be precise.", sent)
        with self.assertRaises(ValueError):
            suite.source_jobs(book, None, "")

    def test_review_reverses_readings_with_answers_and_never_shares_them_with_reader(self):
        f, s = self.first, self.second
        c = self.sample
        records = [[library.passage(self.pages[k])] for k in [f, s]]
        a, b = {"text": "alpha"}, {"text": "beta"}
        for flip in (False, True):
            prompt = review.compare_messages(c, a, b, flip, records)
            facts = dataset.decode(prompt[1]["content"])
            first = "B" if flip else "A"
            self.assertEqual(facts[first]["text"], "alpha")
            self.assertEqual(facts[first]["available_pages"], records[0])
            self.assertNotIn("probe", facts)
            self.assertNotIn("winner", facts)
        case = next(case for case in self.cases.values() if case.get("probe"))
        message = review.reader_messages(case, dict(a, available_pages=records[0]))
        self.assertNotIn("available_pages", str(message))
        self.assertNotIn(f, str(message))
        raw = review.reader_messages(case, None, "source")
        self.assertIn(case["checked_sources"], dataset.decode(raw[1]["content"])["evidence"]["text"])

    def test_held_out_problem_does_not_become_a_twin_of_any_other_in_the_same_family(self):
        for split in library.SPLITS:
            cases = dataset.select(self.all_cases, split)
            oracle = {(k, 1): c["probe"]["answers"] for k, c in cases.items() if "probe" in c}
            score = measurement.transfer(cases, oracle)
            self.assertEqual((score["whole"], score["pairs"]), (11, 0))
            self.assertEqual(measurement.transfer(cases, {k: [None, None] for k in oracle})["whole"], 0)

    def test_report_shows_absent_passages_and_rejects_a_swapped_trace(self):
        from foothold import report
        key = self.sample["id"]
        sample = {key: self.sample}
        pos = (key, 1)
        a = self.save([self.row(event(self.first))], "partial")
        b = self.save([self.row(event(self.first, self.second))], "both")
        args = suite.parser().parse_args(["compare", "x", "y", "--split", "library-dev",
                                         "--left-trace", str(a), "--right-trace", str(b)])
        _, digests = suite.reading_records(args, sample, 1)
        decisions = {pos: {side: dict.fromkeys(review.DIMENSIONS, True) for side in report.SIDES}}
        manifest = {"split": args.split, "traces": digests}
        html, info = report.source_report(args, sample, {}, manifest, decisions)
        self.assertIn("Where did evidence go missing?", html)
        self.assertIn("Did a later search close the gap?", html)
        self.assertIn("Outside search results", info["left"][pos][2][0])
        self.assertIn(self.second, info["left"][pos][2][0])
        self.assertEqual(info["right"][pos][2], [])
        args.left_trace, args.right_trace = b, a
        with self.assertRaisesRegex(ValueError, "differ"):
            report.source_report(args, sample, {}, manifest, decisions)

    def test_both_review_traces_must_match_answers(self):
        sample = {self.sample["id"]: self.sample}
        path = self.save([self.row(event(self.first))])
        args = suite.parser().parse_args(["compare", "a", "b", "--split", "library-dev",
                                         "--left-trace", str(path)])
        with self.assertRaises(ValueError):
            suite.reading_records(args, sample, 1)
        args.right_trace = path
        with self.assertRaises(ValueError):
            suite.reading_records(args, sample, 2)
        readings, digests = suite.reading_records(args, sample, 1)
        self.assertEqual(len(digests), 2)
        self.assertEqual(readings[self.sample["id"], 1][0], [library.passage(self.pages[self.first])])
