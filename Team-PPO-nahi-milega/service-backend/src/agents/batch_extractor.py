"""
Batch Extractor - multi-agent workflow for consolidated financial statement
extraction from a batch of annual report PDFs.

Architecture
------------
Dispatcher Agent (1 thread):
    For each PDF:
    1. Open with PyMuPDF and call doc.get_toc() - returns embedded TOC with
       page numbers and hyperlink destinations without scanning the full doc.
    2. Search for 'Consolidated Financial Statements' entry (case-insensitive).
    3. Determine end page from the next sibling TOC entry (same or higher level).
    4. Fall back to Claude API analysis of the first PDF_TOC_PAGES pages if the
       PDF has no embedded TOC or the entry is not found.
    5. Assign the task to the next worker in the round-robin cycle and enqueue
       it in that worker's dedicated queue.
    6. Continue to the next PDF immediately without waiting for extraction.

Extraction Workers (3 threads, round-robin assignment):
    Each worker owns a dedicated queue.
    On each dequeued task:
    1. Extract only the assigned page range using extract_page_range_as_base64.
    2. Run the 3 parallel Claude sub-agents (IS / BS / CF) on that slice.
    3. Parse and store the result.

Task lifecycle: queued -> in_progress -> completed | failed

Public API
----------
results = extract_batch(
    pdf_paths     = ["/path/a.pdf", "/path/b.pdf"],
    company_names = ["Reliance", "TCS"],
    fiscal_years  = [[2024, 2023], [2024, 2023]],
    currency      = "INR",
    unit          = "Crores",
)
# Returns list of BatchResult objects, one per PDF.
"""

from __future__ import annotations

import json
import queue
import re
import threading
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import fitz  # PyMuPDF

from config.settings import (
    ANTHROPIC_API_KEY,
    MODEL_NAME,
    PDF_TOC_PAGES,
)
from errors import ConfigurationError, ExtractionError
from models.company_data import FinancialData
from utils.logger import get_logger
from utils.pdf_handler import extract_page_range_as_base64, get_pdf_page_count

log = get_logger(__name__)

# Sentinel placed in each worker queue to signal "no more tasks"
_DONE = None

# How far beyond the detected start page to include if no end can be determined
_DEFAULT_SECTION_LENGTH = 80

# TOC entry keywords for consolidated section (matched case-insensitively)
_CONSOLIDATED_KEYWORDS = [
    "consolidated financial statements",
    "consolidated financial statement",
    "consolidated balance sheet",
    "consolidated profit and loss",
    "consolidated p&l",
]

# Number of workers (extraction agents)
NUM_WORKERS = 3


# ── Task / Result types ───────────────────────────────────────────────────────

class TaskState(str, Enum):
    QUEUED      = "queued"
    IN_PROGRESS = "in_progress"
    COMPLETED   = "completed"
    FAILED      = "failed"


@dataclass
class ExtractionTask:
    pdf_path:     str
    pdf_name:     str
    company_name: str
    fiscal_years: List[int]
    currency:     str
    unit:         str
    section_title: str
    start_page:   int
    end_page:     int
    worker_id:    int                # 1, 2, or 3
    state:        TaskState = TaskState.QUEUED
    error:        Optional[str] = None


@dataclass
class BatchResult:
    pdf_name:      str
    section_title: str
    start_page:    int
    end_page:      int
    worker_id:     int
    state:         TaskState
    financial_data: Optional[FinancialData] = None
    error:         Optional[str] = None


# ── TOC Navigator ─────────────────────────────────────────────────────────────

def _toc_match(title: str) -> bool:
    """Return True if a TOC entry title matches the consolidated FS section."""
    t = title.lower().strip()
    return any(kw in t for kw in _CONSOLIDATED_KEYWORDS)


def _navigate_toc_pymupdf(path: str) -> Optional[Tuple[str, int, int]]:
    """
    Use PyMuPDF's embedded TOC to find the Consolidated Financial Statements
    section without scanning the full document.

    Returns (section_title, start_page, end_page) or None if not found.
    Page numbers are 1-based.
    """
    doc = fitz.open(path)
    total_pages = len(doc)
    toc = doc.get_toc()  # [[level, title, page_1based], ...]
    doc.close()

    if not toc:
        return None

    for i, (level, title, page) in enumerate(toc):
        if not _toc_match(title):
            continue

        start_page = page  # already 1-based in PyMuPDF

        # Find end page: the next entry at same or higher (lower-numbered) level
        end_page = min(total_pages, start_page + _DEFAULT_SECTION_LENGTH)
        for j in range(i + 1, len(toc)):
            next_level, _, next_page = toc[j]
            if next_level <= level and next_page > start_page:
                end_page = next_page - 1
                break

        end_page = min(end_page, total_pages)
        log.info(
            "[TOC] Found '%s' at pages %d-%d via embedded TOC.", title, start_page, end_page
        )
        return title, start_page, end_page

    return None


def _navigate_toc_claude(path: str, total_pages: int) -> Tuple[str, int, int]:
    """
    Fallback: send the first PDF_TOC_PAGES pages to Claude and ask it to locate
    the Consolidated Financial Statements section. Returns (title, start, end).
    """
    from agents.extractor import _get_client

    log.info("[TOC] No embedded TOC found — asking Claude to locate consolidated FS…")
    toc_b64 = extract_page_range_as_base64(path, 1, min(PDF_TOC_PAGES, total_pages))

    try:
        resp = _get_client().messages.create(
            model=MODEL_NAME,
            max_tokens=512,
            messages=[{
                "role": "user",
                "content": [
                    {
                        "type": "document",
                        "source": {
                            "type": "base64",
                            "media_type": "application/pdf",
                            "data": toc_b64,
                        },
                    },
                    {
                        "type": "text",
                        "text": (
                            "This is the table of contents / index section of an Indian company "
                            "annual report. Find the entry for 'Consolidated Financial Statements' "
                            "(or similar: Consolidated Balance Sheet, Consolidated P&L, etc.). "
                            "Return ONLY a JSON object: "
                            '{"section_title": "...", "start_page": 120, "end_page": 175} '
                            "where start_page and end_page are the page numbers shown in the TOC. "
                            "If you cannot find it, return: "
                            '{"section_title": "Consolidated Financial Statements", '
                            f'"start_page": {max(1, total_pages * 2 // 3)}, '
                            f'"end_page": {total_pages}}}'
                        ),
                    },
                ],
            }],
        )
        text = resp.content[0].text
        match = re.search(r'\{.*?"start_page".*?\}', text, re.DOTALL)
        if match:
            data = json.loads(match.group())
            start = int(data.get("start_page", total_pages * 2 // 3))
            end   = int(data.get("end_page",   total_pages))
            title = data.get("section_title", "Consolidated Financial Statements")
            end   = min(end, total_pages)
            log.info(
                "[TOC] Claude located '%s' at pages %d-%d.", title, start, end
            )
            return title, start, end
    except Exception as exc:
        log.warning("[TOC] Claude fallback failed: %s", exc)

    # Last resort: last third of document
    start = max(1, total_pages * 2 // 3)
    log.warning("[TOC] Using last-third fallback: pages %d-%d.", start, total_pages)
    return "Consolidated Financial Statements", start, total_pages


def navigate_toc(path: str) -> Tuple[str, int, int]:
    """
    Locate the Consolidated Financial Statements section in a PDF.

    1. Try PyMuPDF embedded TOC (fast, no API).
    2. Fall back to Claude API analysis of the first PDF_TOC_PAGES pages.

    Returns (section_title, start_page, end_page), pages are 1-based.
    """
    total_pages = get_pdf_page_count(path)

    result = _navigate_toc_pymupdf(path)
    if result:
        return result

    if not ANTHROPIC_API_KEY:
        # No API key and no embedded TOC - use last third
        start = max(1, total_pages * 2 // 3)
        log.warning("[TOC] No embedded TOC and no API key — using last-third fallback.")
        return "Consolidated Financial Statements", start, total_pages

    return _navigate_toc_claude(path, total_pages)


# ── Extraction Worker ─────────────────────────────────────────────────────────

def _run_worker(
    worker_id:   int,
    task_queue:  "queue.Queue[Optional[ExtractionTask]]",
    results:     Dict[str, BatchResult],
    results_lock: threading.Lock,
) -> None:
    """
    Extraction worker thread. Drains its dedicated queue until it receives the
    None sentinel, then exits.
    """
    from agents.extractor import _call_parallel_extraction, _parse_raw_data

    log.info("[Worker %d] Started.", worker_id)

    while True:
        task = task_queue.get()
        if task is _DONE:
            log.info("[Worker %d] Received sentinel - shutting down.", worker_id)
            task_queue.task_done()
            break

        log.info(
            "[Worker %d] Processing '%s' pages %d-%d ('%s').",
            worker_id, task.pdf_name, task.start_page, task.end_page, task.section_title,
        )
        task.state = TaskState.IN_PROGRESS

        try:
            # Extract only the consolidated FS page range
            pdf_b64 = extract_page_range_as_base64(
                task.pdf_path, task.start_page, task.end_page
            )

            # Run 3 parallel Claude sub-agents (IS / BS / CF)
            raw = _call_parallel_extraction(
                pdf_b64, task.company_name, task.fiscal_years, task.currency, task.unit
            )
            financial_data = _parse_raw_data(raw)

            task.state = TaskState.COMPLETED
            result = BatchResult(
                pdf_name=task.pdf_name,
                section_title=task.section_title,
                start_page=task.start_page,
                end_page=task.end_page,
                worker_id=worker_id,
                state=TaskState.COMPLETED,
                financial_data=financial_data,
            )
            log.info(
                "[Worker %d] Completed '%s' - %d fiscal year(s) extracted.",
                worker_id, task.pdf_name, len(financial_data.fiscal_years),
            )

        except Exception as exc:
            task.state  = TaskState.FAILED
            task.error  = str(exc)
            result = BatchResult(
                pdf_name=task.pdf_name,
                section_title=task.section_title,
                start_page=task.start_page,
                end_page=task.end_page,
                worker_id=worker_id,
                state=TaskState.FAILED,
                error=str(exc),
            )
            log.error(
                "[Worker %d] Failed '%s': %s", worker_id, task.pdf_name, exc
            )

        with results_lock:
            results[task.pdf_name] = result

        task_queue.task_done()

    log.info("[Worker %d] Exited.", worker_id)


# ── Dispatcher ────────────────────────────────────────────────────────────────

def _run_dispatcher(
    pdf_paths:     List[str],
    company_names: List[str],
    fiscal_years:  List[List[int]],
    currency:      str,
    unit:          str,
    worker_queues: List["queue.Queue[Optional[ExtractionTask]]"],
    task_log:      List[ExtractionTask],
    task_log_lock: threading.Lock,
) -> None:
    """
    Dispatcher thread. Iterates over PDFs, navigates each TOC, assigns tasks
    to workers in strict round-robin order, and enqueues without waiting for
    extraction to finish.
    """
    log.info("[Dispatcher] Starting — %d PDF(s) to process.", len(pdf_paths))

    for idx, (path, company, years) in enumerate(
        zip(pdf_paths, company_names, fiscal_years)
    ):
        pdf_name  = Path(path).name
        worker_id = (idx % NUM_WORKERS) + 1  # 1-indexed, cycles 1->2->3->1->...

        log.info(
            "[Dispatcher] PDF %d/%d: '%s' -> Worker %d",
            idx + 1, len(pdf_paths), pdf_name, worker_id,
        )

        try:
            section_title, start_page, end_page = navigate_toc(path)
        except Exception as exc:
            log.error("[Dispatcher] TOC navigation failed for '%s': %s", pdf_name, exc)
            # Create a failed result immediately without enqueuing
            with task_log_lock:
                task_log.append(ExtractionTask(
                    pdf_path=path,
                    pdf_name=pdf_name,
                    company_name=company,
                    fiscal_years=years,
                    currency=currency,
                    unit=unit,
                    section_title="",
                    start_page=0,
                    end_page=0,
                    worker_id=worker_id,
                    state=TaskState.FAILED,
                    error=str(exc),
                ))
            continue

        task = ExtractionTask(
            pdf_path=path,
            pdf_name=pdf_name,
            company_name=company,
            fiscal_years=years,
            currency=currency,
            unit=unit,
            section_title=section_title,
            start_page=start_page,
            end_page=end_page,
            worker_id=worker_id,
            state=TaskState.QUEUED,
        )

        with task_log_lock:
            task_log.append(task)

        # Enqueue to the designated worker's queue (non-blocking from dispatcher's view)
        worker_queues[worker_id - 1].put(task)
        log.info(
            "[Dispatcher] Enqueued '%s' (pages %d-%d) to Worker %d.",
            pdf_name, start_page, end_page, worker_id,
        )

    # Send sentinel to all workers
    for wq in worker_queues:
        wq.put(_DONE)

    log.info("[Dispatcher] All PDFs dispatched. Sentinels sent to all workers.")


# ── Public API ────────────────────────────────────────────────────────────────

def extract_batch(
    pdf_paths:     List[str],
    company_names: List[str],
    fiscal_years:  List[List[int]],
    currency:      str = "INR",
    unit:          str = "Crores",
) -> List[BatchResult]:
    """
    Run the full multi-agent batch extraction workflow.

    Parameters
    ----------
    pdf_paths     : Paths to the annual report PDFs.
    company_names : Company name for each PDF (same order).
    fiscal_years  : List of fiscal year lists, one per PDF.
    currency      : Currency code (default: INR).
    unit          : Reporting unit (default: Crores).

    Returns
    -------
    List of BatchResult objects in the same order as pdf_paths.
    Each result contains the extracted FinancialData or an error message.
    """
    if not pdf_paths:
        return []

    if len(pdf_paths) != len(company_names) or len(pdf_paths) != len(fiscal_years):
        raise ValueError("pdf_paths, company_names, and fiscal_years must have equal length.")

    # Per-worker queues — strict round-robin, each worker owns its queue
    worker_queues: List[queue.Queue] = [queue.Queue() for _ in range(NUM_WORKERS)]

    # Shared results store
    results:      Dict[str, BatchResult] = {}
    results_lock: threading.Lock         = threading.Lock()

    # Task log (for observability / reporting)
    task_log:      List[ExtractionTask] = []
    task_log_lock: threading.Lock       = threading.Lock()

    # Start extraction workers first so they are ready before dispatcher enqueues
    worker_threads = []
    for i in range(NUM_WORKERS):
        t = threading.Thread(
            target=_run_worker,
            args=(i + 1, worker_queues[i], results, results_lock),
            name=f"ExtractionWorker-{i + 1}",
            daemon=True,
        )
        t.start()
        worker_threads.append(t)

    # Start dispatcher
    dispatcher = threading.Thread(
        target=_run_dispatcher,
        args=(
            pdf_paths, company_names, fiscal_years,
            currency, unit,
            worker_queues, task_log, task_log_lock,
        ),
        name="DispatcherAgent",
        daemon=True,
    )
    dispatcher.start()

    # Wait for all workers to finish
    dispatcher.join()
    for t in worker_threads:
        t.join()

    # Log task summary
    log.info("=" * 60)
    log.info("BATCH EXTRACTION SUMMARY")
    log.info("=" * 60)
    with task_log_lock:
        for task in task_log:
            status = results.get(task.pdf_name)
            state  = status.state if status else task.state
            log.info(
                "  %-40s | pages %3d-%3d | Worker %d | %s",
                task.pdf_name[:40],
                task.start_page,
                task.end_page,
                task.worker_id,
                state.value.upper(),
            )
    log.info("=" * 60)

    # Return results in the same order as input pdf_paths
    return [
        results.get(
            Path(p).name,
            BatchResult(
                pdf_name=Path(p).name,
                section_title="",
                start_page=0,
                end_page=0,
                worker_id=((i % NUM_WORKERS) + 1),
                state=TaskState.FAILED,
                error="No result recorded (dispatcher may have failed for this PDF)",
            ),
        )
        for i, p in enumerate(pdf_paths)
    ]


def print_batch_summary(results: List[BatchResult]) -> None:
    """Pretty-print a batch extraction summary table."""
    header = f"{'PDF':<40} {'Section':<35} {'Pages':<12} {'Worker':<8} {'Status'}"
    print(header)
    print("-" * len(header))
    for r in results:
        pages = f"{r.start_page}-{r.end_page}" if r.start_page else "N/A"
        print(
            f"{r.pdf_name:<40} {r.section_title:<35} {pages:<12} "
            f"Worker {r.worker_id:<2} {r.state.value.upper()}"
        )
        if r.state == TaskState.FAILED and r.error:
            print(f"    ERROR: {r.error}")
        if r.state == TaskState.COMPLETED and r.financial_data:
            fd = r.financial_data
            print(
                f"    -> {len(fd.fiscal_years)} year(s): {fd.fiscal_years} | "
                f"confidence: {fd.metadata.overall_confidence:.0%}"
            )
