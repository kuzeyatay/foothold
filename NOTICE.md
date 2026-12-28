# Material from others

The 382 questions, fictional passages, grading criteria and changed-case tests in
`foothold/benchmark.jsonl` are synthetic material developed for Breadboard and Foothold.
They are distributed under the repository's MIT license. The short prior turns are
invented context. No private messages, notes or model answers from users are included.

| Files | From | Licence |
|---|---|---|
| `data/raw/mtbench_prompts.jsonl` | [FastChat / MT-Bench](https://github.com/lm-sys/FastChat), unchanged | Apache 2.0 |
| `data/raw/wildbench_score.md`, `data/raw/wildbench_pair.md` | [WildBench](https://github.com/allenai/WildBench), unchanged | Apache 2.0 |

The Apache 2.0 licence is at <https://www.apache.org/licenses/LICENSE-2.0>.

**Written by a model:** the explanations and edited copies in `data/public/faults_ai.jsonl` were written by gpt-6.2-sol for this
project. Some of the questions they answer come from [ELI-Why](https://arxiv.org/abs/2506.14200). The questions in `data/public/cases.jsonl` were invented for [Breadboard](https://github.com/kuzeyatay/breadboard).

**Used in the tests but not included:** Chatbot Arena conversations (CC BY 4.0), Stanford Human Preferences (Reddit posts),
ELI-Why texts, MRBench dialogues, Wikipedia (CC BY-SA 3.0) and textbook passages. `results/item_scores.json` holds only
item names and whether each method was right.

The MRBench-style and TutorBench-style methods in `foothold/rivals.py` are adaptations of the rubrics described in the papers.
