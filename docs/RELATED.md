# Other benchmarks, and what Foothold does differently

Checked on 25 December 2026. "People" means the scoring method was compared with human judgement.

| Benchmark | What it scores | Size | How it scores | Checked against people |
|---|---|---|---|---|
| [MT-Bench](https://arxiv.org/abs/2306.05685) | General chat answers | 80 questions | A model picks the better of two, or gives 1 to 10 | Yes, on general chat |
| [WildBench](https://arxiv.org/abs/2406.04770) | Hard real user requests | 1,024 tasks | A checklist per question, then a score or a choice | Yes: 0.95 correlation with Arena rankings, model by model |
| [TutorBench](https://arxiv.org/abs/2510.02663) | Tutoring replies, high school and AP | 1,490 samples, 15,220 criteria | Expert-written weighted rubric per question | Judge against expert labels: 0.78 agreement |
| [MRBench](https://arxiv.org/abs/2412.09416) | A tutor's reply to a student's maths mistake | 192 dialogues, 1,596 replies | Eight teaching dimensions | People labelled the replies; AI judges mostly failed to match them |
| [MathTutorBench](https://arxiv.org/abs/2502.18940) | Maths tutoring | Several task sets | A trained reward model | Expert against novice replies: 0.84. Trained partly on MRBench labels |
| [ELI-Why](https://arxiv.org/abs/2506.14200) | Whether a "why" answer fits a reader's level | 13,392 questions | People and models match answers to school levels | Yes, on the level it seems written for |
| Codex's five checks (Breadboard, December 2026) | Student questions with traps | 673 cases | Five pass/fail checks, blind | No |

The numbers come from the papers. The full appendix prompts were not read for every one of them.

## What was missing
1. **Where it breaks.** These methods return a grade or a choice. None points at the sentence where a reader gets lost.
2. **Proof that the judge notices.** None of the pages read describes breaking a sound explanation in a known way to see if the
   score moves. That is test 3 here.
3. **Any text.** Most assume a chat reply or a tutoring turn. Foothold also has to read a notebook page or an encyclopedia entry.
4. **A stated reader.** The same page can be clear to a classmate and closed to a newcomer. Foothold makes you say who is reading.

## What Foothold borrowed
- From Codex's checks: the question bank with a stated trap for each case, and blind order.
- From TutorBench and WildBench: criteria a judge can check one at a time.
- From MRBench: separate parts instead of one overall grade.
- From ELI-Why: the reader's background decides whether an explanation works.

## Names
No existing benchmark called Foothold turned up in the searches done for this project.
