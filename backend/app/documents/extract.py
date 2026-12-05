"""
Document Extractor Module

Extracts plain text from PDF documents (PyMuPDF), DOCX files (python-docx),
and scanned image documents using a multi-tiered OCR engine (PyTesseract -> EasyOCR -> Gemini Vision).
Features OCR post-processing, line normalization, and duplicate line/paragraph deduplication.
"""

import os
import io
import re
import logging
from difflib import SequenceMatcher
import pymupdf as fitz  # PyMuPDF
import docx
from PIL import Image
import pytesseract

# Set OpenMP workaround for EasyOCR / PyTorch on Windows
os.environ["KMP_DUPLICATE_LIB_OK"] = "TRUE"

logger = logging.getLogger(__name__)

# Auto-detect Tesseract executable location on Windows
TESSERACT_COMMON_PATHS = [
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    os.path.expanduser(r"~\AppData\Local\Programs\Tesseract-OCR\tesseract.exe"),
    os.path.expanduser(r"~\AppData\Local\Tesseract-OCR\tesseract.exe"),
]

for t_path in TESSERACT_COMMON_PATHS:
    if os.path.exists(t_path):
        pytesseract.pytesseract.tesseract_cmd = t_path
        logger.info(f"Configured PyTesseract executable path: {t_path}")
        break

class DocumentExtractor:
    def __init__(self):
        self._easyocr_reader = None

    def _get_easyocr_reader(self):
        if self._easyocr_reader is None:
            try:
                import easyocr
                logger.info("Initializing EasyOCR reader fallback...")
                self._easyocr_reader = easyocr.Reader(["en"], gpu=False, verbose=False)
            except Exception as e:
                logger.warning(f"EasyOCR initialization failed: {e}")
                self._easyocr_reader = False
        return self._easyocr_reader if self._easyocr_reader is not False else None

    def _clean_and_deduplicate_ocr_text(self, raw_text: str) -> str:
        """
        OCR post-processing pipeline:
        1. Fix common OCR character misreadings (e.g. 'Nu' -> 'No', 'Dld' -> 'Date', 'Sclence' -> 'Science')
        2. SequenceMatcher adjacent line deduplication
        3. Paragraph fingerprint deduplication
        """
        if not raw_text:
            return ""

        # Step 1: Fix common OCR typos
        text = raw_text
        text = re.sub(r"\bNu\b", "No.", text)
        text = re.sub(r"\bDld\b", "Date", text)
        text = re.sub(r"\bSclence\b", "Science", text)

        lines = [l.strip() for l in text.split("\n") if l.strip()]
        dedup_lines = []

        # Step 2: Line-level deduplication
        for line in lines:
            if not dedup_lines:
                dedup_lines.append(line)
            else:
                last_line = dedup_lines[-1]
                similarity = SequenceMatcher(None, last_line.lower(), line.lower()).ratio()
                if similarity < 0.85:
                    dedup_lines.append(line)

        # Step 3: Paragraph fingerprint deduplication
        paragraphs = "\n".join(dedup_lines).split("\n\n")
        seen_fingerprints = set()
        clean_paragraphs = []

        for p in paragraphs:
            fp = re.sub(r"\s+", "", p.lower())[:80]
            if fp and fp not in seen_fingerprints:
                seen_fingerprints.add(fp)
                clean_paragraphs.append(p.strip())

        cleaned_full_text = "\n\n".join(clean_paragraphs)
        logger.info(f"OCR deduplication reduced text length from {len(raw_text)} -> {len(cleaned_full_text)} characters.")
        return cleaned_full_text

    def extract_from_bytes(self, file_bytes: bytes, filename: str) -> tuple[str, int, dict]:
        """
        Extracts text, page count, and coverage details from raw file bytes based on file extension.
        Returns (extracted_text, page_count, coverage_details).
        """
        ext = os.path.splitext(filename)[1].lower()
        coverage = {
            "filename": filename,
            "extension": ext,
            "total_pages_detected": 1,
            "pages_processed": 1,
            "total_paragraphs_processed": 0,
            "total_tables_processed": 0,
            "total_characters_extracted": 0,
            "ocr_applied": False
        }

        if ext == ".pdf":
            raw_text, pages, cov = self._extract_pdf(file_bytes)
            coverage.update(cov)
            clean_text = raw_text
        elif ext in [".docx", ".doc"]:
            raw_text, pages, cov = self._extract_docx(file_bytes)
            coverage.update(cov)
            clean_text = raw_text
        elif ext in [".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"]:
            raw_text, pages = self._extract_ocr_image(file_bytes)
            clean_text = self._clean_and_deduplicate_ocr_text(raw_text)
            coverage.update({
                "total_pages_detected": 1,
                "pages_processed": 1,
                "total_paragraphs_processed": len(clean_text.split("\n\n")),
                "total_characters_extracted": len(clean_text),
                "ocr_applied": True
            })
        else:
            try:
                raw_text = file_bytes.decode("utf-8", errors="ignore")
                pages = 1
                clean_text = raw_text
                coverage.update({
                    "total_pages_detected": 1,
                    "pages_processed": 1,
                    "total_paragraphs_processed": len(clean_text.split("\n\n")),
                    "total_characters_extracted": len(clean_text)
                })
            except Exception as e:
                logger.error(f"Failed fallback text extraction for {filename}: {e}")
                return "", 0, coverage

        coverage["total_characters_extracted"] = len(clean_text)
        return clean_text, pages, coverage

    def _ocr_pil_image(self, img: Image.Image) -> str:
        """Multi-tier OCR strategy for a PIL Image."""
        try:
            text = pytesseract.image_to_string(img)
            if len(text.strip()) >= 30:
                logger.info(f"PyTesseract OCR successfully extracted {len(text)} characters.")
                return text.strip()
        except Exception as t_err:
            logger.debug(f"PyTesseract OCR attempt failed: {t_err}")

        reader = self._get_easyocr_reader()
        if reader:
            try:
                import numpy as np
                img_np = np.array(img.convert("RGB"))
                results = reader.readtext(img_np, detail=0)
                text = "\n".join(results)
                if len(text.strip()) >= 30:
                    logger.info(f"EasyOCR successfully extracted {len(text)} characters.")
                    return text.strip()
            except Exception as e_err:
                logger.warning(f"EasyOCR attempt failed: {e_err}")

        try:
            from app.generation.gemini_provider import gemini_provider
            prompt = "Extract the complete text verbatim from this legal document image. Return only the extracted text without summary or markdown code blocks."
            res = gemini_provider.generate([prompt, img])
            if res and res.text and len(res.text.strip()) >= 30:
                logger.info(f"Gemini Vision API extracted {len(res.text)} characters.")
                return res.text.strip()
        except Exception as g_err:
            logger.warning("Gemini Vision OCR attempt failed (%s).", type(g_err).__name__)

        return ""

    def _extract_pdf(self, pdf_bytes: bytes) -> tuple[str, int, dict]:
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
            page_count = len(doc)
            text_pages = []
            ocr_pages = 0
            total_paras = 0

            for page_num in range(page_count):
                page = doc.load_page(page_num)
                page_text = page.get_text()

                if len(page_text.strip()) < 30:
                    try:
                        pix = page.get_pixmap(dpi=150)
                        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                        ocr_text = self._ocr_pil_image(img)
                        if len(ocr_text) > len(page_text.strip()):
                            page_text = self._clean_and_deduplicate_ocr_text(ocr_text)
                            ocr_pages += 1
                    except Exception as ocr_err:
                        logger.warning(f"OCR fallback failed on PDF page {page_num}: {ocr_err}")

                total_paras += len(page_text.strip().split("\n\n"))
                text_pages.append(f"=== [PAGE {page_num + 1}] ===\n{page_text.strip()}")

            doc.close()
            full_text = "\n\n".join(text_pages)
            cov = {
                "total_pages_detected": page_count,
                "pages_processed": page_count,
                "total_paragraphs_processed": total_paras,
                "total_tables_processed": 0,
                "ocr_applied": ocr_pages > 0,
                "ocr_pages_count": ocr_pages
            }
            return full_text.strip(), page_count, cov
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {e}")
            return "", 0, {"total_pages_detected": 0, "pages_processed": 0, "error": str(e)}

    def _extract_docx(self, docx_bytes: bytes) -> tuple[str, int, dict]:
        """
        Extracts all paragraphs AND tables from DOCX in document flow order.
        Calculates realistic pagination (based on section breaks, explicit page breaks,
        and standard line/word thresholds of ~450 words / ~35 lines per printed page)
        and inserts '=== [PAGE X] ===' delimiters so clauses are accurately paginated.
        """
        try:
            doc_file = io.BytesIO(docx_bytes)
            document = docx.Document(doc_file)

            blocks = []
            total_paras = 0
            total_tables = 0

            # Iterate through body elements to maintain document sequence
            for child in document.element.body:
                if child.tag.endswith('p'):
                    p = docx.text.paragraph.Paragraph(child, document)
                    p_text = p.text.strip()
                    if p_text:
                        total_paras += 1
                        # Check for hard page break
                        has_page_break = any(
                            "lastRenderedPageBreak" in r._r.xml or ("w:br" in r._r.xml and 'type="page"' in r._r.xml)
                            for r in p.runs
                        )
                        blocks.append({
                            "type": "paragraph",
                            "text": p_text,
                            "break_before": has_page_break
                        })
                elif child.tag.endswith('tbl'):
                    t = docx.table.Table(child, document)
                    total_tables += 1
                    rows_text = []
                    for row in t.rows:
                        row_cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if row_cells:
                            unique_cells = []
                            for c in row_cells:
                                if not unique_cells or unique_cells[-1] != c:
                                    unique_cells.append(c)
                            rows_text.append(" | ".join(unique_cells))
                    if rows_text:
                        table_str = "\n".join(rows_text)
                        blocks.append({
                            "type": "table",
                            "text": table_str,
                            "break_before": False
                        })

            # If document.element.body iteration did not yield blocks (fallback)
            if not blocks:
                for p in document.paragraphs:
                    if p.text.strip():
                        total_paras += 1
                        blocks.append({"type": "paragraph", "text": p.text.strip(), "break_before": False})
                for t in document.tables:
                    total_tables += 1
                    rows_text = []
                    for row in t.rows:
                        cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                        if cells:
                            rows_text.append(" | ".join(cells))
                    if rows_text:
                        blocks.append({"type": "table", "text": "\n".join(rows_text), "break_before": False})

            # Paginate blocks realistically (~400 words or ~32 lines per page, or explicit page breaks)
            pages = []
            current_page_blocks = []
            current_words = 0
            current_lines = 0

            for b in blocks:
                b_words = len(b["text"].split())
                b_lines = max(1, b["text"].count("\n") + 1)

                should_break = False
                if b["break_before"] and current_page_blocks:
                    should_break = True
                elif (current_words + b_words > 450 or current_lines + b_lines > 35) and current_page_blocks:
                    should_break = True

                if should_break:
                    pages.append("\n\n".join(current_page_blocks))
                    current_page_blocks = [b["text"]]
                    current_words = b_words
                    current_lines = b_lines
                else:
                    current_page_blocks.append(b["text"])
                    current_words += b_words
                    current_lines += b_lines

            if current_page_blocks:
                pages.append("\n\n".join(current_page_blocks))

            page_count = max(1, len(pages))
            delimited_pages = []
            for p_idx, p_text in enumerate(pages, 1):
                delimited_pages.append(f"=== [PAGE {p_idx}] ===\n{p_text}")

            full_text = "\n\n".join(delimited_pages)
            cov = {
                "total_pages_detected": page_count,
                "pages_processed": page_count,
                "total_paragraphs_processed": total_paras,
                "total_tables_processed": total_tables,
                "total_characters_extracted": len(full_text),
                "ocr_applied": False
            }
            logger.info(f"DOCX extraction completed: {page_count} pages, {total_paras} paragraphs, {total_tables} tables, {len(full_text)} characters.")
            return full_text.strip(), page_count, cov
        except Exception as e:
            logger.error(f"Error extracting text from DOCX: {e}", exc_info=True)
            return "", 0, {"total_pages_detected": 0, "pages_processed": 0, "error": str(e)}

    def _extract_ocr_image(self, image_bytes: bytes) -> tuple[str, int]:
        try:
            img = Image.open(io.BytesIO(image_bytes))
            text = self._ocr_pil_image(img)
            return text.strip(), 1
        except Exception as e:
            logger.error(f"Error running OCR on image: {e}")
            return "", 0
