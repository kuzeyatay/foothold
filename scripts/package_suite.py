"""Build a reproducible, dependency-free Python zip application for the suite."""
import argparse
import hashlib
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("__init__.py", "benchmark.jsonl", "suite.py", "review.py", "transport.py",
           "measurement.py", "dataset.py", "report.py", "style.py")


def build(target):
    items = {f"foothold/{f}": (ROOT / "foothold" / f).read_bytes() for f in MODULES}
    items["__main__.py"] = b"from foothold.suite import main\nmain()\n"
    for name in ("LICENSE", "NOTICE.md", "docs/SUITE.md"):
        items[name] = (ROOT / name).read_bytes()
    with zipfile.ZipFile(target, "x") as app:
        for name, data in sorted(items.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o644 << 16
            app.writestr(info, data)
    print(hashlib.sha256(target.read_bytes()).hexdigest(), target.name)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    build(p.parse_args().destination)
