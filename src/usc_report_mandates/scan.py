"""Find provisions in a US Code title that require a report to Congress or its committees.

The scanner reads one title of the US Code in the Office of the Law Revision
Counsel's USLM XML and looks at each block of text: chapeaus, content,
continuations and note paragraphs. It flags a block when the block names a
report, a recipient (Congress, a committee, the Speaker of the House or the
President pro tempore) and a mandate ("shall submit", "shall transmit", "shall
report", and similar). When flagged blocks nest, it keeps only the innermost
one, and it leaves out candidates that sit inside a kept flagged block.

It reads two kinds of text separately:

- "text": the section's own codified text;
- "note": statutory notes, where the Code prints uncodified provisions of
  public laws under the section they relate to.

It skips repealed, transferred and omitted sections, quoted amendments, and
editorial notes such as amendment histories.

For each flagged block it also records:

- recurring: the block uses a recurrence word (annual, each fiscal year,
  biennial, quarterly, periodically, thereafter, and so on);
- publication_language: the enclosing subsection or note mentions publishing,
  public availability, a website or the Federal Register. This catches
  publication of anything, not only of the report, so treat it as a lead;
- sunset_note: the section carries a note that section 3003 of the Federal
  Reports Elimination and Sunset Act of 1995 (Pub. L. 104-66) ended a
  reporting requirement in it.

Usage:
    python -m usc_report_mandates.scan usc42.xml --out results/title-42.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
import xml.etree.ElementTree as ET
from collections.abc import Iterator
from dataclasses import asdict, dataclass

NS = "{http://xml.house.gov/schemas/uslm/1.0}"
BLOCK_TAGS = {NS + t for t in ("chapeau", "content", "continuation", "p")}
SKIP_TAGS = {NS + "notes", NS + "sourceCredit"}
QUOTED = NS + "quotedContent"
SKIPPED_NOTE_TOPICS = {"execDoc", "executiveOrder", "reorganizationPlan"}

# Phrases that name Congress without making it a report's recipient.
NOISE = re.compile(
    r"Library of Congress|Acts? of Congress|sense of (?:the )?Congress|"
    r"Members? of Congress|intent of (?:the )?Congress|"
    r"Congress (?:further )?(?:finds|declares|recognizes|intends)|"
    r"Congressional Research Service|Congressional Budget Office|"
    r"Congressional Medal|Congress of the United States assembled"
)
RECIPIENT = re.compile(
    r"\bCongress\b|\bCommittees? on [A-Z]|\bcommittees? of (?:the )?Congress\b|"
    r"\bcongressional (?:defense |intelligence |oversight )?committees?\b|"
    r"\bcommittees? of jurisdiction\b|\bSpeaker of the House\b|"
    r"\bPresident pro tempore\b|\bCommittees? on Appropriations\b|"
    r"\bappropriate committees\b"
)
MANDATE = re.compile(
    r"\bshall\b[^.;]{0,400}?\b(?:submit|transmit|report|provide|furnish|present|"
    r"deliver|send|prepare and submit|make)\b|"
    r"\b(?:submit|transmit)s?\b[^.;]{0,40}\bannually\b|"
    r"\bshall be (?:submitted|transmitted|provided|furnished|reported)\b|"
    r"\bis (?:required|directed) to (?:submit|transmit|report)\b"
)
REPORT = re.compile(r"\breports?\b", re.I)
RECURRING = re.compile(
    r"\bannual(?:ly)?\b|\beach (?:fiscal |calendar )?year\b|"
    r"\bevery (?:year|other year|(?:two|three|four|five|six|ten|2|3|4|5|6|10) years)\b|"
    r"\bbiennial(?:ly)?\b|\btriennial(?:ly)?\b|\bquarterly\b|\bsemi-?annual(?:ly)?\b|"
    r"\bmonthly\b|\bperiodic(?:ally)?\b|\bthereafter\b|\beach (?:quarter|month)\b|"
    r"\bat least once (?:a|each|every) year\b",
    re.I,
)
PUBLICATION = re.compile(
    r"available to the public|publicly available|make (?:public|available)|"
    r"made (?:public|available)|publish|Internet|[Ww]eb ?site|Federal Register|"
    r"public (?:inspection|disclosure|dissemination)|disseminate|post(?:ed)? (?:on|to)\b"
)
SUNSET = re.compile(r"3003 of Pub\. L\. 104[–-]66")


@dataclass
class Hit:
    citation: str
    section: str
    where: str
    scope: str
    recurring: bool
    publication_language: bool
    sunset_note: bool
    text: str


def text_of(el: ET.Element, skip_quoted: bool) -> str:
    """Return the element's text with whitespace collapsed, leaving out notes."""
    parts: list[str] = []

    def walk(e: ET.Element) -> None:
        if e.tag in SKIP_TAGS or (skip_quoted and e.tag == QUOTED):
            return
        if e.text:
            parts.append(e.text)
        for child in e:
            walk(child)
            if child.tail:
                parts.append(child.tail)

    walk(el)
    return re.sub(r"\s+", " ", "".join(parts)).strip()


def blocks(el: ET.Element, skip_quoted: bool) -> Iterator[tuple[ET.Element, ET.Element | None]]:
    """Yield (block, enclosing subsection) for each text block under el."""

    def walk(e: ET.Element, scope: ET.Element | None) -> Iterator[tuple[ET.Element, ET.Element | None]]:
        if e.tag in SKIP_TAGS or (skip_quoted and e.tag == QUOTED):
            return
        if e.tag == NS + "subsection" and scope is None:
            scope = e
        if e.tag in BLOCK_TAGS:
            yield e, scope
        for child in e:
            yield from walk(child, scope)

    yield from walk(el, None)


def sections(root: ET.Element) -> Iterator[ET.Element]:
    """Yield US Code sections, skipping any inside quoted amendment text."""

    def walk(e: ET.Element) -> Iterator[ET.Element]:
        if e.tag == QUOTED:
            return
        if e.tag == NS + "section" and (e.get("identifier") or "").startswith("/us/usc/"):
            yield e
            return
        for child in e:
            yield from walk(child)

    yield from walk(root)


def is_mandate(block_text: str) -> bool:
    """True when a block names a report, a congressional recipient and a mandate."""
    text = NOISE.sub(" ", block_text)
    return bool(REPORT.search(text) and RECIPIENT.search(text) and MANDATE.search(text))


def is_candidate(block_text: str) -> bool:
    """True when a block names a report and Congress, mandate or not (for recall checks)."""
    text = NOISE.sub(" ", block_text)
    return bool(REPORT.search(text) and RECIPIENT.search(text))


def citation(identifier: str) -> str:
    """Turn /us/usc/t42/s1395b-6 into 42 U.S.C. 1395b-6."""
    m = re.match(r"/us/usc/t(\w+)/s(.+)$", identifier)
    return f"{m.group(1)} U.S.C. {m.group(2)}" if m else identifier


def statutory_notes(section: ET.Element) -> tuple[list[tuple[ET.Element, str]], bool]:
    """Return the section's statutory notes (with headings) and whether it has a sunset note."""
    notes_el = section.find(NS + "notes")
    found: list[tuple[ET.Element, str]] = []
    sunset = False
    if notes_el is None:
        return found, sunset
    in_statutory = False
    for note in notes_el.findall(NS + "note"):
        topic = note.get("topic") or ""
        if note.get("role") == "crossHeading":
            in_statutory = topic == "statutoryNotes"
            continue
        if SUNSET.search(text_of(note, False)):
            sunset = True
        if not in_statutory or topic in SKIPPED_NOTE_TOPICS:
            continue
        heading_el = note.find(NS + "heading")
        heading = text_of(heading_el, False) if heading_el is not None else ""
        if heading.lower().startswith("termination of reporting"):
            continue
        found.append((note, heading))
    return found, sunset


def innermost(found: list[tuple[ET.Element, object]]) -> list[tuple[ET.Element, object]]:
    """Keep only blocks that contain no other found block, so nested blocks count once."""
    ids = {id(block) for block, _ in found}
    return [(block, item) for block, item in found
            if not any(id(d) in ids for d in block.iter() if d is not block)]


def outside(maybe: list[tuple[ET.Element, object]], kept: list[tuple[ET.Element, object]]) -> list:
    """Return the candidate items whose blocks don't sit inside a kept flagged block."""
    inside = {id(d) for block, _ in kept for d in block.iter()}
    return [item for block, item in maybe if id(block) not in inside]


def keep(hits: list, candidates: list, found: list, maybe: list) -> None:
    """Add one group's innermost hits, and its candidates outside them, to the running lists."""
    kept = innermost(found)
    hits.extend(item for _, item in kept)
    candidates.extend(outside(innermost(maybe), kept))


def scan(root: ET.Element) -> tuple[list[Hit], list[dict], dict]:
    """Scan a parsed USLM title. Returns hits, recall candidates and section counts."""
    hits: list[Hit] = []
    candidates: list[dict] = []
    counts = {"sections_scanned": 0, "sections_skipped_inactive": 0}
    for sec in sections(root):
        ident = sec.get("identifier") or ""
        if sec.get("status"):
            counts["sections_skipped_inactive"] += 1
            continue
        counts["sections_scanned"] += 1
        cite = citation(ident)
        notes, sunset = statutory_notes(sec)
        section_text = text_of(sec, True)

        found, maybe = [], []
        for block, scope in blocks(sec, True):
            block_text = text_of(block, True)
            if is_mandate(block_text):
                scope_text = text_of(scope, True) if scope is not None else section_text
                scope_id = scope.get("identifier") if scope is not None else ident
                found.append((block, Hit(
                    citation=cite, section=ident, where="text", scope=scope_id or ident,
                    recurring=bool(RECURRING.search(block_text)),
                    publication_language=bool(PUBLICATION.search(scope_text)),
                    sunset_note=sunset, text=block_text,
                )))
            elif is_candidate(block_text):
                maybe.append((block, {"citation": cite, "where": "text", "text": block_text}))
        keep(hits, candidates, found, maybe)

        for note, heading in notes:
            note_text = text_of(note, False)
            found, maybe = [], []
            for block, _ in blocks(note, False):
                block_text = text_of(block, False)
                if is_mandate(block_text):
                    found.append((block, Hit(
                        citation=cite, section=ident, where="note", scope="note: " + heading,
                        recurring=bool(RECURRING.search(block_text)),
                        publication_language=bool(PUBLICATION.search(note_text)),
                        sunset_note=sunset, text=block_text,
                    )))
                elif is_candidate(block_text):
                    maybe.append((block, {"citation": cite, "where": "note", "text": block_text}))
            keep(hits, candidates, found, maybe)
    return hits, candidates, counts


def summarize(hits: list[Hit], counts: dict) -> dict:
    recurring = [h for h in hits if h.recurring]
    return {
        **counts,
        "blocks_flagged": len(hits),
        "blocks_flagged_in_text": sum(1 for h in hits if h.where == "text"),
        "blocks_flagged_in_notes": sum(1 for h in hits if h.where == "note"),
        "sections_with_a_flag": len({h.section for h in hits}),
        "sections_with_a_recurring_flag": len({h.section for h in recurring}),
        "sections_with_a_recurring_flag_and_no_sunset_note": len(
            {h.section for h in recurring if not h.sunset_note}
        ),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("xml", help="a USLM title file, such as usc42.xml")
    parser.add_argument("--out", required=True, help="CSV file for flagged blocks")
    parser.add_argument("--candidates", help="optional JSONL file for unflagged blocks that name a report and Congress")
    args = parser.parse_args(argv)

    root = ET.parse(args.xml).getroot()
    hits, candidates, counts = scan(root)
    with open(args.out, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(Hit.__dataclass_fields__))
        writer.writeheader()
        for hit in hits:
            writer.writerow(asdict(hit))
    if args.candidates:
        with open(args.candidates, "w") as f:
            for c in candidates:
                f.write(json.dumps(c) + "\n")
    json.dump(summarize(hits, counts), sys.stdout, indent=2)
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
