"""
Quick runner: batch-extract consolidated financial statements from upload_docs/*.pdf

Usage (from service-backend/src/):
    python run_batch.py
"""

import sys
import threading
import time
from pathlib import Path

# Ensure project root is on sys.path
sys.path.insert(0, str(Path(__file__).parent))

from agents.batch_extractor import BatchResult, TaskState, extract_batch, print_batch_summary

UPLOAD_DIR = Path(__file__).parent.parent.parent / "upload_docs"

_AGENT_NAMES = {"DispatcherAgent", "ExtractionWorker-1", "ExtractionWorker-2", "ExtractionWorker-3"}


def _monitor() -> None:
    """Print active agent threads every 2 seconds until all are done."""
    while True:
        active = [t.name for t in threading.enumerate() if t.name in _AGENT_NAMES]
        if not active:
            break
        print(f"  [MONITOR] Active agents: {active}")
        time.sleep(2)


def main() -> None:
    pdfs = sorted(UPLOAD_DIR.glob("*.pdf"))
    if not pdfs:
        print(f"No PDFs found in {UPLOAD_DIR}")
        return

    print(f"Found {len(pdfs)} PDF(s) in {UPLOAD_DIR}:")
    for p in pdfs:
        print(f"  {p.name}")
    print()

    # Company metadata — update these to match the actual PDFs
    company_names = [p.stem for p in pdfs]  # uses filename as company name by default
    fiscal_years  = [[2024, 2023]] * len(pdfs)

    print("Starting multi-agent batch extraction...")
    print(f"  1 Dispatcher Agent + 3 Extraction Workers (round-robin)")
    print()

    # Start monitor thread before extraction so it catches agents from the start
    threading.Thread(target=_monitor, daemon=True, name="Monitor").start()

    results: list[BatchResult] = extract_batch(
        pdf_paths=[str(p) for p in pdfs],
        company_names=company_names,
        fiscal_years=fiscal_years,
        currency="INR",
        unit="Crores",
    )

    print()
    print_batch_summary(results)

    completed = sum(1 for r in results if r.state == TaskState.COMPLETED)
    failed    = sum(1 for r in results if r.state == TaskState.FAILED)
    print()
    print(f"Done: {completed} completed, {failed} failed out of {len(results)} PDF(s).")


if __name__ == "__main__":
    main()
