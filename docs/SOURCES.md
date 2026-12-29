# Did the answer use the right evidence?

A diagram can supply the reason a device works. A glossary with the same title can supply the names. A good retrieval test needs both documents in the index and a question that distinguishes them.

Foothold 1.4 adds 72 questions, 100 short pages and 33 changed problems to the [application suite](SUITE.md). All the material is synthetic. The public channel acts as a small, frozen web. No command contacts the sites described in the collection. No site is required to exist. There are two separate experiments.

* **Retrieval** measures whether a system found and delivered the passages required to answer. This part runs offline without model calls.
* **Use** measures whether the answer makes the right inference, respects the source, fits the request and lets an independent reader solve a related problem. Run it on answers you collected yourself, or let the suite send selected tasks to a model you configure.

## Try it locally

Download [foothold-suite.pyz](https://github.com/kuzeyatay/foothold/releases/download/v1.4.0/foothold-suite.pyz). It needs Python 3.9 or later and no third-party packages. From a checkout substitute `python -m foothold.suite`.

If you just want the inputs, download [foothold-sources.zip](https://github.com/kuzeyatay/foothold/releases/download/v1.4.0/foothold-sources.zip). Each split has the questions and two catalogues. Keep the validation and test folders separate from development. The zip omits the grading keys and changed problems. Rebuild both downloads from a checkout with `python scripts/package_suite.py foothold-suite.pyz --sources foothold-sources.zip`.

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
| `read` | Ordered subset whose full bodies reached the answerer. A snippet, a failed fetch or a search listing does not qualify. Duplicates across events cost tokens again. |
| `blocked`, `failed` | Optional booleans for a prevented attempt and an executed failure. Either requires empty result lists. A blocked attempt is tracked separately from an exposure. |
| `fanout` | Optional on `search` or `open`. Give all parts of one executed fan-out the same positive integer within a request. Start a new number for the next invocation. Use `0` for a direct tool. Omit it on `auto` or if the method is unknown. |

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
* The default budget is 128 passage-body tokens, measured in advance with `o200k_base`. Change it equally on both sides with `--budget` on search, assessment and report. A delivered page counts only if it fits in full by that point. The four states are absent, ranked but unread, delivered beyond budget, and delivered in budget. Off-target tokens include repeated text and alternatives that add no new required link, except the first delivery of a designated related page. Duplicate tokens are also shown separately. Do not add the two.
* **Activation** counts observed fan-out calls, requests with at least one call and untagged actions. A mixed local and public call counts once. Tag executions from the tool log. Finding a tool by name or seeing a model propose one is insufficient. Counts are lower bounds if actions are untagged.
* **First delivery** credits each required link to the first original supplied within budget. The initial automatic passages can answer a request completely. For requests still missing evidence, `gap_closed` counts how often later actions supplied all outstanding links in time. A direct read can achieve that too. Tasks without required sources have no coverage score.
* **Scope** checks direct replies, local evidence, public-only requests, mixed evidence and unavailable material separately. Check unsuccessful and blocked actions, extra public actions and attempted exposure of private test identifiers. Exposure uses normalized literal matching. It cannot detect every paraphrase or verify network traffic.
* **Attribution** distinguishes a document link from a precise page. Use `[p-…]` or an unambiguous Markdown document link with an explicit page label. The scorer recognizes a document ID in the destination, including an encoded path. It checks straight and curly double-quoted spans and Markdown block quotes against the delivered material, normalizing Unicode and spaces. A full sentence from a credited required original is necessary on quote tasks. A short title alone cannot pass. This is a mechanical check. Review the context and the link target yourself.
* **Use** is judged separately. A source can name a quantity without explaining how to compute it. Two facts may occur together without one causing the other. A reasonable illustration can go beyond the source if the writer identifies the inference. Inspect correctness, grounding and the reasoning step even when the citation is perfect.
* **Transfer** asks whether the reader can apply the idea with a changed condition. Look at the source and empty controls alongside it. The reader can solve some problems independently or fail despite good material. Neither a model preference nor a reader score demonstrates human learning.

Report wins, losses, ties and disagreements between orders. State the number of independent families, repetitions, changed problems and controls. Show retrieval costs alongside provider usage for the complete task, including tool rounds. Count offline reviewer and reader costs separately. A shorter search response does not guarantee a cheaper completed answer.

## Background

The separation of evidence access and answer quality follows work on [knowledge-intensive tasks with provenance](https://aclanthology.org/2021.naacl-main.200/), [retrieval diagnostics](https://arxiv.org/abs/2408.08067) and [sufficient context](https://arxiv.org/abs/2411.06037). [HotpotQA](https://aclanthology.org/D18-1259/) motivates checking several supporting facts. [ALCE](https://aclanthology.org/2023.emnlp-main.398/) motivates checking attribution separately. The [teaching checks](SUITE_CHECKS.md) discuss worked steps, scope, transfer and reviewer bias. The synthetic documents and scoring conventions here are original to this collection.
