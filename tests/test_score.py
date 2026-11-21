import json
import subprocess
import sys
from pathlib import Path

import pytest

SCORE = Path(__file__).resolve().parents[1] / "validation" / "score.py"


def verdict(i: str, mandate: str = "no") -> str:
    return json.dumps({"id": i, "is_report_mandate_to_congress": mandate, "recipient": "",
                       "recurring": "n/a", "publication_required": "n/a",
                       "duplicate_of_mandate_elsewhere_in_block_scope": "n/a", "reason": "r"})


def run_dir(tmp_path: Path, extra: dict[int, list[str]] | None = None) -> Path:
    sample = []
    for b in range(6):
        ids = [f"item{b}"]
        sample += [{"id": i, "kind": "flagged", "citation": "99 U.S.C. 1", "where": "text", "scope": "",
                    "scanner_recurring": False, "scanner_publication_language": False,
                    "scanner_sunset_note": False, "text": "t"} for i in ids]
        (tmp_path / f"blind{b}.json").write_text(json.dumps([{"id": i} for i in ids]))
        lines = [verdict(i) for i in ids] + (extra or {}).get(b, []) + ["STATUS: complete"]
        (tmp_path / f"final-batch{b}.jsonl").write_text("\n".join(lines) + "\n")
    (tmp_path / "sample.json").write_text(json.dumps(sample))
    return tmp_path


def score(rundir: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCORE), str(rundir), str(rundir / "out.jsonl")],
                          capture_output=True, text=True)


def test_scores_a_clean_run(tmp_path):
    result = score(run_dir(tmp_path))
    assert result.returncode == 0
    assert json.loads(result.stdout)["flagged"] == {"no": 6}


@pytest.mark.parametrize("line", [verdict("item99"), verdict("item0"), verdict("item0", "Yes")])
def test_rejects_unknown_repeated_or_invalid_verdicts(tmp_path, line):
    assert score(run_dir(tmp_path, {0: [line]})).returncode != 0
