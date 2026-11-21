"""Join judges' verdicts to the sample and print accuracy counts.

Usage:
    python validation/score.py RUNDIR OUT.jsonl [--prefix final-batch]
        [--candidates results/title-42-candidates.jsonl]

RUNDIR holds sample.json and blind{0..5}.json from sample.py, and
PREFIX{0..5}.jsonl: one verdict per item of the matching blind file, each file
ending with "STATUS: complete". With --candidates, a sampled candidate counts
only if the scanner still lists it there; the rest sit inside a flagged block.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

N_BATCHES = 6
JUDGE_KEYS = ["is_report_mandate_to_congress", "recipient", "recurring", "publication_required",
              "duplicate_of_mandate_elsewhere_in_block_scope", "text_form", "disputed", "dispute", "reason"]
REQUIRED = ["id", "is_report_mandate_to_congress", "recipient", "recurring", "publication_required",
            "duplicate_of_mandate_elsewhere_in_block_scope", "reason"]
ALLOWED = {
    "is_report_mandate_to_congress": {"yes", "no", "unclear"},
    "recurring": {"yes", "no", "unclear", "n/a"},
    "publication_required": {"yes", "no", "unclear", "n/a"},
    "duplicate_of_mandate_elsewhere_in_block_scope": {"yes", "no", "unclear", "n/a"},
}


def load_verdicts(rundir: Path, prefix: str) -> dict[str, dict]:
    """Read exactly one verdict per blind item, and fail on anything else."""
    verdicts: dict[str, dict] = {}
    for b in range(N_BATCHES):
        expected = {x["id"] for x in json.loads((rundir / f"blind{b}.json").read_text())}
        path = rundir / f"{prefix}{b}.jsonl"
        lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
        if not lines or lines[-1].strip() != "STATUS: complete":
            raise SystemExit(f"{path} is not complete")
        seen: set[str] = set()
        for ln in lines[:-1]:
            v = json.loads(ln)
            missing = [k for k in REQUIRED if k not in v]
            bad = {k: v[k] for k, ok in ALLOWED.items() if k in v and v[k] not in ok}
            if missing or bad:
                raise SystemExit(f"{path}: {v.get('id')} missing {missing} or invalid {bad}")
            if v["id"] not in expected or v["id"] in seen:
                raise SystemExit(f"{path}: unexpected or repeated id {v['id']}")
            seen.add(v["id"])
            verdicts[v["id"]] = v
        if seen != expected:
            raise SystemExit(f"{path}: no verdict for {sorted(expected - seen)}")
    return verdicts


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("rundir")
    parser.add_argument("out")
    parser.add_argument("--prefix", default="final-batch")
    parser.add_argument("--candidates", help="the scanner's current candidates file")
    args = parser.parse_args()
    rundir, out = Path(args.rundir), Path(args.out)

    sample = json.loads((rundir / "sample.json").read_text())
    verdicts = load_verdicts(rundir, args.prefix)
    listed = None
    if args.candidates:
        listed = {(c["citation"], c["where"], c["text"])
                  for c in map(json.loads, Path(args.candidates).read_text().splitlines())}

    rows = []
    for x in sample:
        v = verdicts[x["id"]]
        row = {k: x[k] for k in ("id", "kind", "citation", "where", "scope", "scanner_recurring",
                                 "scanner_publication_language", "scanner_sunset_note", "text")}
        if x["kind"] == "candidate" and listed is not None:
            row["still_a_candidate"] = (x["citation"], x["where"], x["text"]) in listed
        rows.append(row | {"judge_" + k: v.get(k) for k in JUDGE_KEYS})
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))

    def verdict(r: dict) -> str:
        return r["judge_is_report_mandate_to_congress"]

    flagged = [r for r in rows if r["kind"] == "flagged"]
    cands = [r for r in rows if r["kind"] == "candidate" and r.get("still_a_candidate", True)]
    real = [r for r in flagged if verdict(r) == "yes"]
    summary = {
        "flagged": Counter(verdict(r) for r in flagged),
        "flagged_text": Counter(verdict(r) for r in flagged if r["where"] == "text"),
        "flagged_note": Counter(verdict(r) for r in flagged if r["where"] == "note"),
        "candidates_counted": Counter(verdict(r) for r in cands),
        "candidates_left_out_as_inside_a_flagged_block": [
            r["id"] for r in rows if r.get("still_a_candidate") is False],
        "candidates_by_text_form_verdict_recurring": Counter(
            (r["judge_text_form"], verdict(r), r["judge_recurring"]) for r in cands),
        "scanner_recurring_flagged": Counter(
            (verdict(r), r["judge_recurring"]) for r in flagged if r["scanner_recurring"]),
        "real_by_judge_recurring_and_scanner_recurring": Counter(
            (r["judge_recurring"], r["scanner_recurring"]) for r in real),
        "real_by_publication_required_and_scanner_language": Counter(
            (r["judge_publication_required"], r["scanner_publication_language"]) for r in real),
        "real_duplicates": Counter(r["judge_duplicate_of_mandate_elsewhere_in_block_scope"] for r in real),
        "disputed": Counter((r["kind"], bool(r["judge_disputed"])) for r in rows),
    }
    print(json.dumps({k: {str(kk): vv for kk, vv in v.items()} if isinstance(v, Counter) else v
                      for k, v in summary.items()}, indent=1))


if __name__ == "__main__":
    main()
