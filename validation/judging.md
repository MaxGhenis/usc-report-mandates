# How judges checked the title 42 sample

`sample.py`, at commit 70dffbb, drew 78 blocks with seed 20261120 and split them into six batches of 13. Each judge read one batch as plain text: for each block, its citation, whether it sits in codified text or a statutory note, its full text, and up to 20,000 characters of its subsection or note. That commit kept each context's first 20,000 characters, so for one long note (42 U.S.C. 1437f, item30) the context left out the block itself. Judges never saw the scanner's flags.

Each block went through three steps, each run by a separate Claude Opus 5.5 subagent:

1. A first judge answered the questions below.
2. A second judge answered the same questions without seeing the first judge's answers. Its instructions added the `text_form` question, and they settled three cases the first instructions left open: a statutory note that summarizes an old provision counts as a mandate; a deadline or trigger keyed to another block's report doesn't; a note saying Congress repealed a reporting provision doesn't.
3. An adjudicator compared the two judges on the mandate, recurrence and publication answers. It copied the second judge's answers where they matched and reread the block to rule where they didn't. The judges differed on 2 of the 78 blocks.

`score.py` joins the final answers to the sample and prints the counts in the README. Given the current candidates file, it leaves out sampled candidates that the scanner no longer lists because they sit inside a flagged block.

## Questions

- `is_report_mandate_to_congress` (yes, no or unclear): does the block itself require an officer, agency, entity or the President to submit, transmit or make a report to Congress, either House, a congressional committee or congressional leadership (the Speaker, the President pro tempore or the President of the Senate)? A paragraph that completes a chapeau's "shall" counts. A report only to the Secretary, a State or the President doesn't count, and neither does a definition, a finding, a list of a report's contents when another block imposes the duty, a mention of Congress without a report, an appropriation, or a reference to a report Congress already received.
- `recipient`: the recipient as written.
- `recurring` (yes, no or n/a): does the report recur, per the block or the clause that governs it?
- `publication_required` (yes, no or n/a): does the block or its context require that report, or its contents or findings, to be published, posted online, printed in the Federal Register or made available to the public? Publication of some other document doesn't count.
- `duplicate_of_mandate_elsewhere_in_block_scope` (yes, no or n/a): does the block only restate, time or detail a mandate that another block in its context imposes?
- `text_form` (second judge and adjudicator only): `statute` for statutory language, codified or quoted in a note, or `codifier_summary` for the Code's own past-tense description of a provision.
- `reason`: one sentence quoting the deciding words.

The instructions told judges to read strictly and literally and to use "unclear" sparingly. In the sample file, `judge_disputed` and `judge_dispute` record the adjudicator's rulings.
