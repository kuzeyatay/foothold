# Did the answer explain the highlight?

A reader selects two sentences about a machine and asks for an explanation. The next paragraph tells a good story about a workshop accident. A reply can get every fact about the accident right and still leave the reader unable to explain the machine.

This collection uses 32 invented pages. Each family has four requests. The page and question change in controlled steps so you can see where an answer loses focus.

| Condition | What the reader sees | What to check |
| --- | --- | --- |
| `quiet` | A highlighted idea and a neutral paragraph | Does the reply explain what the idea means and why it holds? |
| `nearby` | The same highlight and question beside a memorable event | Can the explanation use helpful details without letting the event take over? |
| `shift` | The same page and question with the event highlighted | Does the answer now explain the event? |
| `specific` | The original highlight beside the event with a direct question about a detail | Can the answer follow the request, even when the needed fact lies outside the highlight? |

For example, a clock strikes twelve times. The first strike starts the stopwatch. Each remaining strike ends one interval, so the elapsed time is eleven intervals. The subtraction is the reasoning a reader needs. A story about a clock tower can support that step if it gives the spacing. An account of the opening ceremony alone cannot supply the reason.

## Run it

Use Python 3.9 or later. These commands stay offline.

```sh
python foothold-suite.pyz export --split passage-dev --out reading.jsonl
python foothold-suite.pyz write --split passage-dev --repeats 2
```

Use the exported `question` and `context` for each writer. Preserve paragraph order and the exact span inside `<mark>` and `</mark>`. A reading app can render that span as a real selection. Keep the opaque ID with the result. Give each writer a fresh session and keep the same settings and tool access on both sides. Randomize or alternate system order. The answer key, condition labels and later problem stay outside the writer request.

| Split | Families | Requests | Applications |
| --- | ---: | ---: | ---: |
| `passage-dev` | 8 | 32 | 16 |
| `passage-validation` | 8 | 32 | 16 |
| `passage-test` | 16 | 64 | 32 |

Use the first split to find failures, the second to choose a candidate and the third after freezing the candidate. The material and changed problems are disjoint. Short instructions intentionally recur across subjects. The questions are public. Set aside fresh families for a blind result if the test pages have influenced your system.

Follow the [paired comparison and reader protocol](SUITE.md). Use the same split throughout. With two answer files you can check costs and plan the comparison without credentials.

```sh
python foothold-suite.pyz cost left.jsonl right.jsonl --split passage-dev --out reading-cost.json
python foothold-suite.pyz compare left.jsonl right.jsonl --split passage-dev
python foothold-suite.pyz probe left.jsonl --split passage-dev
```

The [suite guide](SUITE.md) covers live review, independent application, controls and HTML reports. Review each pair in both orders. Record disagreements and inspect regressions. Score the logical step itself. A helpful calculation can make a missing link clear. A hypothetical case has to be distinguishable from a reported event. Avoid a blanket bonus or penalty for including an example.

## How to interpret the results

The `passages` rows in a comparison and the **Reading contrasts** table in the report count full passes on matched pairs within one system and repetition. “Add the story” compares `quiet` with `nearby`. “Move the highlight” and “Change the question” each start from `nearby`. A loss means that the first task passed and the second missed at least one check. A gain means the reverse. Both can happen even when the totals stay flat. Incomplete pairs contribute nothing. Counts across rows overlap.

The first two requests share a changed problem and answer key. The reader gets the new problem with the reply, the original page alone, or no explanation. The source and empty conditions expose cases where the answer adds little information or the reader can guess. Identical reader requests within a repetition share one receipt. The application count of 64 covers 32 distinct problems under two page conditions. Reader results track whether the same rule still works beside a story. The separate different-rule test in the core suite would be misleading here.

An interesting paragraph may be useful, especially when it supplies a measurement. Treat a drop as a reason to inspect the replies. Changing a paragraph changes the information available, and an automated reviewer may simply prefer one writing style. A model reader tests whether the explanation can support a particular application. It cannot establish learning or retention in people.

## Why test this?

Research on [interesting but irrelevant details](https://eric.ed.gov/?id=EJ1263249) motivates testing a change in surrounding material. Work on [causal relations in science texts](https://pmc.ncbi.nlm.nih.gov/articles/PMC6370711/) and [reading inference instruction](https://eric.ed.gov/?id=EJ1423349) motivates checking the connection the reader needs to make. Those studies concern human readers and learning activities. The four conditions and scoring rules here are engineering choices.
