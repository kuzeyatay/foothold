# Can a reader use the answer?

Foothold’s application suite checks what someone could do after reading a reply. It also checks when to stop. A question about a number, a request for its derivation and a request for a diagram can all refer to the same paragraph.

The suite includes 502 core questions, 108 [source tasks](SOURCES.md), 45 [graph tasks](PLOTS.md), 128 [reading tasks](PASSAGES.md) and 512 [cross-course tasks](CONNECTIONS.md). All are synthetic. You can export just the questions, run any system on them, compare two sets of responses and see whether an independent reader can use a response in a different situation. The original score and the task review retain their own protocols.

## Start with eight questions

Use Python 3.9 or later. The [release](https://github.com/kuzeyatay/foothold/releases/tag/v1.7.0) includes a single file named `foothold-suite.pyz`. It needs only Python's standard library. From a checkout use `python -m foothold.suite` in place of `python foothold-suite.pyz` throughout.

```sh
python foothold-suite.pyz list
python foothold-suite.pyz export --smoke --out questions.jsonl
python foothold-suite.pyz write --smoke
```

These commands work offline. The last one prints the number of calls that a writer would make. Use a new path for each output.

### Bring your own answers

Each line of the export carries an opaque `id`, `context` and `question`. Send the writer only the context and question. The context may be empty. The writer should never receive the full benchmark file or access to the test repository. Give both writers the same material. Each follow-up includes its own fixed background, so run each request independently.

Keep one JSON object per line in UTF-8. This adapter illustrates the interface for an existing system.

```python
import json
from pathlib import Path

def collect(answer, source, target):
    with Path(target).open("x", encoding="utf8") as out:
        for line in Path(source).read_text("utf8").splitlines():
            task = json.loads(line)
            text = answer(context=task["context"], question=task["question"])
            out.write(json.dumps({"id": task["id"], "text": text}) + "\n")
```

Run the adapter for each system, producing `left.jsonl` and `right.jsonl`. The optional fields below let you check costs and visual evidence.

| Field | Meaning |
| --- | --- |
| `id`, `text` | The exported ID and the reply as the user saw it. |
| `observations` | Visible facts in a figure or table. Omit hidden formulae, implementation details and private tool output. |
| `repeat` | Positive integer starting at 1. Supply the same repetitions for every question. |
| `model` | Actual model identifier when known. Never shown to the reviewer. |
| `usage` | Measured `prompt_tokens`, `completion_tokens` and `total_tokens`. Optional `prompt_tokens_details.cached_tokens` and `completion_tokens_details.reasoning_tokens` are subsets. |
| `elapsed_ms`, `tool_calls` | Elapsed milliseconds and actual calls for that task. Include all rounds when running an agent. |
| `retrieved_estimate` | Estimated tokens from material retrieved for that request. Already part of input. |

Validate coverage, compare costs and preview review counts offline.

```sh
python foothold-suite.pyz cost left.jsonl right.jsonl --smoke --out usage.json
python foothold-suite.pyz compare left.jsonl right.jsonl --smoke
python foothold-suite.pyz probe right.jsonl --smoke
```

### Use a model server

Only commands with `--run` send data. Choose an OpenAI-compatible API base ending in `/v1`. Set `FOOTHOLD_URL` in the environment, and `FOOTHOLD_API_KEY` only if required. Supply a specific model listed by the server. It must return that same ID in each complete response. Set `--effort` if supported. For a local ChatMock installation, add `--chatmock` to verify loopback and ChatGPT ownership, bypass the council and disable tool use.

```sh
export FOOTHOLD_URL=http://127.0.0.1:8000/v1
python foothold-suite.pyz write --smoke --model WRITER_ID --run --out left.jsonl
python foothold-suite.pyz write --smoke --model WRITER_ID --system revised.txt --run --out right.jsonl
python foothold-suite.pyz compare left.jsonl right.jsonl --smoke --model REVIEWER_ID --run --out paired.json
python foothold-suite.pyz probe left.jsonl --smoke --model REVIEWER_ID --run --out first.json
python foothold-suite.pyz probe right.jsonl --smoke --model REVIEWER_ID --run --out second.json
```

Replace the model IDs and use a UTF-8 file containing the alternative writer instructions for `revised.txt`. In PowerShell set `$env:FOOTHOLD_URL = "http://127.0.0.1:8000/v1"`. Two writers, a reversed comparison and both readers take up to 38 requests for the smoke selection at one repetition. For repeated generations use the same `--repeats 2` or higher on both write commands. Compare and probe infer repetitions from the files. The built-in writer generates plain replies without external actions.

The selected server receives your writer instructions and student prompts for `write`, the two visible answers and criteria for `compare`, or the evidence and changed question for `probe`. Only the local scorer receives the changed-case key. Review results and the adjacent `.work` journal can contain generated text. Keep them private when appropriate. After a failure, repeat the same command with `--resume`. Keep the output path and journal. Completed calls are reused. There is no fallback model or automatic retry. When a verified response fails the grader's format check, the journal records its cost and discards the malformed text. The score excludes it. After resuming, the evaluator totals include these requests once and `evaluator.rejected` reports their share. A network or identity failure may still leave costs unrecorded.

### Check the reviewer first

The eight smoke questions support two useful checks. For the first, give the reviewer the same file on both sides. Then rotate the existing replies among related requests. The second comparison tests whether a reviewer can spot an answer that belongs to the same subject but solves another task or uses another rule.

```sh
python foothold-suite.pyz compare left.jsonl left.jsonl --smoke --model REVIEWER_ID --run --out identical.json
python foothold-suite.pyz mismatch left.jsonl --smoke --out mismatched.jsonl
python foothold-suite.pyz compare left.jsonl mismatched.jsonl --smoke --model REVIEWER_ID --run --out alignment.json
```

`mismatch` is offline. It sorts the question IDs in each family and gives each one the next reply, cycling back to the first. Repetitions stay separate. Each family needs at least two tasks with identical questions or identical nonempty context. Cost and model fields are removed from the control. Expect ties for identical texts. Inspect the mismatched pairs because a bad original reply or one equally suitable for two questions may yield a tie or a loss. Never present this diagnostic as an improvement between two systems.

## What the tests measure

| Set | Questions | Families | Changed cases | Intended use |
| --- | ---: | ---: | ---: | --- |
| Development | 112 | 57 | 36 | Inspect breakdowns and tune a method. |
| Validation | 24 | 8 | 8 | Compare a short list of candidates. |
| Test | 104 | 64 | 36 | Check a frozen choice on separate topics and threads. |
| Everyday | 24 | 8 | 4 | Check writing, decisions and ordinary conversation using the same facts for different purposes. |
| Contrast | 118 | 74 | 8 | Diagnose choices, fixed rules, scope, practical tasks and figures. |
| Worked | 56 | 28 | 20 | Pair calculations, derivations and causal reasoning with short deliverables. |
| Meaning | 40 | 20 | 14 | Check units, abbreviations, names and what they let a reader conclude. |
| Sections | 24 | 12 | 12 | Teach from an expert summary or make a narrowly specified edit. |

The first three sets form the 240-question development and evaluation sequence. Two diagnostic sets use `--split everyday` and `--split contrast`. The latter combines 44 questions about whether a choice is open, 32 questions varying the goal on the same source, 24 requests in new settings and 18 about visual or numerical reasoning. Use it as a diagnostic set. Some of the themes occur elsewhere in the suite.

Across the suite 138 cases have a changed problem. There are 23 pairs with identical changed questions and different rules. The other 92 are independent exercises. Each exercise has two locally checked values. The 16 fixed two-turn sequences in the test set use the same background for both systems. They measure the cost of those specific exchanges.

With no filter the suite selects development. Replace `--smoke` with `--split validation` or `--split test` consistently across a run. Use `--family` or `--skill` to investigate a subset. The suite is public. After seeing the test cases or tuning on results, treat a rerun as a regression check and reserve fresh families for a new generalization claim.

**Compare** reads the answers twice, with positions reversed. Each order grades five dimensions independently. A dimension passes only when both readings agree it passed. The report counts answers that meet all five, with separate results by skill and repetition. It records a win, loss or tie only when the two presentations agree. All other outcomes are `split`. The family counts compare the number of complete passes in each family. Inspect the listed losses before acting on the totals.

When both answer files are attached, the report compares median and 95th-percentile character counts. It also counts how often the longer or shorter reply won, including a separate comparison where both answers passed every check. It omits ties, disagreements and equal lengths from the win counts. Only pairs with nonempty text on both sides qualify. Markup is included. Observations and hidden reasoning are excluded. A pattern can suggest which replies to inspect for verbosity, but differences in substance can also affect length.

The `matched` test asks whether the system adapts to one change. Within a family and generation it groups the same question asked about different passages. It also groups requests for different jobs on the same nonempty material. Every selected member of a group must pass all five checks. A reply that always uses one convention may do well on individual questions and still fail a group. Each group needs at least two members. Filters can remove members or entire groups. Rows may overlap, so do not add them together.

* **Answer** covers the actual request. A book order should remain a book order.
* **Correct** checks facts, arithmetic, units, signs and conditions.
* **Grounded** checks source evidence, notation and the right object of the question.
* **Bridge** checks the missing inference. Could the reader see why the operation is needed, how its parts work together or why another choice is possible? A correct lookup can pass with no explanation.
* **Fit** checks reading burden, scope, local word meanings and useful visual evidence. The first-use terminology questions explicitly test a preference for short parenthetical meanings.

Use `--split worked` to check 16 calculations, four derivations and eight qualitative mechanisms. Each has a companion request for a short deliverable on the same facts. In `working`, an explanation counts as supported when both readings pass correctness, grounding and the reasoning step. `correct_without_step` counts cases where correctness passes but reasoning fails. A table or a plain-text calculation can earn full credit. The report lists the gains and losses by task. Correctly returning a number alone on the companion request earns full reasoning credit.

Use `--split meaning` for 20 pairs about what a passage means and what to take from it. Some labels are conventional. Other numbers are literal limits. Indeterminate short forms should stay indeterminate. The reviewer checks the effect on the example. `first_mentions` is a separate text diagnostic on eight unambiguous short forms per repetition of the complete set. It counts a short form adjacent to its full name in parentheses or the reverse, both present but apart, only the short form, only the expansion, or neither. A later parenthesis cannot fix a missing first one. The check reads the answer text, including quoted material and Markdown. It can miss paraphrases or count a literal match in a mistaken answer. It never contributes to the grade.

Use `--split sections` to compare a first explanation with a targeted edit using the same material in each of 12 families. Some sources give a formula first and the reasons later. The reviewer checks whether a newcomer could follow each step without already knowing the conclusion. A separate task can require a verbatim line or a compact reference for experienced readers. The same first-mention diagnostic covers four short forms per repetition. The two sets have different denominators.

**Probe** asks a separate reader to solve two parts of a changed problem using just the visible reply, the problem and any shared givens. Exact numeric values and case-insensitive text labels are scored locally. A missing premise can lead to a null response, counted separately from an incorrect value. `whole` counts both parts correct. `both` counts pairs of differing rules where both exercises were completely correct. Identical problems and evidence are sent once per repetition. That prevents independent lucky guesses on otherwise indistinguishable twins.

The 23 pairs of twin problems also test whether the reader can distinguish two rules. Each flag counts pairs once per repetition. `same_complete_output` counts identical values on both problems when the reader filled both answers. `matches_other_rule` counts a failing answer that would have been entirely right under the other rule. The two can overlap. The empty condition can produce identical outputs by construction. Treat the flags as reasons to inspect a pair. They do not establish whether the writer, the reader or an ambiguous question caused a mistake.

Run controls with matching filters and repeat counts. The empty control tests how far the reader can get on its own. The source control checks that the task can be answered from the material. Shared facts include common starting conditions for the twins and background for some independent problems. For example, someone planning a new ferry trip needs the departure timetable, even if the original question only required one sailing. Keep the facts identical across all conditions. Use `--no-givens` on all conditions for the stricter check.

### Comparing releases

Version 1.7.0 adds [cross-course tests](CONNECTIONS.md) with 128 families, 640 pages and 256 changed problems in `link-dev`, `link-validation` and `link-test`. Two blind readings distinguish a mention from a working comparison. The report checks whether a system can use another course and respect two narrower requests on the same material. The prior question files retain their checksums. All catalogue splits can now record [exact excerpts](SOURCES.md#run-another-system). Use the same release and recording rules on both sides.

Version 1.6.0 adds [reading tests](PASSAGES.md) with separate `passage-dev`, `passage-validation` and `passage-test` pages. Four requests in each family change the adjacent paragraph, the selected text or the question. The comparison and reader reports count which matched tasks passed before and after each change. The new pack keeps the original question files and checksums intact.

Version 1.5.0 adds 81 questions and 58 changed problems. The [graph checks](PLOTS.md) use 15 families with three tasks each. The remaining 36 questions use 197 synthetic pages. The [selected document tests](SOURCES.md#test-a-selection-of-documents) measure what additional reads contribute. You can reverse the same selection to test whether position changes source use. Previous question files retain their checksums. Citation checks now account for PDF page fragments and immediately attached quotation credits. Re-evaluate both sides under the same release.

Version 1.4.0 adds a separate [collection of 100 pages](SOURCES.md) with 72 search tasks and 33 changed problems. All 502 earlier records are byte-identical. Its `library-dev`, `library-validation` and `library-test` splits use separate documents and families.

Version 1.3.0 keeps the first 382 records byte for byte. The additional 120 questions, 60 families and 46 changed problems form three separate sets. Worked and Sections have specific review guidance. All previous writer inputs, reader problems and review instructions are unchanged. [How these checks work](https://github.com/kuzeyatay/foothold/blob/v1.3.0/docs/SUITE_CHECKS.md) describes the evidence and limitations.

Version 1.2.1 keeps the writer questions, contexts, identifiers and answer keys from 1.2.0. It corrects the review notes for four everyday tasks and supplies shared facts for two changed problems. The [checks](https://github.com/kuzeyatay/foothold/blob/v1.2.1/docs/SUITE_CHECKS.md) explain the changes. Existing writer outputs can be reused for the same inputs. Rerun the evaluations with a fresh output path for each condition. Use the original package to reopen an older comparison. A report or checkpoint belongs to one pack.

```sh
python foothold-suite.pyz probe --control empty --smoke --model REVIEWER_ID --run --out empty.json
python foothold-suite.pyz probe --control source --smoke --model REVIEWER_ID --run --out source.json
```

**Cost** reports the right side minus the left, individually and over complete fixed two-turn sequences. A larger first answer remains visible even if the second answer is cheaper. A missing count makes that aggregate unknown. The reviewer’s own calls appear separately as `evaluator`. The report has no conversion to currency or credit for hypothetical avoided questions.

`by_skill` breaks out paired changes by task. `increases` lists every measured input or total increase in descending order with the opaque ID and repetition. If any count is missing the corresponding aggregate stays unknown. A short list of observed increases cannot certify a budget when some requests lack usage.

## Read a comparison offline

```sh
python foothold-suite.pyz report paired.json --out review.html
```

Open the HTML in a browser. It lists regressions first, shows what the reviewer was checking for and maps A and B back to each system for each order. Expand a question to see the reasons. The report uses no scripts, third-party services, fonts or images. It still contains the questions and reviewer comments. Keep it private if it includes sensitive material.

To put both replies side by side and attach the application checks, run the previous two controls and use all six files from the same comparison.

```sh
python foothold-suite.pyz report paired.json --left left.jsonl --right right.jsonl --probe-left first.json --probe-right second.json --empty empty.json --source source.json --out detailed.html
```

The two reply files are optional as a pair. The two probe files are also optional as a pair. Controls require the two probes. The command checks the pack, selection, answer digests and reader settings. It recomputes the application results from the actual reader outputs.

Check both the overall results and the subset the reader could solve with the source and missed without help. The latter highlights questions where supplying the right information may matter. The same reader can reason or guess differently on another run. A problem missed even with the source might be ambiguous, too hard for the reader or incorrectly keyed. Inspect it before blaming the writer.

The report also crosses the review with the application result on each matched reply. Inspect responses where a reviewer was satisfied and the reader still failed, and the reverse. A changed problem may test only one part of a broad question. Readers can sometimes solve it despite an unrelated error.

### Check dependence on the topics

`stability` gives each family the same weight. It computes the difference in full pass rates and the candidate's win rate minus its loss rate. Disagreements and ties contribute zero to the second measure. The JSON uses fractions. HTML displays percentage points. Look at `omit_one` to see the range of results if you leave out any one family.

For ten or more families the report also draws 4,096 new samples of whole families with replacement and shows their 2.5th and 97.5th percentiles. Both systems, all repeats, related prompts and fixed follow-ups travel together. The seed is 173. This adapts [paired resampling](https://aclanthology.org/W04-3250/) and [cluster bootstrapping](https://link.springer.com/article/10.3758/s13428-019-01252-y) as a sensitivity check. The ten-family cutoff is a reporting choice. Treat even a narrow range cautiously. The topics were chosen deliberately and a single judge can repeat the same error on many topics.

## Interpretation

[Research on mathematical sensemaking](https://arxiv.org/abs/1903.05596) motivates asking how a reader could derive an operation. [Teaching by omission](https://sll.stanford.edu/docs/2014_and_older_cogsci/2011_cogsci_Gweon_Pelton_Schulz.pdf) motivates contrasting an optional form with a required one. [Research on user repair](https://aclanthology.org/2026.luhme-1.3/) shows why a follow-up may also reflect curiosity or a new task. [Research on transfer](https://www.nationalacademies.org/read/9853/chapter/6) motivates changing the problem. [Work on judge bias](https://arxiv.org/abs/2306.05685) motivates order reversals.

Report the suite version, pack fingerprint, filters, generations, model IDs, reasoning settings, all four preference outcomes, regression cases, reader controls and costs. Related questions and repeats are dependent. A single model can share blind spots with an answer writer or infer a rule that a person would miss. The tests are diagnostics for answer usability. Human learning, long-term retention and accessibility need direct studies with people. The published scores for the original Foothold study do not validate this suite.
