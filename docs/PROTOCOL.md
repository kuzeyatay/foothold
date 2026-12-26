# Protocol (written 25 December 2026, before any test text was scored)

*This is the working log. For publication, details about accounts and private material were removed; no rule, number or
result was changed. Files named under `data/private` are not in this repository.*

## What Foothold claims to measure
Whether one stated reader, reading an explanation once from top to bottom, can follow every step and
use the idea afterwards. It does not measure how much a real person remembers a week later.

## Fixed before testing
- Judge for all prompted methods: `gpt-6-luna`, low effort. Same judge, same texts, one call per text.
- `votes_test.jsonl` sha256 starts `a3cc7a1ff768e5ef` (345 pairs: 146 Chatbot Arena, 199 Reddit
  ELI5/AskScience). People chose the winner. One pair per question. None of it is used for tuning.
- `votes_dev.jsonl` sha256 starts `b03b31c40931089f` (164 pairs). All tuning happens here.
- `owner_picks.jsonl`: 47 blind choices by the author, not published. Never used for tuning.
- Prompts and weights are frozen (hash in `docs/FREEZE.json`) before the test sets are run.

## Tests
1. **Public votes.** Share of test pairs where the method's higher score is the answer people chose (tie = 0.5).
2. **The author's picks.** Same measure on the 47 private choices.
3. **Planted faults.** Take sound explanations, break each in one known way, and see whether the broken copy
   scores lower. Harmless rewordings must *not* lower the score much. Faults come from the author's written
   complaints and from the literature. A different model from the judge writes them.
4. **Away game.** MRBench's own human annotations of tutor replies: does the method prefer the reply its
   annotators marked better? This is a rival's home ground.
5. **Repeatability.** Score the same texts twice and compare.
6. **Length.** Repeat test 1 on pairs of similar length, because people's votes lean towards longer answers.

## Rivals
MT-Bench single and pairwise and WildBench use their published prompts word for word. TutorBench and MRBench
publish rubrics, not a prompt for this situation, so ours are labelled adaptations; TutorBench's rubrics are
expert-written and ours are generated, which may understate it. MathTutorBench is its real released model.
Codex's five checks are the earlier Breadboard benchmark. Reading grade and answer length are free baselines.

## What counts as winning
- Uncertainty is a paired bootstrap over questions (10,000 draws), Foothold minus rival.
- "Better than X" needs a 95% interval above zero. Otherwise the wording is "level with X" or "behind X".
- "Best" may only be claimed for tests where Foothold is better than every rival under that rule. If it is not
  best at something, the report says so in the summary, not in a footnote.
- Foothold has fitted weights and the rivals do not, so an unfitted Foothold (plain mean of its eight parts
  minus its marks) is reported next to it.

## Change 1 (25 December, before any test text was judged)
The model service refused connections at nine requests at a time. Requests now go out two at a time, and test 1
to 4 compare both texts in **one call per pair**, which is the published form for MT-Bench, WildBench and Codex's
checks. Test 1 uses the first 125 pairs of each source (250 in total) in the files' existing random order.

## Change 2 (25 December, after tuning, before any test text was judged)
- Fitting the part weights freely on the tuning votes gave **zero weight to being true**, because public voters did not
  reward it. The shipped weights are therefore half equal, half fitted, and every point of mark weight costs one point.
- Test 1 uses the first **100** pairs of each source (200 in total) to keep the load on the model service down.
- Planted faults and single texts are scored one text per call. The confidence intervals there resample the 16 base
  texts, because the four broken copies of one text are not independent.
- An extra control for test 3: the broken copy is also compared with a *harmlessly edited* copy of the same text, so a
  method cannot win by marking down any edited text.
- Test 4 uses 40 MRBench dialogues, one pair each, where the human annotations differ by at least a quarter of the scale.
- The judge prompt changed once during tuning (a narrower meaning of WRONG). Nothing else in it was changed.
- A code test found 1 test question(s) that also appeared in the tuning set. They were removed before testing. The test
  file now has 344 pairs and its sha256 starts `021ddbde01bc246c`.

## Change 3 (25 December, written after seeing test 3 and before any new text existed)
Test 3 came out in Foothold's favour, but against MT-Bench, MRBench-style and Codex five checks the interval still
included zero with only 16 base texts. So there is **one** repeat, fixed here in advance:
- 40 new base texts: 20 human ELI-Why explanations and 20 AI ones, on questions not used before. Same writer, same
  eight faults, same two harmless edits, same prompts, weights and judge.
- Methods: Foothold and the three it could not be separated from. The rivals it already beat are not run again.
- The measure is the one in test 3 (sound copy above broken copy), resampling the 40 base texts.
- The repeat is reported **on its own**, next to the first batch, whatever it shows. There will be no third batch.

## Notes on reading the results (25 December, after tests 2 to 4)
- MathTutorBench's reward model scored 98% on test 4. Its paper says it was trained on 4,521 preference pairs built from
  MRBench's human labels, by the same "more desired criteria" rule test 4 uses. It has very likely seen these answers, so
  its result there is shown but not counted as a win or a loss.
- Change 3 asked for 40 base texts in the repeat. Only 10 unused human ELI-Why explanations of the right length existed,
  so the batch has 30 (10 human, 20 AI). Noted before the repeat was scored.

## Change 4 (25 December, after seeing the first scores of the final texts; the scorer itself is unchanged)
AI answers scored far above human texts. Reading the marks showed two reasons to doubt the size of that gap:
- The "people on the web" texts are ELI-Why excerpts, a third of them written for PhD level, scored for a newcomer. They
  are replaced as the human side by **20 Reddit explainlikeimfive answers** (Stanford Human Preferences, before ChatGPT):
  written by a person for exactly that question, the best-voted answer in the data, 100 to 350 words, drawn at random from
  questions not used anywhere else here. A plain model and Breadboard answer the same 20 questions.
- The judge may reward polished language. **Control:** twelve sections of the author's own study notes (private, not published) with only the language tidied
  (spelling, grammar, full sentences, layout), same content, order, examples, symbols and mistakes. The gap between notes
  and tidied notes shows how much is language.
WRONG marks are not reliable one by one: some were false alarms on correct textbook statements. Any error named in the
report was checked by hand.

## Version 2 with a local judge (written 26 December 2026, before any local reply was read)
The weekly usage limit was reached, so version 2 is tried with a small local judge (Qwen3.5-4B, 4-bit),
the same for every method. All earlier fault texts are tuning data here.
- **Is the judge usable?** Pilot on the 30 repeat bases. It is usable only if at least one prompted method prefers the sound
  text to the broken copy with a 95% interval (clustered by base text) wholly above 50%. If not, the attempt stops and is
  reported as "judge too weak": it says nothing for or against any method.
- **If usable:** version 2 = Foothold + MRBench-style, each divided by its spread on tuning data. It is frozen before new
  texts are scored, tested once on new texts, and every rival gets the same number of readings. "Better" still means a
  95% interval wholly above zero. One test only, reported whatever it shows.
- A win with this judge would hold for this judge and this test only.
- **Outcome (26 December 2026):** the judge was usable (MT-Bench .662 [.596, .729], Foothold .667 [.554, .767]). The new-text
  test was not run: on tuning data version 2 led MT-Bench by only .036, which would need about 550 new texts.
  This is a decision not to test, made after seeing tuning data only. No version 2 was frozen or released.

## Change 5: the one test of Foothold 2 with the main judge (26 December 2026, written before any new text existed)
This test was run after the usage limit reset. Earlier it was said there would be no third fault batch; that held for
Foothold 1. This batch tests a different scorer, and it is the only test Foothold 2 gets.
- **Scorer:** `foothold/v2.py`. One Foothold reading and one MRBench-style reading, each divided by its spread on the two
  finished batches, added equally. It was chosen after seeing those batches, so they are tuning data and do not count.
- **Texts:** 66 new ones (33 best-voted Reddit answers, 33 written by gpt-6.2-sol for ELI-Why questions), none used before.
  Each gets two broken copies and one harmless edit, with the same instructions as before. Copies in which nothing changed
  are dropped before judging.
- **Judge:** gpt-6-luna, low effort, two requests at a time. If it stops early, whatever complete comparisons exist are reported as such.
- **Equal effort:** Foothold 2 uses two readings, so MT-Bench, MRBench-style and Codex's checks get two each, averaged.
- **Deciding measure:** how often the sound text scores above its broken copy (ties count half). 10,000 redraws of the 66 texts.
  "Better" means the 95% range of the lead is wholly above zero.
- **Claim:** "best of the tested methods at noticing planted faults" only if Foothold 2 is better than all five: MT-Bench,
  MRBench-style, Codex's checks, longer wins, reading grade. Otherwise the claim is not made.
- **Also reported, whatever they show:** the harmless-edit comparison; Foothold 1 alone; and a mix of MT-Bench with
  MRBench-style. If that mix does as well, the gain comes from mixing two readings and not from Foothold.
- **Not included:** WildBench, TutorBench-style and MathTutorBench's model, which Foothold 1 already beat in the first batch.
- **Known advantage:** the fault kinds come from the same complaints that Foothold's marks were built on. MRBench-style is
  both a rival and half of Foothold 2.
- The analysis (`scripts/report_v2.py`) was rehearsed on the old repeat batch only.
- **Outcome:** claim not made. Foothold 2 was better than 1 of 5 rivals (.658 [.564, .748]) and is not adopted. Foothold 1
  remains the released scorer. Foothold 2 gets no further test.

## Correction (26 December 2026, after all tests)
Two different MRBench dialogues share one ID, so their results had been mixed up. Both are left out, which leaves 38 of the 40
pairs in test 4 (`scripts/correct_mrbench.py`). No other data set has a repeated ID.
