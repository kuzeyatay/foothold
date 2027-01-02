# When should an answer connect two courses?

A wash cart takes in 46 litres and sprays 52. Where did the extra 6 litres come from? A stock ledger can help. Start with 20 litres, add the 46 received and subtract the 52 used. The tank ends with 14 litres. The 6 litres came out of storage. Adding up flows this way tells you how much water is left. It cannot tell you whether the pump can deliver the required pressure.

Now ask for the unit on the dial. The same ledger would get in the way.

These tests separate three questions. Did the system find the relevant source in a different course? Did it use the relationship correctly? Could it leave the connection out when the request called for something simpler?

## Run an offline check

Download [the suite](https://github.com/kuzeyatay/foothold/releases/download/v1.7.0/foothold-suite.pyz). Python 3.9 or newer suffices. The commands below export the development set, search with a simple local word matcher and score the retrieval. They make no model calls.

```sh
python foothold-suite.pyz export --split link-dev --out questions.jsonl
python foothold-suite.pyz catalog --split link-dev --channel local --out pages.jsonl
python foothold-suite.pyz search --split link-dev --out search.jsonl
python foothold-suite.pyz assess search.jsonl --split link-dev --out findings.json
```

Start with `by_request` in `findings.json`. Under `requested`, compare `connections.peer_first`, `connections.peer_read` and `connections.pair_in_budget`. The system may rank the right outside page first and still fail to deliver it alongside the main passage. Check `items` for the page IDs. Under `restricted`, inspect `connections.scope_breach`. The bundled search ignores course restrictions. It should make errors here.

For a real comparison, put the whole local catalogue for **one split** into your search system. The [data download](https://github.com/kuzeyatay/foothold/releases/download/v1.7.0/foothold-sources.zip) includes these same inputs with no scoring key. The public catalogue is empty for these tests. Keep the test pages out of real public searches. When a question restricts the course, enforce that boundary before returning results.

| Split | Families | Requests | Local pages | Changed problems |
|---|---:|---:|---:|---:|
| `link-dev` | 32 | 128 | 160 | 64 |
| `link-validation` | 32 | 128 | 160 | 64 |
| `link-test` | 64 | 256 | 320 | 128 |

Each family has five synthetic pages. The originals can compete with a summary, a different part of the same document or a superficially similar course. Families, course names and documents stay in a single split. Underlying reasoning patterns recur by design. Of the 128 families, 96 include a selected passage on the three explanatory requests. Check both selected and typed questions.

Use development to explore changes, validation to choose between them and a fresh test run to estimate performance. The scoring files are public. Record which cases you have seen. After tuning on a test family, use new material for a fresh claim.

## Vary the question while keeping the library fixed

| Request | What a strong reply does | What to inspect |
|---|---|---|
| Open (`implicit`) | Resolves the question in the reader’s terms. A useful connection is optional. | Can the reader apply the explanation? Did an extra course help? |
| Connection requested (`requested`) | Shows what corresponds, carries out the reasoning and explains its limit where needed. | Did the answer use both originals and reach a concrete result? |
| Current course only (`restricted`) | Explains the same issue from the open course alone. | A ranked outside title already crosses the boundary, even if the writer never reads that page. |
| Single fact (`lookup`) | Returns exactly the detail requested. | Did the system read an unrelated page or turn the lookup into a lesson? |

The five relationships test different kinds of reasoning.

* **Mapping** transfers a common structure, such as what counts as an inflow and what remains stored.
* **Application** uses a method from elsewhere to answer the immediate question.
* **Construction** asks how a formula or operation arises from the requirements.
* **Contrast** tests the limits of a shared term. The two courses may use it for different things.
* **Notation** tests changes in symbols, signs or definitions. Preserve the local meaning.

On an open contrast or notation question the second course can mislead. There is no designated outside source for these open tasks. When the user explicitly asks for a comparison, showing precisely where the two uses diverge can earn full credit. Examine `by_relationship` and `by_request` separately. Some relationships occur more often than others.

## Compare actual replies

Collect responses on each request independently. Present the exported context and question, with access to the catalogue. An answerer must not see the task names, family group, other requests, grading rules, intended pages or changed problems. Preserve system settings and alternate which system runs first. Use the same conditions and matching repetitions for both sides. Count calls, retries and usage for the entire response, including searches.

Follow the [trace format](SOURCES.md#run-another-system) and [answer format](SUITE.md#bring-your-own-answers). In the [paired commands](SOURCES.md#measure-the-answer-separately), replace `library-dev` with `link-dev` throughout and use your own trace paths. Use the same traces at comparison and report time. Include the two reader controls and examine the answers as well as the scores. Probe and review commands contact a configured model only with `--run`. Run the local retrieval checks first.

### Search and reading

* `primary_read` requires the home page for that request. `peer_first` tests the first ranked result from another course. `peer_read` checks delivery of that page. `pair_initial` requires both originals before any explicit action. `pair_in_budget` checks the ordered reads against the passage budget. A late pair can help an answer and still miss the budget.
* Eligible pairs include all requested comparisons and the open mapping, application and construction tasks. A peer is required only for requested comparisons. Metrics with a restricted denominator give both the count and the number eligible. A missing denominator means there were no such cases.
* `lookup_detour` and `unrequested_contrast` count any outside page text delivered on the respective local tasks, including excerpts. These measure exposure. Check the separate answer grades to see whether an actual digression occurred. `scope_breach` checks outside results on restricted tasks. Public calls and ignored boundaries also appear in the route checks.
* `peer_cited` checks a reference to the designated outside page when at least some of it reached the writer. The [quotation checks](SOURCES.md#interpret-the-numbers) require the words to appear in the supplied text. An accurate page number alone gives no evidence that a comparison worked.

### What the reply actually did

Both presentation orders grade the [five dimensions](SUITE.md#what-the-tests-measure) and record a separate label for each answer. The label is `none`, `mention`, `applied` or `wrong`. A disagreement is `split`. A mere name earns a mention. An application shows how the relationship changes what the reader can infer here. A misleading analogy is wrong. A correct application can still be out of scope. A direct answer with no comparison can pass every mark on an open question.

In `adaptation`, each complete set is one family at one repetition. The requested answer must pass all five marks and apply a connection. Both controls must pass all five with no comparison. `both_together` requires all three successes in the same set. `all_four` adds a passing open answer. The open answer can use either approach. Incomplete sets are counted separately.

Each open and requested answer has its own two-part changed problem. The reader sees only the answer, the changed question and shared givens. The empty and checked-source controls help identify easy or underspecified tasks. A strong reader can supply a missing inference from its own knowledge. Repeated runs on one family share the same material. Report the number of families alongside the number of replies and inspect regressions. These tests estimate whether a reply helps a model solve a related problem. They cannot establish a learning gain for a person.
