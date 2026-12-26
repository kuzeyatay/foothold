# Foothold: results

26 December 2026. The rules were frozen before testing, and every change is in [docs/PROTOCOL.md](docs/PROTOCOL.md).
"Better" means the 95% range of the lead is wholly above zero. Anything else is called level.

## Is it the best benchmark of its kind?
**Not proven.** It is in the leading group, and no method leads everywhere.

![How often each scoring method was right](results/figure_methods.png)

| Test | Foothold | Best rival | Verdict |
|---|---|---|---|
| Notices a planted fault, first batch (64 comparisons) | 79% | Longer wins 70%, MT-Bench 69% | Better than WildBench, TutorBench-style, MathTutorBench and reading grade. Level with the rest |
| Same test, 30 new texts (120) | 75% | MRBench-style 74% | Level with MRBench-style, Codex's checks (68%) and longer wins (67%). Ahead of MT-Bench (64%), but the range touches zero, so level |
| Agrees with MRBench's human labels (38) | 74% | MT-Bench 79% | Level with the leaders, better than TutorBench-style, longer wins and reading grade |
| Picks the answer the public picked (200) | 62% | Longer wins 65%, WildBench 64% | Level with WildBench, MT-Bench, MRBench-style, longer wins and reading grade. Better than TutorBench-style, Codex's checks and MathTutorBench |
| Picks the answer the author picked (47, blind) | 53% | MT-Bench, WildBench 55% | A coin flip, for every method |

- **Simply picking the longer answer** matched the public as well as any AI judge.
- **The first fault result partly faded.** Against a *harmlessly edited* copy, Foothold preferred the sound text 80% of the
  time in the first batch and 56% in the second.
- **MathTutorBench's 97%** on MRBench does not count: its model was trained on MRBench's labels.
- **Corrected after the tests:** two MRBench dialogues share one ID and had been mixed up. Leaving both out changed that row from
  70% against 75% to 74% against 79%. The verdict on each prompted method stayed the same.
- WildBench, TutorBench-style and MathTutorBench were left out of later batches because Foothold had already beaten them.

**What only Foothold does:** it says where. In 77% and 74% of the broken texts, one of its marks fell on the changed words.
Marks placed at random would do that 56% and 51% of the time.

## Foothold 2: tried and dropped
Foothold 2 added an MRBench-style reading to Foothold's. On the finished batches it looked best (82%), so it got one test on
66 new texts (130 comparisons), with the rules frozen first and two readings for each rival.

| Method | Prefers the sound text over the broken one | Foothold 2's lead, 95% range | Verdict |
|---|---|---|---|
| Foothold, one reading (control) | 72% | -14 to +2 | level |
| MT-Bench, two readings | 69% | -13 to +5 | level |
| **Foothold 2** | **66%** | | |
| Longer wins | 64% | -11 to +15 | level |
| MRBench-style, two readings | 62% | -5 to +12 | level |
| Codex's checks, two readings | 60% | -4 to +16 | level |
| Reading grade | 28% | +25 to +50 | better |

It needed a clear lead over all five rivals and had it over one. The earlier 82% was mostly luck: the mix had been picked on
those same texts. Five of 1,848 readings failed, which removed 2 of 132 comparisons.

### Foothold over all three batches (exploratory)
Worked out after seeing the results, so it is a hint and not a proof. One reading each, 314 comparisons, 112 texts.

| Method | Prefers the sound text | Foothold's lead, 95% range |
|---|---|---|
| **Foothold** | **74%** | |
| MRBench-style | 67% | +0 to +15 |
| Longer wins | 66% | +0 to +16 |
| MT-Bench | 65% | +3 to +15 |
| Codex's checks | 63% | +4 to +17 |

The planted faults resemble the kinds of problem Foothold was built to mark, which gives it an advantage here.

## Scores for different writers
Averages of three readings per text. The judge never saw who wrote a text.

**Twelve engineering questions**

| Writer | Texts | Newcomer | 95% range | Classmate | Second judge, newcomer / classmate |
|---|---|---|---|---|---|
| Plain AI (gpt-6.2-sol) | 12 | 90 | 87 to 93 | 88 | 73 / 88 |
| [Breadboard](https://github.com/kuzeyatay/breadboard) (same model, its own instructions) | 12 | 85 | 81 to 89 | 88 | 77 / 94 |
| Older AI (gpt-5.6-sol) | 12 | 81 | 76 to 86 | 83 | 58 / 76 |
| Textbook passages | 5 | 62 | 57 to 68 | 60 | 49 / 67 |
| Wikipedia, 2021 | 12 | 38 | 29 to 47 | 40 | 30 / 38 |

**Twenty questions from Reddit's explainlikeimfive:** plain AI 75, Breadboard 66, the best-voted human answer 24.

**The 60 core student questions:** Breadboard 89, the same model without its instructions 86. The difference (+3.5, range
-0.5 to +7.5) is not certain, and Breadboard's instructions were partly tuned on this question bank.

## Read these scores with care
1. **AI texts may be favoured.** Both judges and all AI writers come from the same company. The best-voted Reddit answers got 24,
   though many people liked them. In the [ELI-Why study](https://arxiv.org/abs/2506.14200) people found web texts matched
   the intended reader more often (79%) than GPT-4's (50%).
2. **The match is not equal.** The AI answered the exact question. Textbooks and Wikipedia were written for other purposes.
3. **Single "wrong" marks are unreliable.** The judge called some correct textbook statements wrong.
4. **Single readings move by about 6 points.** Compare groups, and use at least three readings.
5. **TutorBench-style and MRBench-style are adaptations** of published rubrics, not the authors' own judges.
6. **The author's own benchmark was scored by its author.** Foothold, the adaptations of its rivals and the planted faults were
   all made in the same project. An independent test would be worth more than any of these.

## How it was run
Judge `gpt-6-luna` (low effort), second judge `gpt-6.3-astra`, two requests at a time. The results are in `results/`.
Texts that belong to other people, and the author's private notes and picks, are not included.
