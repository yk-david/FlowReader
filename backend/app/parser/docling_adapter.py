"""Docling 어댑터 (DEC-001·014·050·052·053·054). 검증된 설정을 바꾸지 않는다.

- Docling 2.157.0, do_ocr=False, generate_picture_images=True
- 파서에는 항상 요청 구간 쪽만 담은 임시 PDF를 넘긴다. 원본 전체를 넘기지 않는다.
- docling·torch는 변환기를 실제로 만들 때만 import한다(모듈 최상위 import 금지).
- T53(DEC-383): 변환기 생성과 PDF 파이프라인(모델) 초기화를 `_converter_lock` 안에서 한 번에 끝낸다.
  구간 요청과 미리 준비(`prepare_converter`)가 같은 인스턴스를 쓰고, 실패하면 캐시하지 않는다.
- T53(DEC-419): 준비 네 단계와 프로세스의 첫 두 변환에 든 시간을 메모리에만 남긴다(`timings()`). 숫자와 정해진 단계 이름뿐이다.
"""

import io
import os
import tempfile
import threading
import time
from contextlib import contextmanager, nullcontext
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
_converter_builds = 0  # 이 프로세스에서 생성·초기화를 끝까지 마친 횟수
_converter_lock = threading.Lock()  # 변환기 생성·초기화(한 번)
_convert_lock = threading.Lock()  # 변환 호출 직렬화(DEC-050)
_build_observer = None  # (event, trigger, elapsedMs) -> None. warmup.py가 상태·서버 준비 기록에 쓴다

# 단계별 시간(DEC-419). 리눅스에만 있는 파일은 없으면 null이 된다
_prepare_rows: list[dict] = []  # 마지막 준비의 단계. _converter_lock 안에서만 바꾼다
_convert_rows: list[dict] = []  # 프로세스의 첫 두 convert 호출. _convert_lock 안에서만 바꾼다
_TIMED_CONVERTS = 2
_PROC_IO = Path("/proc/self/io")
_PROC_CGROUP = Path("/proc/self/cgroup")
_CGROUP_ROOT = Path("/sys/fs/cgroup")


def _number_in(path: Path, key: str) -> int | None:
    """`이름 숫자` 또는 `이름: 숫자` 줄로 된 커널 파일에서 값 하나를 읽는다."""
    try:
        for line in path.read_text(encoding="ascii").splitlines():
            name, _, value = line.replace(":", " ").partition(" ")
            if name == key:
                return int(value)
    except (OSError, ValueError):
        pass
    return None


def _throttled_ms() -> float | None:
    """이 컨테이너가 CPU 배정 제한으로 멈춰 있던 누적 시간."""
    own = ""
    try:
        for line in _PROC_CGROUP.read_text(encoding="utf-8").splitlines():
            if line.startswith("0::"):
                own = line[3:].strip("/")
    except (OSError, ValueError):
        pass
    for folder in (_CGROUP_ROOT / own, _CGROUP_ROOT):  # cgroup v2
        if (usec := _number_in(folder / "cpu.stat", "throttled_usec")) is not None:
            return usec / 1000
    nsec = _number_in(_CGROUP_ROOT / "cpu" / "cpu.stat", "throttled_time")  # cgroup v1
    return None if nsec is None else nsec / 1_000_000


def _major_faults() -> int | None:
    try:
        import resource  # Windows에는 없다

        return resource.getrusage(resource.RUSAGE_SELF).ru_majflt
    except (ImportError, OSError):
        return None


def _counters() -> dict:
    """프로세스 전체의 누적값. 읽을 수 없는 값은 None이다."""
    return {
        "wallMs": time.perf_counter() * 1000,
        "cpuMs": time.process_time() * 1000,
        "majorFaults": _major_faults(),
        "readBytes": _number_in(_PROC_IO, "read_bytes"),
        "throttledMs": _throttled_ms(),
    }


@contextmanager
def _timed(rows: list[dict], phase: str):
    """블록에 든 시간을 rows에 한 행으로 남긴다. 블록이 실패해도 남긴다."""
    before = _counters()
    try:
        yield
    finally:
        after = _counters()
        rows.append({"phase": phase} | {
            k: None if before[k] is None or after[k] is None else round(after[k] - before[k]) for k in before
        })


def timings() -> dict:
    """`GET /api/warmup?timings=1`의 `timings`."""
    try:
        cpus = len(os.sched_getaffinity(0))
    except (AttributeError, OSError):  # macOS·Windows
        cpus = os.cpu_count()
    return {"cpuCount": cpus, "prepare": list(_prepare_rows), "converts": list(_convert_rows)}


def _build_converter():
    # 앞의 두 단계는 Docling이 어차피 불러오는 것을 먼저 불러 시간을 나눠 잴 뿐이다
    with _timed(_prepare_rows, "import_torch"):
        import torch  # noqa: F401
        import torchvision  # noqa: F401
    with _timed(_prepare_rows, "import_transformers"):
        import transformers  # noqa: F401
    with _timed(_prepare_rows, "import_docling"):
        from docling.datamodel.base_models import InputFormat
        from docling.datamodel.pipeline_options import PdfPipelineOptions
        from docling.document_converter import DocumentConverter, PdfFormatOption

    with _timed(_prepare_rows, "init"):
        opts = PdfPipelineOptions()
        opts.do_ocr = False
        opts.generate_picture_images = True
        converter = DocumentConverter(
            format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)}
        )
        converter.initialize_pipeline(InputFormat.PDF)  # 모델까지 올린다. PDF 입력·변환은 없다
    return converter


def _convert_timer():
    """프로세스의 첫 두 변환만 잰다. _convert_lock 안에서 부른다."""
    n = len(_convert_rows) + 1
    return _timed(_convert_rows, f"convert_{n}") if n <= _TIMED_CONVERTS else nullcontext()


def _notify(event: str, trigger: str, elapsed_ms: int | None = None) -> None:
    if _build_observer is not None:
        _build_observer(event, trigger, elapsed_ms)


def _get_converter(trigger: str = "segment"):
    global _converter, _converter_builds
    with _converter_lock:
        if _converter is None:
            t0 = time.perf_counter()
            _prepare_rows.clear()  # 실패한 앞 준비의 단계와 섞지 않는다
            _notify("warm_start", trigger)
            try:
                converter = _build_converter()
            except Exception:
                _notify("warm_failed", trigger, int((time.perf_counter() - t0) * 1000))
                raise
            _converter = converter
            _converter_builds += 1
            _notify("warm_ready", trigger, int((time.perf_counter() - t0) * 1000))
        return _converter


def prepare_converter() -> None:
    """구간 요청 없이 변환기만 준비한다(T53). 이미 있으면 바로 돌아온다."""
    _get_converter("warmup")


def converter_ready() -> bool:
    return _converter is not None


def converter_builds() -> int:
    return _converter_builds


def set_build_observer(observer) -> None:
    global _build_observer
    _build_observer = observer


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
                    converter = _get_converter()  # 변환기를 기다린 시간은 변환 시간에 넣지 않는다
                    with _convert_timer():
                        result = converter.convert(str(seg_pdf))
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
