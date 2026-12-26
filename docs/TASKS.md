# Does the reply help with this task?

A reader who already found the answer may need one reason to trust it. A reader who is stuck halfway
through the same problem may need a worked step. Use **task review** to ask what each of those readers
could do with the reply. This is an **experimental diagnostic** in Foothold 1.1.

## Try it

From the repository root, [configure a judge](../README.md#use-it). Create a small answer using Python.

```sh
python -c "from pathlib import Path; Path('counter.txt').write_text('There are 11 entries now. Each tick adds 3 entries. Two ticks add 6, so the display will read 17.', encoding='utf8')"
python -m foothold "What does the counter show now and after two ticks? How can I calculate it?" counter.txt --task explain --reads 1 --require "Explain how to calculate the new count." --probe "What does the same counter show after four ticks from the start? Give an integer." --accept 23
```

The first reader sees the request, reply and requirement. A separate reader gets the reply and the
changed question, with no answer key, grading instructions from the first reader or original request.
Here the expected result is 23. A passing probe needs both that result and a quotation from the reply.

Use `--json` for machine-readable output. The top-level score averages the readings. Each item in
`readings` has its own task, status, ratings, verified marks, count of discarded marks and requirement
checks. The `probe` result, when present, is separate.

## Select the reader's job

Use `--task auto` to infer the main job, or supply the same task to both candidates in a comparison.
The reader still has to respect the whole request, including limits on scope and format.

| Task | What would be useful here? |
| --- | --- |
| `deliver` | The actual answer, plan, revised passage or output in the requested form |
| `check` | A verdict on the claim and the reason that decides it |
| `repair` | The last valid step, the first real error or gap, and a correction in familiar terms |
| `hint` | A concrete next move that leaves the learner the work they asked to do |
| `explain` | The missing reasoning, illustrated or worked through to a result the reader can check |
| `synthesize` | An argument that connects evidence while respecting different assumptions, dates and notation |

For a graph explanation, ask whether the reader can go from the rule to a point on the curve and explain
what it means. For a reading order, an extra lesson about the first chapter may waste the reader's time.
A shorter answer can also hide a necessary step. Specify the reader's background with `--reader`.

## Control what each reader sees

| Option | Effect |
| --- | --- |
| `--context FILE` | Source material, facts or earlier work available to the grader. Also works in classic mode. |
| `--observations FILE` | Plain text describing what the rendered figure actually shows. Both readers see this. |
| `--require TEXT` | One observable requirement. The grader reports met, partial or missed with a reason. Repeat for distinct checks. |
| `--exact-file FILE` | Compare the reply locally against an acceptable output. Repeat to accept any one of several files. Preserves case, tabs and spaces. Ignores line-ending convention and one final newline. |
| `--probe TEXT` | A new question that depends on the supplied explanation. One additional reading, even with several `--reads`. |
| `--accept TEXT` | A permitted probe result. Repeat for equally valid answers. Spaces are normalized. Case, signs, units and punctuation matter. |
| `--evidence TEXT` | A literal that must occur in the probe reader's quotation. Repeat to require all in that one quote. Useful for hidden thresholds. |

Use UTF-8 text files. The grader never sees the contents of exact-match files. The probe solver sees neither
acceptable results nor required evidence literals. Inputs go to the configured model server. Responses are
cached on disk. Keep sensitive
material out of inputs and reports when using an external judge. The project-level `.url` file overrides
`FOOTHOLD_URL` if present.

The grader reads numbered paragraphs in order. An observation is a separate block after the reply.
Foothold checks the quoted text against the cited block with whitespace normalized. A requirement cannot
pass on a quotation from the context alone. Keep quotations short. Use separate requirements for separate
facts. Checking that a quote exists cannot establish that the quote proves a claim.

The tool has no browser or image model. Record visible axes, units, points, controls, states and failures
in observations, ideally from a renderer test. A drawing instruction or a link alone cannot verify that a
reader saw the figure. A probe can be guessed using prior knowledge. Pick a changed case whose solution
depends on an unfamiliar rule in the reply and withhold the solution from both prompts.

## Interpret the output

- **miss** if a required check is missing in substance or only partially met, an exact output fails,
  an answer, accuracy or fit rating is below 3 of 4, or a verified mark reports a false claim or
  the highest severity.
- **review** if the reading would otherwise pass but some marks were discarded, another rating is below
  3, or a mark reports a forced guess.
- **pass** otherwise. This is one model's reading. Inspect the evidence and disagreements across readings.

Every positive or partial requirement needs a quote. Missing scores, invalid task labels, missing check
IDs and ungrounded checks trigger the existing retry limit of two further attempts. Unverified, duplicate and excess marks are counted as discarded.
Up to five verified marks are retained per reading.

The numeric score reuses the original weights. There is no new fit. A format mistake can leave the
score high while the task fails. Check the status and literal match separately. A probe reports
`matched`, `anchored`, `supported` and `passed`. It never changes the review score or status. Avoid
comparing the numbers across modes. Omitting `--task` keeps the original judge and scoring protocol.

## Reproduce the checks

```sh
python -m unittest discover -s tests
python scripts/check_tasks.py
python scripts/check_tasks.py --run --output task-review.json
python scripts/check_tasks.py --classic --run --output classic-review.json
```

The first two commands run offline. The last two use the configured model. To check a single pair append
its ID, such as `graph` or `hint`. Reports use a new output file each time. Each candidate is read in
isolation. Neither the side label nor the other answer is sent to the judge. Order alternates across pairs.
The [12 pairs](../data/public/task_pairs.jsonl) are hand-written synthetic development examples. They
exercise the interface and expose regressions. They were used while tuning it. They do not establish
performance on new material or agreement with human readers.

The design draws on [separating the skills involved in tutoring](https://aclanthology.org/2025.naacl-long.57/),
[testing transfer on a different problem](https://www.nationalacademies.org/read/13398/chapter/6),
and studies of [position bias](https://arxiv.org/abs/2406.07791) and
[length bias](https://arxiv.org/abs/2404.04475) in model evaluation. A second model solving a problem
is a diagnostic. Measuring what people learn still requires people and delayed tests.
