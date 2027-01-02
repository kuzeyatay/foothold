# How to tell whether a reply helped

An answer can give the right equation and leave a reader unable to build it again. Another can teach a subject well when the reader just wanted the order of three chapters. Foothold checks both failures. [Run the suite](SUITE.md) to compare systems. The checks below describe the scope of the measurements.

## Can the system use an idea from a different course?

The [cross-course checks](CONNECTIONS.md) separate finding a related page, applying its reasoning and knowing when to stay within the question. A shallow match can be especially misleading when two courses use a familiar symbol for different quantities. The tests ask for a correspondence and its consequence when the reader wants a connection. They allow a complete local explanation when that is sufficient.

[Gentner’s structure-mapping account](https://groups.psych.northwestern.edu/gentner/papers/Gentner83.2b.pdf) distinguishes a shared relationship from a shared surface feature. In an experiment with novice negotiators, people who compared cases did better on transfer than those who studied the cases separately. [Gentner, Loewenstein and Thompson](https://groups.psych.northwestern.edu/gentner/papers/GentnerLoewensteinThompson03.pdf) varied the support given for making a comparison. That finding motivates checking what the user could do with a connection. The model-reader result here is a proxy. It cannot establish how a particular student would learn.

The calculation tests recompute the intended results from the synthetic facts or check the expected categories. This catches arithmetic and answer-key errors. It cannot establish that the reader needs the answer or that the judge rewards the right wording. Look for success with the empty control, failures with the original sources and differences between the two presentation orders.

### Reproduce a retrieval failure offline

Run the [cross-course search commands](CONNECTIONS.md#run-an-offline-check) in 1.7.0 with the default budget of 128 passage tokens. The bundled search ranks by words and ignores the instruction to stay in one course. The open and restricted columns measure the same required home passage. The requested column needs both originals. The last two columns are failures of selectivity.

| Split | Tasks per request type | Open covered | Requested covered | Restricted covered | Lookup covered | Restricted with outside result | Lookup with outside read |
|---|---:|---:|---:|---:|---:|---:|---:|
| Development | 32 | 32 | 19 | 32 | 32 | 32 | 26 |
| Validation | 32 | 32 | 20 | 32 | 31 | 32 | 32 |
| Test | 64 | 63 | 47 | 63 | 62 | 64 | 63 |

On the test split, 63 of the 64 restricted tasks received every required page in budget. All 64 also returned a result from outside the permitted course. Optimizing recall alone would hide that failure. These counts come from a deterministic search run without a writer or a reviewer. They make no claim about the quality of a generated answer.

## Can the answer follow a highlight?

The [reading collection](PASSAGES.md) separates three changes. A story appears beside a selected claim. The selection moves to the story. A separate request asks for a specific detail while the original claim is still selected. For each change the report shows gains and losses on matched tasks. A reply can accurately paraphrase a dramatic event and leave the selected mechanism unexplained.

The first two conditions use one changed problem per family. The same reader has to apply the same idea in both. Reviewers see the request, selection and page, while the application problem remains hidden. A changed answer can use a helpful nearby fact or legitimately change its illustration. Inspect the flagged pairs before attributing any loss to distraction.

## Which step does the reader need?

A quantity falls from 4 to 1 at a particular instant. Its ordinary rate stays bounded. A writer introduces a unit impulse into the rate equation and gives it a coefficient of −3. Where did the multiplication come from?

The area under a rate gives the change in the quantity. The extra rate must supply an area of −3. Spread that change over a short time of length ε. A steady extra rate of −3/ε for that time supplies exactly the required area. As ε shrinks, the ordinary rate contributes vanishingly little during the jump. A unit impulse concentrates one unit of area at the instant. Its coefficient must therefore be −3. If a different impulse has area 3, a coefficient of −1 supplies the same change.

The changed area exposes a difference between two answers with the same final equation. A reader who saw only how to verify −3 might not know how to choose the new coefficient. This construction follows [MIT's notes on impulses and jumps](https://ocw.mit.edu/courses/es-1803-differential-equations-spring-2024/mites_1803_s24_day41-notes.pdf). [Kuo and colleagues](https://arxiv.org/abs/1903.05596) studied the connection between calculation and physical meaning in introductory physics. The same question about construction also arises when a writer chooses a denominator, a condition in a program or a rule for sharing a bill.

[Harel's necessity principle](https://mathweb.ucsd.edu/~harel/Two%20Dual%20Assertions.pdf#page=6) gives a useful question to ask of a derivation. What problem was still unsolved just before this new object appeared? [Nathan and Petrosino](https://www.colorado.edu/ics/sites/default/files/attached-files/03-02.pdf) found that, among 48 prospective teachers, those with more advanced math preparation were more likely to see symbolic mastery as a prerequisite for solving verbal problems. Expertise can make an author's preferred order feel inevitable. Test whether the reader can reconstruct the step from the requirement in ordinary language, their notation or a picture. Accept any sound route.

That level of detail is useful for a question about the derivation. Someone checking a sign may need a single subtraction. In the application suite, the source stays fixed in many groups while the request changes.

## What counts as useful evidence?

| Failure to look for | Test | What to inspect |
| --- | --- | --- |
| The reply addresses a neighbouring question. | Rotate replies within a family. | Compare the requested action and the object of that action. |
| The reply lists definitions and jumps to a conclusion. | Apply the rule with a different input. | Look for how the pieces work together and what justifies the deciding operation. |
| A choice sounds compulsory. | Hold the question fixed. Change the source from open to specified. | A real alternative must work on the same givens. Respect a fixed rule when the source provides one. |
| A technical label sounds informative. | Change the sense of a word or ask for a consequence. | Look for a precise local meaning and a usable connection. |
| The figure looks persuasive but the units disagree. | Check the visible axes, readings and worked point together. | Count only what the reader could see. A hidden graph expression cannot substitute for a derivation. |
| A long response wins by including everything. | Test a lookup, a rewrite and an explanation on comparable material. | Check what the extra content contributed and what it cost. |

[Experiments on teaching by omission](https://sll.stanford.edu/docs/2014_and_older_cogsci/2011_cogsci_Gweon_Pelton_Schulz.pdf) motivate checking what a truthful answer leaves implicit. [Research on comparing solution methods](https://cdn.vanderbilt.edu/t2-my/my-prd/wp-content/uploads/sites/3147/2020/01/RittleJohnson_Star_Durkin_2017_ComparisonChapter.pdf) motivates asking when each method works. These findings inform test design. They do not specify a fixed opening, number of sentences or list of alternatives.

The short parentheses tested on terminology questions are an explicit writing preference. [Research on how people judge jargon](https://www.nature.com/articles/s41562-025-02227-0) motivates checking the meaning independently of fluency. [A review of 21 studies on worked examples](https://eric.ed.gov/?id=EJ906661) found little overall benefit from simply adding instructional explanations. A longer reply earns no automatic credit.

### When the reader can guess

A reader can also solve the new problem independently. In a different setting, [Hase and colleagues](https://aclanthology.org/2020.findings-emnlp.390/) studied how an explanation can reveal the answer to a prediction task. [Poché and colleagues](https://arxiv.org/abs/2609.08585) found that an automated evaluator could often solve classification tasks directly, and that changing label names introduced its own shortcut. These are studies of predictions about models. The useful parallel for teaching is to test how much the reader could do without the reply.

To check this, the suite includes pairs with exactly the same application question and different rules. The correct results differ. Asking an unaided reader twice and accepting its luckier guess would reward chance. Identical requests share a single response within a repetition. Check whether the reader solves both members with their respective explanations. If the reader gives identical values, or supplies the other rule's answer, inspect the original reasoning before concluding where it went wrong.

## What changes when a familiar word becomes a label?

Four boxes marked 12 can contain 48 pencils. A workshop can also use 12 as a catalogue number. A useful answer identifies the job the number does here. If a table gives the permitted sizes, the reader should know which entry to check. When the same reader asks for the catalogue code alone, a paragraph on measurement earns no credit.

The **meaning** set changes the request on the same passage. It includes real limits, conventional names, familiar words with a local sense, supplied abbreviations and missing or ambiguous expansions. The reviewer checks whether a reader can act on the meaning. A separate text count checks whether certain short forms and expansions appear together when first used.

[One randomized study](https://jamanetwork.com/journals/jamanetworkopen/fullarticle/2792294) found a benefit from expanding abbreviations in clinical records. [Work on biology vocabulary](https://pubmed.ncbi.nlm.nih.gov/30707640/) found that prior exposure to a word could coexist with inaccurate self-assessment. Neither result establishes that one punctuation style is necessary. An invented or irrelevant expansion remains an error even if it looks tidy.

## Can the reader reconstruct the calculation?

The **worked** set pairs each request for reasoning with a narrow task on the same information. A calculation should show which values enter the operation and why. A derivation should connect the required effect to the new term. Some problems call for tracing a sequence of events with no equation. A related delivery request might require only a number or the exact text of a label.

The **sections** set gives the writer material that assumes some background, then asks for an introduction or a focused edit. Picture a handbook that begins with a reorder formula. Can a first-time employee work out why an order has to cover both the days before delivery and the reserve? The reference version may need the formula alone. An introduction can start with a direct answer. A novice still needs to see why each part follows before a later step relies on it.

[Research on translating situations into equations](https://people.umass.edu/~clement/pdf/Translation%20Difficulties%20in%20Learning%20Math.pdf#page=3) documents errors such as reversing a relationship. [A review of concrete and abstract representations](https://eric.ed.gov/?id=EJ1036777) discusses how a familiar case can help make symbols meaningful. These results motivate testing the connection. Counting formulas cannot tell us whether the relation is right.

The reader test changes the values and checks both outputs independently. Some problems are solvable with ordinary background knowledge, especially when common givens include the rate. Look at the empty control before interpreting a successful answer. The probes test immediate use by another model. They cannot establish long-term learning in people.

## What the release checks establish

The suite contains 502 invented requests. Of these, 138 have a new problem with two independently scored values. The writer receives only the original request and supplied background. The reviewer sees the criteria and both visible responses. The separate reader receives the response and a changed problem. Its numerical or categorical key stays local.

The pack has no user transcripts or preferred model replies. Prompts, synthetic context and evaluation conditions are public. Keep the pack away from a writer with file or browsing access. Send that writer the output of `export` in an isolated environment. Avoid treating any public test as permanently unseen.

For a release check we ran the eight smoke questions with `gpt-6.3-astra` writing and `gpt-6.2-sol` reviewing and applying, both at medium effort through ChatMock. The server confirmed each model ID. There was one generation per question. The writer received the exported tasks without additional custom instructions. The two reviewer passes used opposite presentation orders.

| Check | Result |
| --- | --- |
| The same answer on each side | All 8 tied in both orders. |
| One answer rotated from another question in the same family | The original won 7, the rotated answer won 1. Both orders agreed on all 8. |
| Changed problems with an answer | 3 of 3 fully correct |
| Changed problems with the source | 3 of 3 fully correct |
| Changed problems without help | 1 of 3 fully correct |

The exception to the rotation check involved a microphone. A definition written for a different request also made clear that an active channel could be muted at the output. The reviewer preferred it to the original, which suggested checking two controls would confirm the audience could hear the mic. Rotating a reply does not guarantee a wrong answer. Inspect exceptions before interpreting an accuracy figure.

The smoke check combined new reviews with earlier writer and application records because the inputs to those stages were unchanged. It used 8 writer calls, 32 comparison calls and 8 application calls. The provider reported 245,663 total tokens across those 48 calls, including any input the server added. One pair of application tasks had identical inputs in the empty condition and shared the same reading. These are offline benchmark costs for this setup. Other systems can have different overhead.

### A test that penalized good explanations

A tile layout has a gap between consecutive tiles. How many gaps do you subtract before finding the width of each tile? On two related questions the draft criteria required a small example. One even specified one or two tiles. Neither question required that particular demonstration. A drawing of four tiles, or an argument that every tile after the first adds one gap, can establish the same result.

Both systems gave two answers to each question. All eight responses got the reasoning right and all eight lost the answer check under the draft criteria. We revised the criteria to accept any sound argument and judged the exact same outputs again in both orders. All eight then passed all five checks. The first eight review calls used 43,249 tokens. The next eight used 43,000.

This change corrected the measurement. No writer improved during this check. We first revised ten requirements in the development and contrast sets to separate the needed inference from one possible way of showing it. The test requests and held-out criteria stayed fixed. In your own results, look for cases where the reviewer says the user requested something that only appears in a grading note.

A second error concerned a plant that grew by 1 cm one day and 2 cm the next. The user wanted to know where the curve could go next. Several growth laws fit both observations, and they predict different amounts on the third day. An early criterion also mentioned the total growth of 3 cm. A reviewer then failed all four replies for omitting that sum, even when a reply explained the ambiguity. We removed the extra requirement and checked the four replies again with identical text and visible observations. All four passed. The two rounds used 22,466 and 22,198 review tokens. Some other judgments also changed between runs, so inspect the reasons alongside the scores.

A third check concerned a tank filling at 3 litres a minute, starting at 12 litres. A calculation at six seconds gives 12.3 litres. That short interval directly explains why the gauge begins to rise without jumping. The first criterion asked for a check at four minutes, when the gauge reads 24 litres. One of four replies lost credit despite a correct earlier reading and a graph showing the complete interval. We changed the development criterion to accept any equivalent check. On the same four replies, strict passes rose from three to four and both comparisons became ties. The four reviews in each round used 23,044 and 22,947 tokens respectively. The original scores remain part of the development record.

### What the two checks can miss

During development a reply treated a whole series of smooth pulses as though the series had unit area. Each pulse had unit area. The integral over all of them depends on how many pulses there are. The reviewer flagged the mistake. The reader still answered both parts of the changed question correctly because that exercise only needed the instantaneous limit and the size of one jump.

In that diagnostic run both systems let the reader solve all six problems, and the reader also solved four of the six with no answer at all. Those six readings cover just three problems with two repetitions each. They illustrate why a high reader score by itself tells very little. The report keeps review failures, changes in reader performance and both controls visible.

### Can the reader solve the task without the answer?

In a separate check we ran one repetition of each development and contrast problem with the same reader and effort as above. The changed problem and any shared givens were identical across conditions. No writer response went to either control.

| Material | Problems | Both values correct with source | Both values correct without source | Calls | Total tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Development | 36 | 36 | 6 | 57 | 267,296 |
| Contrast | 8 | 8 | 0 | 16 | 74,164 |

The 36 development problems include 15 pairs with the same application prompt and different source rules. The reader solved both members of all 15 pairs with the source and none of the pairs without it. Identical empty inputs shared one response, which accounts for the 15 fewer calls. In the empty condition the reader got 16 of 72 development values right, left 52 blank and supplied four wrong values. It left all 16 contrast values blank.

These controls distinguish problems worth inspecting from ones a reader might solve on its own. They do not measure how much a particular answer helped. Run both controls alongside the two sets of answers you want to compare. Repeat the readings when possible. One run with one reader can miss many sources of error.

### Corrections in 1.2.1

A useful short answer can omit details needed only for a different question. When asked how late to leave home, the writer can give the right ferry, the walk and the gate deadline without mentioning the following departure. The reader needs the timetable to plan a second trip. The new exercise supplies just the departures. The answer still has to convey the boarding rule and the time needed to reach the market. In the other exercise, every reader gets the after-hours substitution for reception. They must still work out where each object goes.

Four everyday rubrics also needed boundaries. A reporter credit does not establish who wrote a draft. A location for a lock does not specify a mandatory parking place for the bicycle. Quotation marks can surround an exact message without changing it. A short notice can distinguish the limit on unused stamps from the new weekly allowance in several ways. The revised criteria accept those readings and retain the original tasks.

All 382 writer inputs and 184 checked values stay fixed. The changes affect six of the 24 everyday tasks. Treat reviews of the same answers under both versions as a check on the evaluation method. They do not measure a change to the writer.

The [National Research Council's framework](https://www.nationalacademies.org/read/10019/chapter/4) distinguishes the ability of interest, the evidence a task can elicit and the interpretation of that evidence. Here the ability of interest is applying a rule with new inputs. Requiring information that the original answer had no reason to repeat would change the task. Work on [unanswerable reading questions](https://aclanthology.org/P18-2124/) gives a second reason to inspect abstentions. Declining to guess can be the right response to insufficient evidence.

I kept the writer replies unchanged and retested the six revised tasks. For the four review tasks, two generations of each yielded eight pairs. Under the earlier notes, the replies in the two sets passed all five checks in 5 and 1 of 8 cases respectively. With the revised notes each set passed all 8. The reviewer still preferred the first set in three pairs, tied two and disagreed across orders in three.

For each of the two application tasks, I tested both generations with either set of replies, the source and no answer. With either set of replies the reader went from 0 to 4 complete solutions out of 4. The source stayed at 4. The reader without an answer stayed at 0. A departure timetable alone gives neither the boarding cutoff nor the time to cross and walk to the destination. The shared facts do not give away the full solution.

To check that the revised notes still catch errors, I made a copy of each of the eight replies in the second set. I changed one material detail per copy, such as the limit on unused stamps or the punctuation of a requested exact quotation. The reviewer preferred the intact reply in both orders in all 8 comparisons. All eight altered replies failed at least one check. This small control tests the targeted distinctions only.

These are calibration results on cases that exposed a problem. The reviewer can vary across runs. Keep the original results, distinguish the pack versions and use new tasks to evaluate a writer.

### Does the reviewer notice a different request on the same material?

For version 1.3.0 I took two requests per source on nine topics. The worked topics were printing, half-life and glaze. The meaning topics were glass, print resolution and numbered copies. The sections topics were sound levels, gears and library records. For each of the 18 requests I paired the original response with the response to the other request. Both used the same background. The `mismatch` command creates this control.

The reviewer preferred the matching response in both orders for all 18 requests. Of the matching replies, 14 passed every check in both orders. None of the mismatches did. All six mismatched sections responses were judged factually correct and all six failed to answer the question. This is an intentionally easy control for scope. It does not distinguish two plausible teaching approaches.

Three draft section rubrics prescribed too much. A gear ratio can follow from one revolution or from a minute of motion. A writer can track sheets and invitations without first making a deliberate unit error. A guide can explain why a fan stays on or off at the same temperature without discussing design objectives. The final criteria allow these routes. I repeated the comparison on the same two pairs per topic after changing the criteria. All 12 replies passed the reasoning check. One still failed correctness because two marks returned together, whereas the prose placed one return before the other. Keep checks of reasoning and correctness separate.

I used existing synthetic answers from GPT-6.3 Astra. GPT-6.2 Sol reviewed each pair in both orders at medium effort. The 36 mismatch reviews and 12 rubric checks consumed 267,443 reported tokens in total, including server overhead. These are offline reviewer costs only. The writer was not run again. The topics had already been inspected and the outcomes are calibration data.

### A reviewer can miss a misleading first sentence

Check the verdict against the statement the user actually made. A tank gains 3 litres per minute. The question “so its 3 litres?” leaves room for confusion between an amount and a rate. In one offline comparison all four replies began with an affirmative and qualified it with the correct rate. Both review orders accepted them. The calculation was right. A reader could still take the opening as confirmation of an amount. For a direct question about the rate itself, the same affirmative would be appropriate.

As a manual check, read the initial verdict as a direct response to the question, then read the reasoning. Do they agree? Check the object, unit, conditions and level of certainty. Record a disagreement with the automated grade separately and keep the original score. A search for particular opening words would flag correct answers too.

In [two experiments on wording](https://pubmed.ncbi.nlm.nih.gov/17514594/), people more often missed a distortion when answering a question than when judging a similar statement. [CREPE](https://aclanthology.org/2023.acl-long.583/) treats finding an assumption, assessing its truth and correcting it as distinct parts of answering a question. These studies motivate checking the exact claim. Neither measured the effect of a particular opening in these replies.

## Limits

Each prompt is a judgment about a plausible reader. A reviewer can mistake a stylistic preference for a factual requirement. A model reading another model can recover a missing inference unaided. Even exact scoring can be wrong if a task is ambiguous. Inspect cases where the two orders disagree, the original material fails its own application check or the reader succeeds without evidence. Correct or replace ambiguous cases before drawing conclusions.

These are checks of answer usability under stated conditions. Learning, confidence, retention and the effect of repetition need separate observations with people. The original Foothold study and the experimental task review use different protocols and retain their own results.
