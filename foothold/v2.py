"""Foothold 2: a Foothold reading plus an MRBench-style reading of the same text, each divided by its spread on
tuning data (184 comparisons from the two finished fault batches) and added with equal weight. Frozen before its test."""
from . import rivals, score as S
SPREAD = {"Foothold": 32.2586, "MRBench-style": 0.2257, "MT-Bench": 2.2214}


def combine(foothold_score, mrbench_score):
    return foothold_score / SPREAD["Foothold"] + mrbench_score / SPREAD["MRBench-style"]


def read(question, text, salt=""):
    r, m = S.read(question, text, salt=salt), rivals.mrbench(question, text, salt=salt)
    return {"score": combine(S.score(r), m), "foothold": S.score(r), "mrbench_style": m, "marks": r["marks"]}
