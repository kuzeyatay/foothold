# When does a graph help?

If a pump stops, the amount of water in a tank can stay continuous while its rate of change jumps. A reader who gets the right formula can still draw a sudden loss of water. Another reader might need only the final volume. The three requests in each family hold the material fixed and change what the person wants.

| Request | What to check |
|---|---|
| `plot` | Work from the given quantities to the equation. Draw the requested series. Explain how a visible feature follows from the calculation. |
| `interpret` | Resolve a specific uncertainty with a concrete step. A graph is optional. Check any graph supplied. |
| `deliver` | Give a narrow result or a finished piece of writing. An unsolicited chart is a scope error. |

There are five independent families in each of `curve-dev`, `curve-validation` and `curve-test`. Each family has three requests and two withheld applications. Reserve the last split until you have settled on a method. Use a fresh conversation for each request. A writer gets only the exported question and context. Keep any application, reference function, observation schedule or grade away from it.

## Get a first result

The [application suite](SUITE.md) accepts answers from any system. The normal comparison, application and cost commands work on each graph split. No plotting package is required.

```sh
python foothold-suite.pyz export --split curve-dev --out questions.jsonl
```

Save the replies as described in [Bring your own answers](SUITE.md#bring-your-own-answers). Include visible facts from figures in `observations` for a text reviewer. Preserve what the figure actually shows, including mistakes. Leave out hidden formulas, answer keys and judgments. A sentence claiming that a graph exists cannot establish that one rendered.

After the answers are final, request the horizontal coordinates to inspect.

```sh
python foothold-suite.pyz grid answers.jsonl --split curve-dev --out positions.jsonl
```

Each line has `id`, `repeat`, `answer_digest` and `positions`. Collect one record per reply. Copy the three identifiers, replace `positions` with a `series` array and set `unreadable` to the number of charts you could not inspect. Include chart-free replies with an empty array and zero unreadable charts. A placeholder, malformed chart or chart for which you cannot extract data needs an unreadable count.

The following record illustrates the format for an unrelated three-point chart. Use the identifiers from your file.

```json
{"id":"f-000000000000","repeat":1,"answer_digest":"copy from positions","series":[{"kind":"discrete","x_unit":"visit","y_unit":"credit","domain":[0,2],"points":[[0,1],[1,4],[2,7]]}],"unreadable":0}
```

* Record each plotted line or set of observations separately, in any order. Retain the same identity through intersections. A duplicate attachment for an inline graph counts as one graph. Omit grids, cursors and annotation guides.
* Use `continuous`, `discrete` or `unknown` for `kind`. Supply the actual first and last horizontal values in `domain`. For continuous data, sample the displayed function at every supplied position in order. If the plot has a different domain, map the schedule proportionally onto its actual endpoints. Two interpretation questions also support a change of horizontal variable. The checker reports these as `alternate_axes` and verifies the corresponding transformation of every value. Check the actual axis name by eye. For counted events record all the actual points, including repeats and any fractional counts. Missing or extra points receive a flag. Do not fill a gap from the answer text.
* Use the units marked on the axes or figure. Normalize equivalent spellings to `s`, `min`, `h`, `m`, `cm`, `mm`, `km`, `m²`, `cm³`, `cm/s`, `L`, `mL`, `%`, `USD`, `visit`, `credit`, `ticket` or `fold`. Use an empty string when unlabeled. Keep the observed numbers in their marked units. If an answer uses a valid rescaling or another view, inspect the flag manually.
* Read data from the plotting system or inspect the result yourself. Keep model output inert. Foothold accepts numeric observations only and runs no writer-supplied program. The digest binds a trace to a reply. It cannot certify that observations are accurate.

```sh
python foothold-suite.pyz check-plots answers.jsonl observations.jsonl --split curve-dev --out checks.json
```

## Compare two systems

If you have a completed blind comparison, include both answers and both chart traces. The report recomputes the checks and shows how often each system passed the written review and the numeric check together. These flags never alter the blind decision.

```sh
python foothold-suite.pyz report comparison.json --left before.jsonl --right after.jsonl --left-plots before-plots.jsonl --right-plots after-plots.jsonl --out report.html
```

## Read a flag

| Flag | Check |
|---|---|
| `missing`, `incomplete` | The request for a plot is missing all or part of the required data. |
| `units`, `continuity`, `domain` | Check the axes, counted or continuous quantity, coverage, sample order and switch points. |
| `values` | At least one series fails to follow any permitted rule across the full set of positions. |
| `unsolicited`, `repeated` | Check whether the extra view serves the request. |
| `unreadable` | An independent observer could not inspect a chart. Examine the rendering and the adapter. |

The schedule uses 64 equal intervals plus the corners of piecewise curves, or every completed count. Coordinates and values use relative tolerance 0.000001 and absolute tolerance 0.0000001. These tolerances suit underlying numeric data. They are too strict for coordinates estimated from pixels. A flag deserves inspection. A clean result cannot establish correct behavior between samples, legibility, interactivity or agreement with the prose. Inspect a few replies visually and check the changed problems separately.

## Why include these cases?

[Beichner's work on graph interpretation](https://www.compadre.org/Portal/items/detail.cfm?ID=2390) documents confusion between a graph's height and slope. [Ainsworth's account of multiple representations](https://doi.org/10.1016/j.learninstruc.2006.03.001) discusses what the reader must do to connect different representations. The [IES practice guide](https://ies.ed.gov/ncee/WWC/Docs/PracticeGuide/20072004.pdf#page=24) recommends pairing relevant graphics with explanations. These motivate checking the mathematical link as well as the graph itself. All tasks here are original. The scores estimate task performance and do not establish how much a person learned.
