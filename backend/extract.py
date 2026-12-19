"""Page-relative source rectangles survive viewer rescaling and OCR."""

import re
import subprocess
import tempfile
from pathlib import Path
from threading import Lock

import pymupdf as fitz

from .limits import MAX_CHUNKS, MAX_PAGES, MAX_SCANS

PDF_LOCK = Lock()  # MuPDF must not be used by concurrent threads.
HEAD = re.compile(
    r"^(?:(?:article|clause|section)\s+)?(\d{1,3}(?:\.\d{1,3}){0,4})[.):]?\s+(.+)", re.IGNORECASE
)


def ocr(page):
    scale = min(2.5, 2300 / max(page.rect.width, page.rect.height))
    try:
        with tempfile.TemporaryDirectory() as temp:
            image = Path(temp) / "page.png"
            page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False).save(str(image))
            return (
                subprocess.run(
                    ["tesseract", str(image), "stdout", "-l", "eng"],
                    capture_output=True,
                    timeout=30,
                    check=True,
                )
                .stdout.decode()
                .strip()
            )
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(
            "Scanned pages need Tesseract with English data. Try a searchable PDF."
        ) from exc


def parts(s):
    while len(s) > 850:
        cut = max(s.rfind(". ", 300, 850), s.rfind("; ", 300, 850))
        if cut < 0:
            cut = s.rfind(" ", 300, 850)
        cut = cut + 1 if cut > 0 else 850
        yield s[:cut].strip()
        s = s[cut:].strip()
    if s:
        yield s


def extract(pdf):
    with PDF_LOCK:
        try:
            with fitz.open(stream=pdf, filetype="pdf") as document:
                if document.needs_pass:
                    raise ValueError("Unlock this PDF before uploading.")
                if not 1 <= len(document) <= MAX_PAGES:
                    raise ValueError(f"Choose a PDF between 1 and {MAX_PAGES} pages.")
                result = []
                scans = 0
                last_heading = last_clause = ""
                for page in document:
                    blocks = []
                    for x, y, x1, y1, txt, _, kind in page.get_text("blocks", sort=True):
                        if kind:
                            continue
                        rect = fitz.Rect(x, y, x1, y1) * page.rotation_matrix
                        w, h = page.rect.width, page.rect.height
                        box = [
                            max(0, rect.x0 / w),
                            max(0, rect.y0 / h),
                            min(1, rect.x1 / w),
                            min(1, rect.y1 / h),
                        ]
                        lines = [
                            re.sub(r"\s+", " ", line).strip()
                            for line in txt.splitlines()
                            if line.strip()
                        ]
                        if lines:
                            blocks.append((lines, box))
                    if sum(len(" ".join(a)) for a, _ in blocks) < 30 and (
                        page.get_images() or page.get_drawings()
                    ):
                        scans += 1
                        if scans > MAX_SCANS:
                            raise ValueError(
                                f"Split scanned PDFs into files of up to {MAX_SCANS} scanned pages."
                            )
                        raw = ocr(page)
                        if not raw:
                            raise ValueError(
                                f"Could not read page {page.number + 1}. Try a clearer scan."
                            )
                        blocks = [(raw.splitlines(), None)]
                    heading, clause = last_heading, last_clause
                    if any(HEAD.match(line) for lines, _ in blocks[:5] for line in lines):
                        heading = clause = ""
                    buf = []
                    boxes = []

                    def flush():
                        if not buf:
                            boxes.clear()
                            return
                        box = None
                        if boxes:
                            box = [
                                round(f(v[i] for v in boxes), 5)
                                for i, f in enumerate((min, min, max, max))
                            ]
                        for piece in parts(" ".join(buf)):
                            result.append(
                                dict(
                                    page=page.number + 1,
                                    body=piece,
                                    heading=heading,
                                    clause=clause,
                                    box=box,
                                    position=len(result),
                                )
                            )
                        buf.clear()
                        boxes.clear()

                    for lines, box in blocks:
                        if (
                            box
                            and (box[1] > 0.914 or box[3] < 0.085)
                            and len(" ".join(lines)) < 100
                            and len(blocks) > 3
                        ):
                            continue
                        for line in lines:
                            line = line.strip()
                            if not line:
                                continue
                            hit = HEAD.match(line)
                            if hit:
                                flush()
                                clause, heading = hit.groups()
                                if len(heading) < 78 and not heading.endswith("."):
                                    last_heading, last_clause = heading, clause
                                    if box:
                                        boxes.append(box)
                                    continue
                                heading = ""
                                last_heading, last_clause = heading, clause
                            if len(" ".join(buf)) + len(line) > 820:
                                flush()
                            buf.append(line)
                            if box:
                                boxes.append(box)
                        if not clause and len(" ".join(buf)) > 130:
                            flush()
                    flush()
                    if len(result) > MAX_CHUNKS:
                        raise ValueError("Too much text in one file. Split the PDF into sections.")
                if not result:
                    raise ValueError("This PDF has no readable text.")
                return len(document), result
        except (fitz.FileDataError, RuntimeError, OverflowError) as exc:
            raise ValueError("Unable to read this PDF. Check the file and try again.") from exc
