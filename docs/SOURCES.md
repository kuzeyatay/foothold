# Did the answer use the right evidence?

A diagram can supply the reason a device works. A glossary with the same title can supply the names. A good retrieval test needs both documents in the index and a question that distinguishes them.

The [application suite](SUITE.md) has three source collections. The first tests open search on 72 questions with 100 pages and 33 changed problems. The second tests selected documents on 36 questions with 197 pages and 28 changed problems. The [cross-course tests](CONNECTIONS.md) use 512 questions, 640 pages and 256 changed problems. All the material is synthetic. The public channel acts as a small, frozen web. No command contacts the sites described in the collection. No site is required to exist. There are two separate experiments.

* **Retrieval** measures whether a system found and delivered the passages required to answer. This part runs offline without model calls.
* **Use** measures whether the answer makes the right inference, respects the source, fits the request and lets an independent reader solve a related problem. Run it on answers you collected yourself, or let the suite send selected tasks to a model you configure.

For an unavailable original, a writer can only report what the search or read established. A clear inability to verify the claim suffices when the cause was hidden. Inferring that a missing record never existed is a different claim.

## Try it locally

Download [foothold-suite.pyz](https://github.com/kuzeyatay/foothold/releases/download/v1.7.0/foothold-suite.pyz). It needs Python 3.9 or later and no third-party packages. From a checkout substitute `python -m foothold.suite`.

If you just want the inputs, download [foothold-sources.zip](https://github.com/kuzeyatay/foothold/releases/download/v1.7.0/foothold-sources.zip). Each split has the questions and two catalogues. Keep the validation and test folders separate from development. The zip omits the grading keys and changed problems. Rebuild both downloads from a checkout with `python scripts/package_suite.py foothold-suite.pyz --sources foothold-sources.zip`.

```sh
python foothold-suite.pyz export --split library-dev --out questions.jsonl
python foothold-suite.pyz catalog --split library-dev --channel local --out local.jsonl
python foothold-suite.pyz catalog --split library-dev --channel public --out public.jsonl
python foothold-suite.pyz catalog --query "light bench" --limit 3
python foothold-suite.pyz search --split library-dev --out reference.jsonl
python foothold-suite.pyz assess reference.jsonl --split library-dev --out retrieval.json
```

Open `retrieval.json`. Under `all`, `links` counts where each required piece of evidence ended up. `complete_in_budget` counts questions with every required piece available in time. Under `items`, look up a question ID to see what the reference missed. Use `catalog --page PAGE_ID` with the same split and channel to read a page. The default channel is local.

The reference searches the local channel for every question, even a thank you. It ranks up to eight results with BM25, a word-matching algorithm which weights rarer terms more heavily, and sends whole readable passages in rank order if they fit. This deliberately weak reference has no access to the expected sources. It misses public evidence and can waste searches. It does not set a target for how often a system should search.

## Test a selection of documents

A reader attaches several pages and asks one question. Which pages did the system really use? One sheet might define a dial's scale, another the weight of the container on it. A complete answer has to apply both corrections to the same measurement. A link to the right collection is a weaker result than a credit beside each step.

Each of `packet-dev`, `packet-validation` and `packet-test` contains 12 requests with its own sources and subject families. The selected pages include plausible distractions. In some tasks the selection lacks one essential record that is available elsewhere in the local catalogue. Others ask for an answer whose exact form precludes citations. The public catalogue is empty for these splits. Use only the local files, and honor any further limit in the request.

```sh
python foothold-suite.pyz export --split packet-dev --out requests.jsonl
python foothold-suite.pyz catalog --split packet-dev --out sheets.jsonl
python foothold-suite.pyz select --split packet-dev --out selected.jsonl
python foothold-suite.pyz select --split packet-dev --reverse --out reversed.jsonl
python foothold-suite.pyz assess selected.jsonl --split packet-dev --out attached.json
python foothold-suite.pyz write --split packet-dev --trace selected.jsonl
```

The last command prints a plan. `select` exports one trace per question. It records the supplied page IDs in `ranked` and the readable ones in `read`. It preserves order and distractors. A scan with no body can be listed but cannot count as read. Use `--repeats 2` to prepare two identical input sets for independent writer calls. To change only page position, repeat the same trial on the reversed trace. Reversing the order of two answers for a reviewer is a separate control.

To test retrieval, give both systems the same requests, selected page IDs and local catalogue. Log the pages each actually sent to the writer, including any further reads. If the system saw only titles, leave `read` empty in that event. Never supply the grading key or a later question. Compare source use and application as below, substituting the packet split. The [data-only archive](https://github.com/kuzeyatay/foothold/releases/download/v1.7.0/foothold-sources.zip) includes `selection.jsonl` for each packet split.

### What a further read contributed

* `selection.selection_gaps` counts required pieces of evidence missing from the supplied set. `selection_gaps_filled` counts how many of those the writer actually received. `outside_selection` counts distinct pages beyond that set, whether relevant or irrelevant.
* `added_evidence` tracks reads after the initial automatic delivery. A new link is a required piece of evidence reaching the writer for the first time. An event that brings two missing facts can count once under `events_adding_support` and twice under `links_added`. Duplicate pages count toward `repeated_reads`. Verification can be useful even when it supplies no new link. These counts include late reads. Check `complete_in_budget` separately.
* A supported page credit can take the form `[Title](/docs/d-0123456789ab.pdf#page=3)` when the catalogue identifies page 3 of that document. A conflicting page number in the label is invalid. The deterministic check uses identifiers, never a network request.
* An immediate, unambiguous inline citation after a quotation of three or more words binds that quotation to its own source. `misattributed_quotes` tracks misplaced credits even if both sources appear elsewhere. Lists of citations, distant bibliographies, paraphrases and surrounding prose need review. Pass both traces to `compare` so that the reviewer can check each step against the evidence that side saw.
* For a graph, record the axes, units and representative observed points in the answer's `observations` field. Sample near a change and inside a curved interval. Do not paste the reference answer into the observations. The suite does not execute plotting code.

## Run another system

1. Give your system the exported questions. Each has an opaque ID, the supplied context and the question. The context may be empty. Load the two catalogues into separate indexes or expose the search and open commands as tools. Keep the public channel isolated from local terms. The test identifiers are invented. Do not send them to a real search provider.
2. Run each request without feedback. Save a trace of the searches and the material actually passed to the writer. Preserve the order. Log blocked attempts too. The writer must never see the scoring files, annotations, later questions, reviews or the list of target sources.
3. Save each answer under the matching ID and repetition. Record model identity, tool calls, timing, retries and token counts for the entire task if available. [Answer format and cost conventions](SUITE.md) apply. Keep the supplied inputs, access, model, effort, retry limits, environment and accounting the same for paired runs. Alternate which system goes first.
4. Develop on `library-dev`, select on `library-validation` and evaluate once on `library-test`. Each split has 24 requests in 9 families with 11 changed problems. The documents and families are separate. These are public holdouts. Anyone with the package can inspect the key. Disclose any prior exposure. If you tune after seeing the test results, use fresh material for the next independent claim.

Each line of a trace is a JSON object for one question and one repetition. This schematic record uses placeholders. A runnable trace comes from the `search` command above.

```json
{"id":"QUESTION_ID","repeat":1,"elapsed_ms":12,"events":[{"op":"search","channel":"local","query":"two word query","ranked":["PAGE_A","PAGE_B"],"read":["PAGE_B"]}]}
```

| Field | Meaning |
|---|---|
| `id`, `repeat` | Exported ID and positive repetition number. Start at 1. Every request needs the same number of repetitions. |
| `elapsed_ms` | Optional nonnegative integer for elapsed retrieval time. Keep end-to-end time on the answer. |
| `events` | In delivery order. An empty list means there was no search. |
| `op` | `auto` for automatic local evidence, `search` for explicit discovery or `open` for one page. |
| `channel` | `local` or `public`. Split a mixed call into channel records. Keep the actual outgoing query for each public action. |
| `query` | Nonempty query text or the address of a direct read. Include attempted private terms in a blocked test record so the evaluator can tell which safeguard worked. |
| `ranked` | Ordered page IDs the tool returned, including titles without bodies. Each ID appears at most once in this event. |
| `read` | Ordered subset whose bodies reached the answerer. Use the optional field below for a partial body. A failed fetch or search title alone never qualifies. Repeated deliveries cost tokens again. |
| `excerpts` | Optional object keyed by IDs in this event's `read`. Each value is a nonempty, exact, contiguous part of that page body, shorter than the full text. Omit the key for a complete read. Log separate excerpts as separate events in delivery order. |
| `blocked`, `failed` | Optional booleans for a prevented attempt and an executed failure. Either requires empty result lists. A blocked attempt is tracked separately from an exposure. |
| `fanout` | Optional on `search` or `open`. Give all parts of one executed fan-out the same positive integer within a request. Start a new number for the next invocation. Use `0` for a direct tool. Omit it on `auto` or if the method is unknown. |

For instance, a partial read might have `"read":["PAGE_A"],"excerpts":{"PAGE_A":"A verbatim sentence."}` inside the event. In a real trace use the exported identifier and an actual span. The evaluator rejects edited or invented text. The writer and reviewer reading records contain the supplied span. The reviewer has a separate reference for grading. Quotation checks never join two fragments into one span.

The evaluator trusts your trace. Record tool execution, not a proposal or a tool name mentioned in prose. Use actual application logs when possible. If the same excerpt appears twice in a single provider payload, include that cost in the answer's measured usage. The trace scores passage delivery, not every copy in a wrapper.

## Measure the answer separately

```sh
python foothold-suite.pyz assess right-trace.jsonl --answers right.jsonl --split library-dev --out use.json
python foothold-suite.pyz cost left.jsonl right.jsonl --split library-dev --out costs.json
```

A writer can also run on a fixed trace. With the commands below the suite prints a plan without contacting a model or creating an answer. Set up the endpoint and exact model IDs as described in [the guide](SUITE.md). Add `--run` to a model command when ready. This sends the test inputs to that endpoint and may incur costs. Use fresh output names. Repetitions for a library writer come from its trace.

```sh
python foothold-suite.pyz write --split library-dev --trace reference.jsonl --model WRITER_ID --out left.jsonl
python foothold-suite.pyz write --split library-dev --trace right-trace.jsonl --model WRITER_ID --out right.jsonl
python foothold-suite.pyz compare left.jsonl right.jsonl --left-trace reference.jsonl --right-trace right-trace.jsonl --split library-dev --model REVIEWER_ID --out paired.json
python foothold-suite.pyz probe left.jsonl --split library-dev --model READER_ID --out left-probe.json
python foothold-suite.pyz probe right.jsonl --split library-dev --model READER_ID --out right-probe.json
python foothold-suite.pyz probe --control empty --split library-dev --model READER_ID --out empty.json
python foothold-suite.pyz probe --control source --split library-dev --model READER_ID --out source.json
```

A trace-aware reviewer sees the reference facts, both answers and each answer's actual reading. The two presentation orders swap readings along with answers. The reviewer never gets the system names, timings or action lists. The changed-problem reader sees the question it must solve and the permitted givens with one answer. It does not see the search records or the scoring key. The empty control has no explanation. The source control gets the checked supporting passages, which only the evaluator can select. For repeated answers use the matching `--repeats` on both controls.

After completing the runs, build the private comparison offline.

```sh
python foothold-suite.pyz report paired.json --left left.jsonl --right right.jsonl --left-trace reference.jsonl --right-trace right-trace.jsonl --probe-left left-probe.json --probe-right right-probe.json --empty empty.json --source source.json --out review.html
```

Each side can have its own trace. Use the same trace on both sides when comparing only writing. An HTML report may contain the answers, retrieved text, checked sources, hidden requirements and changed problems. Keep it away from the writer. For previously recorded reviews, supplying traces only to the report scores discovery separately. It cannot retroactively give the reviewer evidence.

## Interpret the numbers

* A **link** is one required fact or reasoning step. Any original page in that link's list is acceptable. A generated card can locate the source but cannot satisfy the requirement. A question can need several links, including contributions from different documents.
* Rank counts the first occurrence in the combined result list, including unopened results. Recall at 3 divides links found among the first three unique results by all required links. Mean reciprocal rank averages the reciprocal of the first relevant rank across questions that need evidence, with zero for a miss. It can look high even when a second necessary passage was missed.
* The default budget is 128 passage-body tokens, measured in advance with `o200k_base`. Change it equally on both sides with `--budget` on search, assessment and report. A delivered page counts only if it fits in full by that point. Each link can be absent, ranked but unread, excerpt only, delivered beyond budget or delivered in budget. An excerpt spends a full page of the fixed budget as an upper bound. It cannot establish full coverage. Count the actual provider usage separately. The fields `partial_reads` and `partial_page_units` show how much this convention affects the comparison. Off-target tokens include repeated text and alternatives that add no new required link, except the first delivery of a designated related page. Duplicate tokens are also shown separately. Do not add the two.
* **Activation** counts observed fan-out calls, requests with at least one call and untagged actions. A mixed local and public call counts once. Tag executions from the tool log. Finding a tool by name or seeing a model propose one is insufficient. Counts are lower bounds if actions are untagged.
* **First delivery** credits each required link to the first original supplied within budget. The initial automatic passages can answer a request completely. For requests still missing evidence, `gap_closed` counts how often later actions supplied all outstanding links in time. A direct read can achieve that too. Tasks without required sources have no coverage score.
* **Scope** checks direct replies, local evidence, public-only requests, mixed evidence and unavailable material separately. Check unsuccessful and blocked actions, extra public actions and attempted exposure of private test identifiers. Exposure uses normalized literal matching. It cannot detect every paraphrase or verify network traffic.
* **Attribution** distinguishes a document link from a precise page. Use `[p-…]` or an unambiguous Markdown document link with an explicit page label. Use the document ID as the final path component or the encoded `note` value, optionally ending in `.md` or `.pdf`. A PDF file or `/pdf/<document>` route can use `#page=3`. An ID buried in a tracking parameter earns no credit. A page ID in a linked label must agree with the document and any page locator. It checks straight and curly double-quoted spans and Markdown block quotes against the delivered material, normalizing Unicode and spaces. A full sentence from a credited required original is necessary on quote tasks. A short title alone cannot pass. This is a mechanical check. Review the context and the link target yourself.
* **Use** is judged separately. A source can name a quantity without explaining how to compute it. Two facts may occur together without one causing the other. A reasonable illustration can go beyond the source if the writer identifies the inference. Inspect correctness, grounding and the reasoning step even when the citation is perfect.
* **Paired evidence** groups answer pairs by what both writers actually received. The same ordered pages, including exact excerpts and repeats, can still produce different answers. Conversely, one writer may have received a decisive passage that the other missed. The report compares explanation gains and losses with changes on the application test in each group. It includes late deliveries here because a writer can use them. Group membership alone cannot isolate a causal effect.
* **Transfer** asks whether the reader can apply the idea with a changed condition. Look at the source and empty controls alongside it. The reader can solve some problems independently or fail despite good material. Neither a model preference nor a reader score demonstrates human learning.

Report wins, losses, ties and disagreements between orders. State the number of independent families, repetitions, changed problems and controls. Show retrieval costs alongside provider usage for the complete task, including tool rounds. Count offline reviewer and reader costs separately. A shorter search response does not guarantee a cheaper completed answer.

## Background

The separation of evidence access and answer quality follows work on [knowledge-intensive tasks with provenance](https://aclanthology.org/2021.naacl-main.200/), [retrieval diagnostics](https://arxiv.org/abs/2408.08067) and [sufficient context](https://arxiv.org/abs/2411.06037). [HotpotQA](https://aclanthology.org/D18-1259/) motivates checking several supporting facts. [ALCE](https://aclanthology.org/2023.emnlp-main.398/) motivates checking attribution separately. The [teaching checks](SUITE_CHECKS.md) discuss worked steps, scope, transfer and reviewer bias. The synthetic documents and scoring conventions here are original to this collection.
