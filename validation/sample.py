"""Draw the validation sample for one title and write blind files for judges.

Usage:
    python validation/sample.py usc42.xml OUTDIR [--seed 20261120]

Writes OUTDIR/sample.json (each item with the scanner's flags) and
OUTDIR/blind{0..5}.json (the same items without flags, for judges). Each item
carries the block's full text and up to 20,000 characters of the enclosing
subsection or note, centered on the block. For unflagged candidates, which carry
no scope, the context is the smallest subsection or note in the section that
contains the block.

The title 42 sample in validation/ was drawn at commit 70dffbb, which kept each
context's first 20,000 characters and still listed candidates that sit inside a
flagged block. Check out that commit to reproduce it exactly.
"""

from __future__ import annotations

import argparse
import json
import random
import xml.etree.ElementTree as ET
from pathlib import Path

from usc_report_mandates.scan import NS, Hit, scan, sections, statutory_notes, text_of

N_TEXT, N_NOTE, N_CANDIDATES, N_BATCHES = 36, 18, 24, 6
CONTEXT_CHARS = 20_000


def context_index(root: ET.Element) -> tuple[dict[str, str], dict[tuple[str, str], str]]:
    """Map subsection identifiers and (section, note heading) pairs to their text."""
    subsections: dict[str, str] = {}
    notes: dict[tuple[str, str], str] = {}
    for sec in sections(root):
        ident = sec.get("identifier") or ""
        subsections[ident] = text_of(sec, True)
        for sub in sec.iter(NS + "subsection"):
            if sub.get("identifier"):
                subsections.setdefault(sub.get("identifier"), text_of(sub, True))
        for note, heading in statutory_notes(sec)[0]:
            notes[(ident, "note: " + heading)] = text_of(note, False)
    return subsections, notes


def window(context: str, text: str) -> str:
    """Cut the context to CONTEXT_CHARS characters centered on the block."""
    if len(context) <= CONTEXT_CHARS:
        return context
    start = max(0, min(context.find(text) - CONTEXT_CHARS // 2, len(context) - CONTEXT_CHARS))
    return context[start:start + CONTEXT_CHARS]


def candidate_context(c: dict, subsections: dict[str, str], notes: dict[tuple[str, str], str]) -> str:
    """Return the smallest subsection or note in the candidate's section that contains its text."""
    title, _, num = c["citation"].partition(" U.S.C. ")
    ident = f"/us/usc/t{title}/s{num}"
    if c["where"] == "note":
        pool = [t for (sec, _), t in notes.items() if sec == ident]
    else:
        pool = [t for k, t in subsections.items() if k == ident or k.startswith(ident + "/")]
    containing = [t for t in pool if c["text"] in t]
    return min(containing, key=len) if containing else ""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("xml")
    parser.add_argument("outdir")
    parser.add_argument("--seed", type=int, default=20261120)
    args = parser.parse_args()

    root = ET.parse(args.xml).getroot()
    hits, candidates, _ = scan(root)
    subsections, notes = context_index(root)
    rng = random.Random(args.seed)

    def hit_item(h: Hit) -> dict:
        ctx = notes.get((h.section, h.scope), "") if h.where == "note" else subsections.get(h.scope, "")
        return {"kind": "flagged", "citation": h.citation, "where": h.where, "scope": h.scope,
                "scanner_recurring": h.recurring, "scanner_publication_language": h.publication_language,
                "scanner_sunset_note": h.sunset_note, "text": h.text, "context": window(ctx, h.text)}

    items = [hit_item(h) for h in rng.sample([h for h in hits if h.where == "text"], N_TEXT)]
    items += [hit_item(h) for h in rng.sample([h for h in hits if h.where == "note"], N_NOTE)]
    items += [{"kind": "candidate", "citation": c["citation"], "where": c["where"], "scope": "",
               "scanner_recurring": None, "scanner_publication_language": None,
               "scanner_sunset_note": None, "text": c["text"],
               "context": window(candidate_context(c, subsections, notes), c["text"])}
              for c in rng.sample(candidates, N_CANDIDATES)]
    rng.shuffle(items)
    for i, item in enumerate(items):
        item["id"] = f"item{i:02d}"

    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "sample.json").write_text(json.dumps(items, indent=1, ensure_ascii=False))
    for b in range(N_BATCHES):
        blind = [{"id": x["id"], "citation": x["citation"], "where": x["where"],
                  "block_text": x["text"], "surrounding_text": x["context"]} for x in items[b::N_BATCHES]]
        (out / f"blind{b}.json").write_text(json.dumps(blind, indent=1, ensure_ascii=False))
    print(f"{len(items)} items in {N_BATCHES} batches -> {out}")


if __name__ == "__main__":
    main()
