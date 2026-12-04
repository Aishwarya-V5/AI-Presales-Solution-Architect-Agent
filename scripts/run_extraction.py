"""Run requirements extraction on a text file and print the result.

Usage (repo root, venv active):
    python scripts/run_extraction.py
    python scripts/run_extraction.py data/samples/synthetic/rfp_abc_enterprises.txt

Only files under data/samples/synthetic/ are accepted: the Gemini key in use is unpaid, and Google
may use unpaid-tier content to improve its products (ADR 0003 amendment).
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from presales.core.config import get_settings
from presales.core.llm import LLMError
from presales.core.llm_factory import build_llm_client
from presales.core.logging import configure_logging
from presales.extraction.backup import ExtractionError, extract_backup_requirements
from presales.gaps.engine import generate_questions, to_markdown

SYNTHETIC_DIR = Path("data/samples/synthetic").resolve()
DEFAULT_FILE = SYNTHETIC_DIR / "rfp_abc_enterprises.txt"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("file", nargs="?", type=Path, default=DEFAULT_FILE)
    parser.add_argument("--allow-non-synthetic", action="store_true")
    parser.add_argument("--evidence", action="store_true", help="print each quote and location")
    parser.add_argument("--markdown", type=Path, help="also write the questions to this .md file")
    args = parser.parse_args()

    path = args.file.resolve()
    if not args.allow_non_synthetic and SYNTHETIC_DIR not in path.parents:
        print(
            "Refusing: only files in data/samples/synthetic/ may be sent to the unpaid Gemini key."
        )
        return 2

    settings = get_settings()
    configure_logging(settings.log_level, settings.log_json)
    try:
        llm = build_llm_client(settings)
        result = extract_backup_requirements(
            path.read_text(encoding="utf-8"), llm, document_name=path.name
        )
    except (LLMError, ExtractionError) as exc:
        print(f"Extraction failed: {exc}")
        return 1

    req = result.requirements
    print(f"\nAttempts: {result.attempts}   Flagged: {len(result.flagged)}")
    print(f"\n{'field':28} {'status':18} {'value':>10} {'unit':8} conf")
    for name, f in req.extracted_fields().items():
        print(f"{name:28} {f.status.value:18} {f.value!s:>10} {f.unit or '':8} {f.confidence:.2f}")
    for i, w in enumerate(req.workloads):
        print(f"workload[{i}] {w.type.value}: count={w.count.value} data_tb={w.data_tb.value}")
    for i, d in enumerate(req.datasets):
        print(f"dataset[{i}] {d.type.value}: servers={d.servers.value} data_tb={d.data_tb.value}")
    for flag in result.flagged:
        print(f"FLAG {flag}")
    print(f"\nStill missing ({len(req.missing_fields())}): {', '.join(req.missing_fields())}")
    questions = generate_questions(req)
    if args.evidence:
        print("\nEvidence:")
        for name, f in req.extracted_fields().items():
            for e in f.evidence:
                print(f'  {name} [{f.status.value}] {e.location}: "{e.quote}"')
    print(f"\nClarification questions ({len(questions)}):")
    for i, q in enumerate(questions, 1):
        print(f"{i:2}. [{q.priority.value}] {q.text}")
    if args.markdown:
        args.markdown.write_text(to_markdown(questions, customer=path.stem), encoding="utf-8")
        print(f"\nWrote {args.markdown}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
