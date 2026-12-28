"""The downloadable program must work outside this checkout, without site packages."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile

from foothold import __version__, dataset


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
                "LICENSE", "NOTICE.md", "docs/SUITE.md", "__main__.py", "foothold/__init__.py",
                "foothold/dataset.py", "foothold/measurement.py", "foothold/benchmark.jsonl",
                "foothold/report.py", "foothold/review.py", "foothold/style.py",
                "foothold/suite.py", "foothold/transport.py",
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
        for split in dataset.SPLITS:
            with self.subTest(split=split):
                expected = dataset.select(dataset.load(), split)
                lines = self.command(app, "export", "--split", split).split("\n")
                self.assertEqual([json.loads(s) for s in lines if s],
                                 [dataset.export_task(r) for r in expected.values()])
