# usc-report-mandates

This script finds provisions of the US Code that require a report to Congress or a congressional committee.

## What it does

The scanner reads one title of the US Code in the Office of the Law Revision Counsel's USLM XML. It flags each paragraph-level block of text that names a report, a congressional recipient (Congress, either chamber, a committee or congressional leadership) and a mandate such as "shall submit" or "shall transmit". It reads each section's codified text and its statutory notes, where the Code prints uncodified provisions of public laws, and skips repealed, transferred and omitted sections, quoted amendments and editorial notes.

For each flagged block, the output records three more things:

- `recurring`: the block uses a recurrence word, such as annual, each fiscal year, biennial, quarterly, periodically or thereafter.
- `publication_language`: the enclosing subsection or note mentions publishing, public availability, a website or the Federal Register. It catches publication of anything, not only of the report, so read it as a lead.
- `sunset_note`: a note on the section says the Federal Reports Elimination and Sunset Act of 1995 (Pub. L. 104-66, section 3003) ended a reporting requirement in it.

## Run it

Download a title's XML from the [Office of the Law Revision Counsel](https://uscode.house.gov/download.html) and unzip it. Then, with [uv](https://docs.astral.sh/uv/):

```bash
uv run usc-report-mandates usc42.xml --out title-42.csv --candidates title-42-candidates.jsonl
```

`--candidates` writes the blocks that name a report and Congress but carry no mandate phrase, so you can check what the scanner misses. The script uses only the Python standard library, and `uv run pytest` runs the tests.

## Title 42 results

On title 42 (The Public Health and Welfare), current through Pub. L. 119-100, the scanner reports:

| | Count |
|---|---:|
| Sections scanned (after skipping 1,809 repealed, transferred or omitted) | 6,656 |
| Flagged blocks | 2,894 |
| ...in codified text | 1,966 |
| ...in statutory notes | 928 |
| Sections with a flagged block | 1,113 |
| Sections with a block flagged as recurring | 556 |
| ...without a 1995 sunset note | 510 |

[`results/title-42.csv`](results/title-42.csv) lists every flagged block, and [`results/title-42-candidates.jsonl`](results/title-42-candidates.jsonl) lists the unflagged candidates.

## Accuracy

Six Claude Opus 5.5 agents judged a random sample of 78 title 42 blocks without seeing the scanner's flags: 54 flagged blocks and 24 unflagged candidates. [`validation/title-42-sample.jsonl`](validation/title-42-sample.jsonl) holds each block, the scanner's flags, and each judge's verdict and reason.

- The judges found 47 of the 54 flagged blocks to be real report mandates: 33 of 36 in codified text and 14 of 18 in notes.
- They found 16 of the 24 unflagged candidates to be real mandates too. In these, a duty splits across a chapeau and a paragraph, a section says "authorized and directed to report", or an editorial note paraphrases an old mandate.
- Of the 12 sampled blocks the scanner marked recurring, 8 carry a real recurring mandate and 4 carry no mandate.
- 11 of the 47 real mandates recur, and 2 of the 47 require publishing the report.

The scanner over-flags some blocks and misses others, so read the section counts as rough.

## Related data

- The Clerk of the House compiles [Reports to be Made to Congress](https://www.govinfo.gov/app/details/CDOC-119hdoc115) each session. It gives each report's legal authority and when it's due.
- Under the Access to Congressionally Mandated Reports Act (Pub. L. 117-263, division G, title LXXII, subtitle D), agencies send their reports to Congress to the Government Publishing Office, which posts them in GovInfo's [Congressionally Mandated Reports](https://www.govinfo.gov/app/collection/cmr) collection. Congress left out reports due to the Intelligence, Armed Services, Appropriations and foreign affairs committees, and let a committee chair withhold any report their committee receives.

## License

MIT
