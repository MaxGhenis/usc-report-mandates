"""Join judges' verdicts to the sample and print accuracy counts.

Usage:
    python validation/score.py RUNDIR validation/title-42-sample.jsonl [PREFIX]

RUNDIR holds sample.json from sample.py and PREFIX{0..5}.jsonl (default
final-batch), one verdict per line, each file ending with "STATUS: complete".
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

JUDGE_KEYS = ["is_report_mandate_to_congress", "recipient", "recurring", "publication_required",
              "duplicate_of_mandate_elsewhere_in_block_scope", "text_form", "disputed", "dispute", "reason"]


def load_verdicts(rundir: Path, prefix: str) -> dict[str, dict]:
    verdicts: dict[str, dict] = {}
    for path in sorted(rundir.glob(f"{prefix}*.jsonl")):
        lines = [ln for ln in path.read_text().splitlines() if ln.strip()]
        if not lines or lines[-1].strip() != "STATUS: complete":
            raise SystemExit(f"{path} is not complete")
        for ln in lines[:-1]:
            v = json.loads(ln)
            verdicts[v["id"]] = v
    return verdicts


def main() -> None:
    rundir, out = Path(sys.argv[1]), Path(sys.argv[2])
    prefix = sys.argv[3] if len(sys.argv) > 3 else "final-batch"
    sample = json.loads((rundir / "sample.json").read_text())
    verdicts = load_verdicts(rundir, prefix)
    missing = [x["id"] for x in sample if x["id"] not in verdicts]
    if missing:
        raise SystemExit(f"no verdict for {missing}")

    rows = []
    for x in sample:
        v = verdicts[x["id"]]
        rows.append({k: x[k] for k in ("id", "kind", "citation", "where", "scope", "scanner_recurring",
                                       "scanner_publication_language", "scanner_sunset_note", "text")}
                    | {"judge_" + k: v.get(k) for k in JUDGE_KEYS})
    out.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))

    def verdict(r: dict) -> str:
        return r["judge_is_report_mandate_to_congress"]

    flagged = [r for r in rows if r["kind"] == "flagged"]
    cands = [r for r in rows if r["kind"] == "candidate"]
    real = [r for r in flagged if verdict(r) == "yes"]
    summary = {
        "flagged": dict(Counter(verdict(r) for r in flagged)),
        "flagged_text": dict(Counter(verdict(r) for r in flagged if r["where"] == "text")),
        "flagged_note": dict(Counter(verdict(r) for r in flagged if r["where"] == "note")),
        "candidates": dict(Counter(verdict(r) for r in cands)),
        "candidates_by_where": dict(Counter((r["where"], verdict(r)) for r in cands)),
        "scanner_recurring_flagged": dict(Counter(
            (verdict(r), r["judge_recurring"]) for r in flagged if r["scanner_recurring"])),
        "real_by_judge_recurring_and_scanner_recurring": dict(Counter(
            (r["judge_recurring"], r["scanner_recurring"]) for r in real)),
        "real_by_publication_required_and_scanner_language": dict(Counter(
            (r["judge_publication_required"], r["scanner_publication_language"]) for r in real)),
        "real_duplicates": dict(Counter(r["judge_duplicate_of_mandate_elsewhere_in_block_scope"] for r in real)),
        "by_kind_where_text_form_verdict": dict(Counter(
            (r["kind"], r["where"], r["judge_text_form"], verdict(r)) for r in rows)),
        "disputed": dict(Counter((r["kind"], bool(r["judge_disputed"])) for r in rows)),
    }
    print(json.dumps({k: {str(kk): vv for kk, vv in v.items()} for k, v in summary.items()}, indent=1))


if __name__ == "__main__":
    main()
