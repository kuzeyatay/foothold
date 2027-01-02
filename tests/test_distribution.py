"""The downloadable program must work outside this checkout, without site packages."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile

from foothold import __version__, dataset, library, passages


ROOT = Path(__file__).resolve().parents[1]


class DistributionTests(unittest.TestCase):
    def setUp(self):
        output = tempfile.TemporaryDirectory()
        self.addCleanup(output.cleanup)
        self.work = Path(output.name)

    def command(self, *args, ok=True):
        # Isolate from the checkout, environment and third-party site packages.
        run = subprocess.run([sys.executable, "-B", "-I", "-S", *args], cwd=self.work,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        self.assertEqual(run.returncode == 0, ok, run.stderr.decode("utf8", "replace"))
        return run.stdout.decode("utf8")

    def test_original_command_points_to_the_suite(self):
        result = subprocess.run([sys.executable, "-B", "-S", "-m", "foothold", "--help"],
                                cwd=ROOT, check=True, stdout=subprocess.PIPE, timeout=30)
        help_text = " ".join(result.stdout.decode("utf8").split())
        self.assertIn("python -m foothold.suite --help", help_text)
        self.assertIn("--reads", help_text)

    def test_repeatable_distribution_and_isolated_use(self):
        app = self.work / "standalone suite.pyz"
        again = self.work / "again.pyz"
        for path in (app, again):
            self.command(ROOT / "scripts" / "package_suite.py", path)
        self.assertEqual(app.read_bytes(), again.read_bytes())
        with zipfile.ZipFile(app) as package:
            self.assertIsNone(package.testzip())
            self.assertEqual(set(package.namelist()), {
                "LICENSE", "NOTICE.md", "docs/SUITE.md", "docs/SOURCES.md", "docs/PLOTS.md", "__main__.py", "foothold/__init__.py",
                "foothold/dataset.py", "foothold/measurement.py", "foothold/benchmark.jsonl",
                "foothold/report.py", "foothold/review.py", "foothold/style.py",
                "foothold/suite.py", "foothold/transport.py",
                "foothold/curves.py", "foothold/curves.jsonl",
                "foothold/passages.py", "foothold/passages.jsonl", "docs/PASSAGES.md",
                "foothold/packets.jsonl", "foothold/library.py", "foothold/library.jsonl", "foothold/discovery.py", "foothold/discovery.jsonl",
                "foothold/connections.py", "foothold/links.jsonl", "docs/CONNECTIONS.md",
            })
        self.assertIn(__version__, self.command(app, "--version"))
        self.assertIn(dataset.PACK, self.command(app, "list"))
        export = self.work / "writer.jsonl"
        self.command(app, "export", "--smoke", "--out", export)
        tasks = [json.loads(s) for s in export.read_bytes().splitlines()]
        expected = dataset.select(dataset.load(), smoke=True)
        self.assertEqual(tasks, [dataset.export_task(r) for r in expected.values()])
        self.assertTrue(all(set(row) == {"id", "context", "question"} for row in tasks))
        # Never silently overwrite a writer's file.
        self.command(app, "export", "--split", "test", "--out", export, ok=False)
        self.assertEqual(tasks, [json.loads(s) for s in export.read_bytes().splitlines()])

        output = self.work / "answers.jsonl"
        plan = self.command(app, "write", "--smoke", "--out", output)
        self.assertIn("Offline plan", plan)
        self.assertFalse(output.exists())
        self.assertFalse(Path(str(output) + ".work").exists())
        self.assertIn(passages.PACK, self.command(app, "list"))
        for split in passages.SPLITS:
            expected = dataset.select(passages.load(), split)
            rows = self.command(app, "export", "--split", split).splitlines()
            self.assertEqual([json.loads(s) for s in rows],
                             [dataset.export_task(r) for r in expected.values()])
            self.assertIn("Offline plan", self.command(app, "write", "--split", split, "--out", output))
        for split in dataset.SPLITS:
            with self.subTest(split=split):
                expected = dataset.select(dataset.load(), split)
                lines = self.command(app, "export", "--split", split).split("\n")
                self.assertEqual([json.loads(s) for s in lines if s],
                                 [dataset.export_task(r) for r in expected.values()])

    def test_chart_workflow_in_isolated_application(self):
        app = self.work / "standalone.pyz"
        self.command(ROOT / "scripts" / "package_suite.py", app)
        split = ["--split", "curve-validation"]
        rows = [json.loads(s) for s in self.command(app, "export", *split).splitlines()]
        self.assertEqual(len(rows), 15)
        self.assertTrue(all(set(row) == {"id", "context", "question"} for row in rows))
        answers, traces = self.work / "answers.jsonl", self.work / "traces.jsonl"
        answers.write_text("".join(json.dumps({"id": r["id"], "text": "No chart"}) + "\n"
                                   for r in rows), encoding="utf8")
        jobs = [json.loads(s) for s in self.command(app, "grid", answers, *split).splitlines()]
        self.assertEqual(len(jobs), len(rows))
        for j in jobs:
            self.assertTrue(j.pop("positions"))
            j.update(unreadable=0, series=[])
        traces.write_text("".join(json.dumps(j) + "\n" for j in jobs), encoding="utf8")
        audit = json.loads(self.command(app, "check-plots", answers, traces, *split))
        self.assertEqual(audit["all"]["flags"], {"missing": 5})
        self.assertEqual(audit["manifest"]["requests"], 0)
        self.command(app, "check-plots", answers, traces, "--split", "curve-test", ok=False)

    def test_data_only_archive_matches_public_exports(self):
        runner = self.work / "suite.pyz"
        data = self.work / "inputs.zip"
        self.command(ROOT / "scripts" / "package_suite.py", runner, "--sources", data)
        with zipfile.ZipFile(data) as bundle:
            self.assertEqual(len(bundle.namelist()), 30)
            for split in library.ALL_SPLITS:
                if split in library.PACKET_SPLITS:
                    selection = bundle.read(split + "/selection.jsonl").decode("utf8")
                    self.assertEqual(selection, self.command(runner, "select", "--split", split).replace("\r\n", "\n"))
                visible = bundle.read(split + "/questions.jsonl").decode("utf8")
                self.assertEqual(visible, self.command(runner, "export", "--split", split).replace("\r\n", "\n"))
                for line in visible.splitlines():
                    self.assertEqual(set(json.loads(line)), {"id", "question", "context"})
                for channel in library.CHANNELS:
                    pages = bundle.read(f"{split}/{channel}.jsonl").decode("utf8")
                    self.assertEqual(pages, self.command(runner, "catalog", "--split", split,
                                                       "--channel", channel).replace("\r\n", "\n"))
                    for line in pages.splitlines():
                        fields = {"id", "document", "title", "kind", "channel", "page", "heading", "text", "tokens"}
                        if split in library.LINK_SPLITS:
                            fields.add("course")
                        self.assertEqual(set(json.loads(line)), fields)

    def test_cross_course_workflow_without_an_account(self):
        app = self.work / "links.pyz"
        self.command(ROOT / "scripts" / "package_suite.py", app)
        for split, count in zip(library.LINK_SPLITS, [128, 128, 256]):
            with self.subTest(split=split):
                tasks = self.command(app, "export", "--split", split)
                keys = [json.loads(line)["id"] for line in tasks.splitlines()]
                self.assertEqual(len(keys), count)
                trace = self.work / (split + "-search.jsonl")
                self.command(app, "search", "--split", split, "--out", trace)
                self.assertEqual([json.loads(s)["id"] for s in trace.read_text("utf8").splitlines()], keys)
                report = json.loads(self.command(app, "assess", trace, "--split", split))
                self.assertEqual(report["manifest"]["pack"], library.pack_id(split))
                self.assertEqual(set(report["by_request"]), {"implicit", "requested", "restricted", "lookup"})
                self.assertEqual(report["all"]["required"], count * 5 // 4)
                self.assertEqual(report["all"]["required"], sum(report["all"]["links"].values()))
                self.assertEqual(report["by_request"]["requested"]["connections"]["pair_in_budget"]["n"],
                                 count // 4)
                out = self.work / (split + "-output.jsonl")
                plan = self.command(app, "write", "--split", split, "--trace", trace, "--out", out)
                self.assertIn("Offline plan", plan)
                self.assertFalse(out.exists())

    def test_source_workflow_in_isolated_application(self):
        app = self.work / "sources.pyz"
        self.command(ROOT / "scripts" / "package_suite.py", app)
        self.assertIn(library.PACK, self.command(app, "list"))
        pages = [json.loads(x) for x in self.command(app, "catalog").splitlines()]
        self.assertTrue(all(p["channel"] == "local" and "split" not in p for p in pages))
        which = pages[0]["id"]
        self.assertEqual(json.loads(self.command(app, "catalog", "--page", which)), pages[0])
        self.command(app, "catalog", "--page", which, "--channel", "public", ok=False)
        self.command(app, "catalog", "--query", " ", ok=False)
        self.command(app, "catalog", "--page", "", ok=False)
        for split in library.SPLITS:
            with self.subTest(split=split):
                exported = self.command(app, "export", "--split", split)
                case_ids = [json.loads(line)["id"] for line in exported.splitlines()]
                self.assertEqual(len(case_ids), 24)
                traces = self.work / (split + ".jsonl")
                self.command(app, "search", "--split", split, "--out", traces)
                items = list(map(json.loads, traces.read_text("utf8").splitlines()))
                self.assertEqual([row["id"] for row in items], case_ids)
                report = json.loads(self.command(app, "assess", traces, "--split", split))
                self.assertEqual(report["manifest"]["pack"], library.PACK)
                self.assertEqual(report["all"]["required"], sum(report["all"]["links"].values()))
                bad = next(s for s in library.SPLITS if s != split)
                self.command(app, "assess", traces, "--split", bad, ok=False)
                output = self.work / (split + "-answers.jsonl")
                options = ("write", "--split", split, "--out", output)
                self.command(app, *options, ok=False)
                self.assertIn("Offline plan", self.command(app, *options, "--trace", traces))
                self.assertFalse(output.exists())
