"""Docling 어댑터 (DEC-001·014·050·052·053·054). 검증된 설정을 바꾸지 않는다.

- Docling 2.157.0, do_ocr=False, generate_picture_images=True
- 파서에는 항상 요청 구간 쪽만 담은 임시 PDF를 넘긴다. 원본 전체를 넘기지 않는다.
- docling·torch는 `parse` 호출 경로 안에서만 import한다(모듈 최상위 import 금지).
"""

import io
import tempfile
import threading
from pathlib import Path

import pypdfium2 as pdfium

from .. import documents
from .base import NoTextLayer, ParsedSegment, ParseFailed

_LABEL_KIND = {
    "section_header": "heading",
    "title": "heading",
    "text": "paragraph",
    "paragraph": "paragraph",
    "list_item": "paragraph",
    "caption": "caption",
    "picture": "figure",
}

_converter = None
_converter_lock = threading.Lock()  # 변환기 생성(한 번)
_convert_lock = threading.Lock()  # 변환 호출 직렬화(DEC-050)


def _get_converter():
    global _converter
    with _converter_lock:
        if _converter is None:
            from docling.datamodel.base_models import InputFormat
            from docling.datamodel.pipeline_options import PdfPipelineOptions
            from docling.document_converter import DocumentConverter, PdfFormatOption

            opts = PdfPipelineOptions()
            opts.do_ocr = False
            opts.generate_picture_images = True
            _converter = DocumentConverter(
                format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
            )
        return _converter


def _clamp(v: float) -> float:
    return round(min(1.0, max(0.0, v)), 4)


def _norm_bbox(bbox, width: float, height: float) -> list[float] | None:
    if not width or not height:
        return None
    origin = getattr(bbox.coord_origin, "name", str(bbox.coord_origin)).upper()
    if "TOPLEFT" in origin:
        y0, y1 = bbox.t / height, bbox.b / height
    else:  # 좌하단 원점(Docling 기본): [l/W, (H-t)/H, r/W, (H-b)/H]  (DEC-008)
        y0, y1 = (height - bbox.t) / height, (height - bbox.b) / height
    return [_clamp(bbox.l / width), _clamp(y0), _clamp(bbox.r / width), _clamp(y1)]


def _prepare_segment_pdf(source_pdf_path: Path, start: int, end: int, out_path: Path):
    """텍스트층 판정 + 구간 임시 PDF 생성. (input_pages, no_text_pages)를 돌려준다."""
    data = source_pdf_path.read_bytes()  # 열린 핸들을 쥐지 않는다
    with documents.pdfium_lock:
        src = pdfium.PdfDocument(data)
        try:
            no_text = []
            for page_no in range(start, end + 1):
                page = src[page_no - 1]
                tp = page.get_textpage()
                try:
                    text = tp.get_text_range()
                finally:
                    tp.close()
                    page.close()
                if not text.strip():
                    no_text.append(page_no)
            n = end - start + 1
            if len(no_text) == n:
                raise NoTextLayer()
            new = pdfium.PdfDocument.new()
            try:
                new.import_pages(src, list(range(start - 1, end)))
                new.save(str(out_path))
                input_pages = len(new)
            finally:
                new.close()
        finally:
            src.close()
    return input_pages, no_text


class DoclingAdapter:
    def parse(self, source_pdf_path: Path, start: int, end: int) -> ParsedSegment:
        try:
            with tempfile.TemporaryDirectory(
                prefix=".seg-", dir=source_pdf_path.parent, ignore_cleanup_errors=True
            ) as td:
                seg_pdf = Path(td) / "seg.pdf"
                input_pages, no_text = _prepare_segment_pdf(source_pdf_path, start, end, seg_pdf)
                if input_pages != end - start + 1:
                    raise ParseFailed()
                with _convert_lock:
                    result = _get_converter().convert(str(seg_pdf))
                return self._to_segment(result.document, start, end, input_pages, no_text)
        except (NoTextLayer, ParseFailed):
            raise
        except Exception as e:  # 예외 문자열은 밖으로 내지 않는다
            raise ParseFailed() from e

    @staticmethod
    def _to_segment(doc, start, end, input_pages, no_text) -> ParsedSegment:
        doc_pages = sorted(doc.pages.keys())
        processed = [start + n - 1 for n in doc_pages]
        if len(doc_pages) != input_pages or any(p < start or p > end for p in processed):
            raise ParseFailed()

        blocks: list[dict] = []
        images: dict[str, bytes] = {}
        fig_count: dict[int, int] = {}
        skipped = 0
        for item, _level in doc.iterate_items():
            label = getattr(item, "label", "")
            label = str(getattr(label, "value", label)).split(".")[-1].lower()
            kind = _LABEL_KIND.get(label)
            prov = item.prov[0] if getattr(item, "prov", None) else None
            if kind is None or prov is None:
                skipped += 1
                continue
            text = None
            if kind != "figure":
                text = (getattr(item, "text", None) or "").strip()
                if not text:
                    skipped += 1
                    continue
            page_obj = doc.pages.get(prov.page_no)
            bbox = (
                _norm_bbox(prov.bbox, page_obj.size.width, page_obj.size.height)
                if page_obj is not None
                else None
            )
            page = start + prov.page_no - 1
            if bbox is None or page < start or page > end:
                raise ParseFailed()
            block: dict = {"page": page, "kind": kind, "bbox": bbox, "ref": item.self_ref}
            if text is not None:
                block["text"] = text
            else:
                block["captionRefs"] = [c.cref for c in getattr(item, "captions", [])]
                k = fig_count.get(page, 0)
                fig_count[page] = k + 1
                png = _picture_png(item, doc)
                if png is not None:
                    asset_id = f"p{page}f{k}"
                    images[asset_id] = png
                    block["assetId"] = asset_id
            blocks.append(block)
        return ParsedSegment(
            blocks=blocks,
            figure_images=images,
            input_pages=input_pages,
            processed_pages=processed,
            skipped_items=skipped,
            no_text_pages=no_text,
        )


def _picture_png(item, doc) -> bytes | None:
    try:
        img = item.get_image(doc)
        if img is None:
            return None
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()
    except Exception:
        return None


_adapter = DoclingAdapter()


def get_adapter() -> DoclingAdapter:
    return _adapter
