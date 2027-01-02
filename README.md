# Foothold

**Does an explanation give its reader somewhere to stand at every step?**

Foothold is a benchmark for explanations. A language model reads a text once, from top to bottom, as one reader you
describe. It quotes each place where that reader gets lost, and code turns the reading into a score from 0 to 100. It works on chat
answers, study notes, textbook passages and encyclopedia entries.

```
$ python -m foothold "Why does a heavy ship float while a small stone sinks?" ship.md --reads 1

Foothold 36 of 100  (readings: 36)

  answers  2.0 of 4   deals with what was actually asked, all of it
  chain    2.0 of 4   each step gives the reason for the next, so the result feels bound to happen
  shown    1.0 of 4   a case, number, picture or worked step makes the mechanism visible and is carried through
  ...

Where the reader loses footing (first reading):
  [2] TERM: "The metacentre then stays above the centre"
      Metacentre and centre of gravity are undefined, and their role is unexplained.
  [2] JUMP: "A stone moves little water, so it sinks."
      It skips the key link: the stone's weight exceeds the water's upward push.
```

## Compare two systems

[Foothold 1.7](https://github.com/kuzeyatay/foothold/releases/tag/v1.7.0) has **1,295 synthetic questions** and **549 application checks**. Can a reader use the explanation on a changed problem? Can the same system teach a principle, apply it to a different course and stop at one word for a lookup? Compare replies in both presentation orders, inspect missed steps and check token use and latency when supplied.

[Download `foothold-suite.pyz`](https://github.com/kuzeyatay/foothold/releases/download/v1.7.0/foothold-suite.pyz) and use Python 3.9 or later. These commands need no account or network connection.

```sh
python foothold-suite.pyz list
python foothold-suite.pyz export --smoke --out questions.jsonl
```

The [cross-course tests](docs/CONNECTIONS.md) put 512 requests against 640 pages. Finding an idea, naming it and showing how it solves the problem are scored separately. Try the offline search and inspect how often it finds both originals, wanders on lookups or crosses a course boundary.

```sh
python foothold-suite.pyz search --split link-dev --out links.jsonl
python foothold-suite.pyz assess links.jsonl --split link-dev --out connections.json
```

The [reading tests](docs/PASSAGES.md) put an idea next to an event, move the selection, then ask for a specific detail. The report shows which questions an answer handled before and after each change. The 64 application checks use 32 matched problems.

```sh
python foothold-suite.pyz export --split passage-dev --out reading.jsonl
```

The [graph checks](docs/PLOTS.md) compare three requests on the same material. Can a system derive and plot a relationship, explain a puzzling feature, and give just a short answer when asked? Inspect the rendered values and check for unnecessary graphs offline.

The [open and selected source tests](docs/SOURCES.md) add 108 questions across 297 invented pages. Search a local and public catalogue, or start with a [selection of documents](docs/SOURCES.md#test-a-selection-of-documents). Find out which missing facts a further read supplied, whether each quotation belongs to the page beside it, and whether a reader can apply the result. [Download the questions and documents without the grading keys](https://github.com/kuzeyatay/foothold/releases/download/v1.7.0/foothold-sources.zip).

```sh
python foothold-suite.pyz search --split library-dev --out search.jsonl
python foothold-suite.pyz assess search.jsonl --split library-dev --out findings.json
```

[Run the suite on your answers](docs/SUITE.md) or use `python -m foothold.suite` from a checkout. The `report` command builds a private, offline HTML comparison with each lost pass, the two explanations and the reader's changed problem. These experiments are separate from the original study below.

[How we check the benchmark](docs/SUITE_CHECKS.md) covers tasks that look alike, reader controls, calibration results and limits.

## Check an answer against the request

A learner asking for a hint, a proof and a reading order needs three different kinds of help.
Version 1.1 adds an **experimental** task review. It reports missing requirements even when the
numeric score is high. An optional second reader tries the explanation on a changed example.

```
python -m foothold "Which sections come first? Letters only." answer.md --task deliver --context syllabus.md --require "Return only the remaining section letters, in order." --reads 1
```

See [task reviews and changed examples](docs/TASKS.md) for a runnable example, the output format
and limitations. Leave out `--task` to run the original benchmark. The published results below
apply to that original mode.

## Is it any good?
It is among the leading methods in our tests. **It is not proven to be the best.**

![How often each scoring method was right](results/figure_methods.png)

- **Spotting planted mistakes:** right 79%, 75% and 72% of the time in three batches. It had the highest number each time,
  but its lead over the strongest rivals was within chance in each batch.
- **Agreeing with people:** level with MT-Bench and WildBench on public votes (62%). Always picking the longer answer
  did as well (65%).
- **Pointing at the problem:** in about three of four broken texts, a mark fell on the damaged words. Random marks would
  do that about half the time.
- **Foothold 2**, an attempt at a stronger version, failed its test on new texts and was dropped.

[REPORT.md](REPORT.md) has every result, including the ones Foothold loses.

## Use it
You need Python 3.9 or newer and a server that speaks the OpenAI chat format. There is nothing to install.

```
git clone https://github.com/kuzeyatay/foothold
cd foothold
export FOOTHOLD_URL=http://127.0.0.1:8000/v1     # your server
export FOOTHOLD_JUDGE=your-model
python -m foothold "Why does a capacitor block steady current?" answer.md
python -m foothold "..." answer.md --reader "a ten-year-old who likes magnets" --reads 5
```

In PowerShell, write `$env:FOOTHOLD_URL = "..."` instead of `export`.

| Setting | Meaning | Default |
|---|---|---|
| `FOOTHOLD_URL` | server address | `http://127.0.0.1:8000/v1` |
| `FOOTHOLD_JUDGE` | model that reads the text | `gpt-6-luna` |
| `FOOTHOLD_API_KEY` | key, if the server needs one | none |
| `FOOTHOLD_EFFORT` | reasoning effort; set it to an empty value if your model has no such setting | `low` |
| `FOOTHOLD_WORKERS` | requests at the same time, for the test scripts | `2` |

The text you score is sent to that server. Replies are kept in `cache/`, so scoring the same text again costs nothing.

## What it looks at
**Lost footing**, each with a weight of 1 to 3:

| Mark | Meaning |
|---|---|
| TERM | a word or symbol is used before the reader could know it |
| JUMP | a step is missing |
| REF | it is unclear what "it" or "this" points at |
| WRONG | a claim the explanation rests on is false |
| MOTIVE | no reason is given for doing or assuming something |
| SWAP | the example or notation changes midway |
| ORDER | a conclusion comes before what it rests on |
| HOLLOW | words that carry nothing |
| BURIED | the main point is hard to find |

**Eight parts**, 0 to 4 each: answers the question, true, each step leads to the next, shown with a case, the pieces fit
together, sounds like a person explaining, right length and depth, usable afterwards.

The model only reads and marks. Code drops every mark whose quote is not in the text, takes the weighted average of the
eight parts, and subtracts one point per point of mark weight (less for long texts).

## Read scores with care
- One reading moves by about 6 points. Use at least three, and compare groups of texts instead of single ones.
- Scores from different judge models can't be compared with each other.
- The judge may favour the style of related models. Don't use a score as proof that AI explains better than people.
- A single WRONG mark is often a false alarm. Check it by hand.

## What's here
| | |
|---|---|
| `foothold/` | the scorer, and the rival methods it was tested against |
| `data/public/cases.jsonl` | 686 invented student questions, each with what a sound answer must do and the mistake to watch for (60 marked as a core set) |
| `data/public/faults_ai.jsonl` | sound explanations with copies broken in one known way |
| `results/item_scores.json` | every method's result on every comparison in the tests |
| `docs/` | the [protocol](docs/PROTOCOL.md) with every change, [other benchmarks](docs/RELATED.md), and [where each check comes from](docs/WHERE_CHECKS_COME_FROM.md) |
| `scripts/` | the test scripts; see [scripts/README.md](scripts/README.md) |

`python -m unittest discover -s tests` checks the code without calling a model.
`python scripts/check_tables.py` recomputes the main results (needs numpy).

## Licence
The code, the questions and the edited texts are under the [MIT licence](LICENSE). The MT-Bench and WildBench prompts keep theirs: see [NOTICE.md](NOTICE.md).
