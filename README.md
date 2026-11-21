# usc-report-mandates

This scanner finds provisions of the US Code that require a report to Congress or a congressional committee.

## What it does

The scanner reads one title of the US Code in the Office of the Law Revision Counsel's USLM XML and checks each block of text, such as a chapeau or a paragraph. It flags a block that names a report, a mandate such as "shall submit" or "shall transmit", and a recipient: Congress, a committee, the Speaker of the House or the President pro tempore. It reads each section's codified text and its statutory notes, where the Code prints uncodified provisions of public laws. It skips repealed, transferred and omitted sections, quoted amendments and editorial notes. When flagged blocks nest, the scanner keeps the innermost one and drops the rest of the outer block, including any recurrence word or second requirement in it. Where the Code quotes a whole provision in a note and no paragraph inside it names all three, the scanner flags the whole quotation as one block.

The output CSV lists one flagged block per row: its citation, the section's USLM identifier, `where` it sits (`text` or `note`), its `scope` (the identifier of its subsection, or of the whole section if it has none, or `note: ` and the note's heading), its `text`, and three flags:

- `recurring`: the block uses a recurrence word, such as annual, each fiscal year, biennial, quarterly, periodically or thereafter.
- `publication_language`: the block's subsection (or whole section, if it has none) or note mentions publishing, public availability, a website or the Federal Register. It catches publication of anything, not only of the report, so read it as a lead.
- `sunset_note`: a note on the section says Congress ended a reporting requirement in it through the Federal Reports Elimination and Sunset Act of 1995 (Pub. L. 104-66, section 3003). That requirement may sit elsewhere in the section.

## Run it

Download a title's XML from the [Office of the Law Revision Counsel](https://uscode.house.gov/download.html) and unzip it. Then, with [uv](https://docs.astral.sh/uv/):

```bash
uv run usc-report-mandates usc42.xml --out title-42.csv --candidates title-42-candidates.jsonl
```

The scanner prints its summary counts as JSON. The `--candidates` file lists blocks that name a report and a recipient but carry no mandate phrase and sit outside any flagged block, so you can check what the scanner misses. The scanner needs only the Python standard library, and `uv run pytest` runs its tests.

## Title 42 results

On title 42 (The Public Health and Welfare), current through Pub. L. 119-100, the scanner reports:

| | Count |
|---|---:|
| Sections scanned (after skipping 1,809 repealed, transferred or omitted) | 6,656 |
| Flagged blocks | 1,831 |
| ...in codified text | 1,268 |
| ...in statutory notes | 563 |
| ...marked recurring | 647 |
| Sections with a flagged block | 1,123 |
| Sections with a block flagged as recurring | 546 |
| ...without a 1995 sunset note | 485 |

[`results/title-42.csv`](results/title-42.csv) lists every flagged block, and [`results/title-42-candidates.jsonl`](results/title-42-candidates.jsonl) lists the unflagged candidates.

## Accuracy

Claude Opus 5.5 subagents judged a random sample of 78 title 42 blocks without seeing the scanner's flags: 36 flagged blocks in codified text, 18 flagged blocks in statutory notes and 24 unflagged candidates. Two judges read each block in full, along with up to 20,000 characters of its subsection or note, and a third ruled on the 2 blocks where they differed. [`validation/sample.py`](validation/sample.py) draws the sample, [`validation/score.py`](validation/score.py) tallies it, and [`validation/title-42-sample.jsonl`](validation/title-42-sample.jsonl) holds each block, the scanner's flags, and the final verdict and reason. [`validation/judging.md`](validation/judging.md) gives the judges' instructions.

- The judges confirmed a report mandate in 49 of the 54 flagged blocks: 32 of 36 in codified text and 17 of 18 in notes. Each of the other 5 ties an end date, a hearing, a notice or a publication duty to a report instead of requiring one. In one, for example, a board ends 30 days after the report is submitted.
- They also found a mandate in 19 of the 23 sampled candidates that the scanner still lists. In 16, a statutory note summarizes an old provision instead of quoting it, such as "directed Comptroller General to study and report to Congress". All but one of those 16 reports were one-time. In the other 3, the "shall" sits in a chapeau and the report in a paragraph below it. The sample came from commit 70dffbb, whose candidates file also listed 13 blocks inside flagged notes; one of them fell in the sample, and these counts leave it out.
- All 17 sampled blocks that the scanner marked recurring carry a recurring mandate. Of the 19 recurring mandates the judges found in flagged blocks, the scanner missed 2: one due "each January" and one due after each five-year review.
- The judges found a duty to publish the report in 3 of the 49 mandates. `publication_language` flags all 3, along with 11 mandates that carry no such duty.

The judges didn't check whether each mandate still applies. One sampled report, for example, was due "for each fiscal year ending before October 1, 1979". With that and the scanner's misses, read the counts as rough.

## Related data

- At the start of each session, the Clerk of the House lists the reports that officers and departments owe Congress in [Reports to be Made to Congress](https://www.govinfo.gov/app/details/CDOC-119hdoc115). The list cites the law behind each report and says when the report is due.
- Under the Access to Congressionally Mandated Reports Act (Pub. L. 117-263, division G, title LXXII, subtitle D), agencies also send most reports they owe Congress to the Government Publishing Office, which posts them in GovInfo's [Congressionally Mandated Reports](https://www.govinfo.gov/app/collection/cmr) collection. The act leaves out reports by inspectors general and reports owed to the Intelligence, Armed Services, Appropriations and foreign affairs committees. It also lets the chair of a committee or subcommittee withhold a report that a law sends to that committee.

## License

MIT
