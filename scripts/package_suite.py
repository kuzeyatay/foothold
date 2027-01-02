"""Build a reproducible, dependency-free Python zip application for the suite."""
import argparse
import hashlib
import sys
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
MODULES = ("__init__.py", "benchmark.jsonl", "suite.py", "review.py", "transport.py",
           "measurement.py", "dataset.py", "report.py", "style.py", "curves.py", "curves.jsonl",
           "library.py", "library.jsonl", "discovery.py", "discovery.jsonl", "packets.jsonl",
           "passages.py", "passages.jsonl", "connections.py", "links.jsonl")


def build(target):
    items = {f"foothold/{f}": (ROOT / "foothold" / f).read_bytes() for f in MODULES}
    items["__main__.py"] = b"from foothold.suite import main\nmain()\n"
    for name in ("LICENSE", "NOTICE.md", "docs/SUITE.md", "docs/SOURCES.md", "docs/PLOTS.md", "docs/PASSAGES.md",
                 "docs/CONNECTIONS.md"):
        items[name] = (ROOT / name).read_bytes()
    archive(target, items)


def archive(target, items):
    with zipfile.ZipFile(target, "x") as app:
        for name, data in sorted(items.items()):
            info = zipfile.ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o644 << 16
            app.writestr(info, data)
    print(hashlib.sha256(target.read_bytes()).hexdigest(), target.name)


def source_inputs(program, target):
    # Use the same validated exports as the CLI. Only the data needed
    # by a writer goes into this archive. Keep the answer key separate.
    sys.path.insert(0, str(program.resolve()))
    try:
        from foothold import dataset, library
        from foothold.suite import jsonl
        items = {}
        for split in library.ALL_SPLITS:
            catalogue = library.catalogue(split)
            tasks = dataset.select(library.load(catalogue), split)
            if split in library.PACKET_SPLITS:
                items[split + "/selection.jsonl"] = jsonl(library.selected(tasks, catalogue)).encode("utf8")
            items[split + "/questions.jsonl"] = jsonl(dataset.export_task(c) for c in tasks.values()).encode("utf8")
            rows = library.partition(catalogue, split).values()
            for channel in library.CHANNELS:
                items[split + "/" + channel + ".jsonl"] = jsonl(p for p in rows if p["channel"] == channel).encode("utf8")
        archive(target, items)
    finally:
        sys.path.pop(0)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    p.add_argument("--sources", type=Path, help="Also build a data-only archive of source splits and selected packets")
    args = p.parse_args()
    build(args.destination)
    if args.sources:
        source_inputs(args.destination, args.sources)
