# Test scripts

These are the scripts behind [REPORT.md](../REPORT.md), kept as they were run.

- **Runs from this repository:** `check_tables.py` recomputes the main results from `results/item_scores.json` (needs numpy).
- **Needs data that is not included:** all the others. `build_votes.py` and `build_mrbench.py` read the original downloads
  from `data/raw/` (sources in [NOTICE.md](../NOTICE.md)). The rest use what those scripts and the model runs produce.

`guard.py` is an empty stand-in. The original checked a setting of the author's own server during the long run.
