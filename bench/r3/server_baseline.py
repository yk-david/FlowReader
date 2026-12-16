"""T36 서버 Docling 품질 기준선(DEC-274: 로컬, 동일 버전·설정, Railway 호출 0).

- `backend/app/parser/docling_adapter.py`의 기존 어댑터와 `backend/app/segments.py`의 블록 조립(`_build_blocks`)을
  **import만** 해서 쓴다. 검증된 설정(Docling 2.157.0, do_ocr=False, generate_picture_images=True,
  요청 구간만 담은 임시 PDF 입력, DEC-001·014·019~021)을 바꾸지 않는다. 전체 PDF 선변환 경로 없음.
- 네트워크 0: 모델은 로컬 캐시만 쓰도록 `HF_HUB_OFFLINE=1`을 기본으로 둔다(이미 정해져 있으면 그대로).
- 결과(블록 원문 포함)는 Git 제외 `bench/r3/out/server-docling/`에, 증거에는 해시·건수만 쓴다.

사용(저장소 루트):
  backend/.venv/bin/python bench/r3/server_baseline.py                       # 11쪽 샘플 + T35 세트 전 구간
  backend/.venv/bin/python bench/r3/server_baseline.py --errors              # + PRD3 K3 오류 입력 기록
  backend/.venv/bin/python bench/r3/server_baseline.py --check-against PREV/manifest.json   # 재현(C6)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import struct
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("HF_HUB_OFFLINE", "1")

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BACKEND = ROOT / "backend"
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import score  # noqa: E402  (입력 목록·결과 이름 공유)

ENGINE = "server-docling"
DEFAULT_OUT = HERE / "out" / ENGINE
DEFAULT_EVIDENCE = ROOT / "docs" / "evidence" / "T36" / "server-baseline"


def png_size(data: bytes) -> tuple[int, int] | None:
    """PNG IHDR에서 (폭, 높이). PNG가 아니면 None."""
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def blocks_sha256(blocks: list[dict]) -> str:
    """C6: 블록 출력 해시(키 정렬·공백 없는 JSON)."""
    return hashlib.sha256(json.dumps(blocks, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def document_id(pdf_bytes: bytes) -> str:
    """제품과 같은 문서 ID(원본 바이트 SHA-256 앞 16자, backend/app/documents.py)."""
    return hashlib.sha256(pdf_bytes).hexdigest()[:16]


def docling_settings() -> dict:
    """실제 변환기 객체에서 읽은 설정(기록용, 값을 바꾸지 않는다)."""
    from app.parser import docling_adapter

    conv = docling_adapter._get_converter()
    opts = None
    try:
        from docling.datamodel.base_models import InputFormat

        opts = conv.format_to_options[InputFormat.PDF].pipeline_options
    except Exception:  # 기록 실패는 값 None으로 남긴다
        pass
    return {
        "do_ocr": getattr(opts, "do_ocr", None),
        "generate_picture_images": getattr(opts, "generate_picture_images", None),
        "segmentInput": "temp PDF with requested pages only (pypdfium2 import_pages)",
        "adapter": "backend/app/parser/docling_adapter.py (unchanged, import only)",
        "blockAssembly": "backend/app/segments.py _build_blocks (unchanged, import only)",
        "hfHubOffline": os.environ.get("HF_HUB_OFFLINE"),
    }


def to_result(doc_id_hash: str, start: int, end: int, parsed, version: str, settings: dict, timings: dict,
              build_blocks) -> tuple[dict, dict[str, bytes]]:
    """ParsedSegment → 계약 결과 JSON(+ 그림 PNG 바이트)."""
    blocks = build_blocks(doc_id_hash, parsed)
    assets = []
    for asset_id, data in sorted(parsed.figure_images.items()):
        size = png_size(data) or (None, None)
        assets.append({"assetId": asset_id, "width": size[0], "height": size[1],
                       "sha256": hashlib.sha256(data).hexdigest()})
    result = {
        "engine": ENGINE,
        "engineVersion": version,
        "settings": settings,
        "documentId": doc_id_hash,
        "startPage": start,
        "endPage": end,
        "inputPages": parsed.input_pages,
        "processedPages": list(parsed.processed_pages),
        "noTextPages": list(parsed.no_text_pages),
        "blocks": blocks,
        "assets": assets,
        "timings": timings,
    }
    return result, dict(parsed.figure_images)


def error_result(doc_id_hash: str | None, start: int, end: int, version: str, settings: dict, code: str,
                 timings: dict) -> dict:
    return {"engine": ENGINE, "engineVersion": version, "settings": settings, "documentId": doc_id_hash,
            "startPage": start, "endPage": end, "inputPages": 0, "processedPages": [], "blocks": [],
            "assets": [], "timings": timings, "error": {"code": code}}


def summary_of(name: str, result: dict) -> dict:
    """증거용 요약: 원문 없이 해시·건수만."""
    kinds = {}
    for b in result["blocks"]:
        kinds[b["kind"]] = kinds.get(b["kind"], 0) + 1
    return {
        "file": name, "documentId": result["documentId"], "startPage": result["startPage"],
        "endPage": result["endPage"], "requestedRange": result.get("requestedRange"),
        "inputPages": result["inputPages"], "processedPages": result["processedPages"],
        "blockCount": len(result["blocks"]), "kinds": kinds, "blocksSha256": blocks_sha256(result["blocks"]),
        "assets": [{"assetId": a["assetId"], "sha256": a["sha256"], "width": a["width"], "height": a["height"]}
                   for a in result["assets"]],
        "error": result.get("error"), "timings": result["timings"],
    }


def run_quality_inputs(adapter, inputs, out_dir: Path, version: str, settings: dict, build_blocks,
                       parse_errors=()) -> list[dict]:
    """입력마다 구간 변환 → 결과 파일. 어댑터 예외는 오류 결과로 남긴다(실패 구간도 파일로 기록)."""
    no_text, parse_failed = parse_errors or (Exception, Exception)
    summaries = []
    for item in inputs:
        pdf = Path(item["pdf"])
        data = pdf.read_bytes()
        did = document_id(data)
        s, e = item["start"], item["end"]
        t0 = time.perf_counter()
        try:
            parsed = adapter.parse(pdf, s, e)
            ms = round((time.perf_counter() - t0) * 1000, 1)
            result, images = to_result(did, s, e, parsed, version, settings, {"parseMs": ms}, build_blocks)
        except no_text:
            result, images = error_result(did, s, e, version, settings, "no_text_layer",
                                          {"parseMs": round((time.perf_counter() - t0) * 1000, 1)}), {}
        except parse_failed:
            result, images = error_result(did, s, e, version, settings, "parse_failed",
                                          {"parseMs": round((time.perf_counter() - t0) * 1000, 1)}), {}
        result["requestedRange"] = [item["requestStart"], item["requestEnd"]]
        name = score.result_name(item["docId"], s, e)
        (out_dir / name).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        if images:
            adir = out_dir / "assets" / name[:-5]
            adir.mkdir(parents=True, exist_ok=True)
            for asset_id, png in images.items():
                (adir / f"{asset_id}.png").write_bytes(png)
        summaries.append(summary_of(name, result))
        print(f"{name}: blocks={len(result['blocks'])} processed={result['processedPages']} "
              f"error={result.get('error')} {result['timings']}", flush=True)
    return summaries


def classify_error_input(data: bytes, adapter, path: Path, start: int, end: int, limit: int, count_pages,
                         api_error, no_text, parse_failed) -> dict:
    """제품 업로드·구간 경로와 같은 순서로 판정(DEC-104: 크기 → 시그니처 → 쪽수, 그다음 구간 변환)."""
    if len(data) > limit:
        return {"stage": "upload", "code": "file_too_large"}
    if not data or b"%PDF-" not in data[:1024]:
        return {"stage": "upload", "code": "unsupported_file"}
    try:
        total = count_pages(data)
    except api_error as e:
        return {"stage": "upload", "code": e.code}
    try:
        parsed = adapter.parse(path, start, min(end, total))
    except no_text:
        return {"stage": "segment", "code": "no_text_layer", "totalPages": total}
    except parse_failed:
        return {"stage": "segment", "code": "parse_failed", "totalPages": total}
    return {"stage": "segment", "code": "ok", "totalPages": total, "processedPages": list(parsed.processed_pages),
            "noTextPages": list(parsed.no_text_pages), "blockCount": len(parsed.blocks),
            "textBlocksOnNoTextPages": sum(1 for b in parsed.blocks if b["page"] in parsed.no_text_pages
                                           and b.get("text"))}


def run_error_inputs(adapter) -> list[dict]:
    """PRD3 K3: 경계 크기 2개·암호화·손상·비PDF·텍스트층 없음·일부 쪽 텍스트층 없음."""
    from app import documents
    from app.parser.base import NoTextLayer, ParseFailed
    from app.upload_limit import MAX_UPLOAD_BYTES

    sys.path.insert(0, str(ROOT / "samples" / "r3" / "tools"))
    from make_boundary import make_boundary  # noqa: E402  (T35 도구, 임시 폴더에만 씀)

    rows = []
    tmp = Path(tempfile.mkdtemp(prefix="t36-boundary-"))
    try:
        inputs = [(p.name, p, 1, 1) for p in make_boundary(tmp)]
        inv = ROOT / "samples" / "invalid"
        inputs += [(f"invalid/{n}", inv / n, 1, 5) for n in
                   ("encrypted.pdf", "corrupt.pdf", "not-a-pdf.pdf", "no-text-layer.pdf")]
        inputs.append(("r3/k3/partial-notext-5p.pdf", ROOT / "samples/r3/k3/partial-notext-5p.pdf", 1, 5))
        for name, path, s, e in inputs:
            data = path.read_bytes()
            t0 = time.perf_counter()
            row = classify_error_input(data, adapter, path, s, e, MAX_UPLOAD_BYTES, documents._count_pages,
                                       documents.ApiError, NoTextLayer, ParseFailed)
            row.update({"input": name, "bytes": len(data), "request": [s, e],
                        "ms": round((time.perf_counter() - t0) * 1000, 1)})
            rows.append(row)
            print(f"K3 {name}: {row}", flush=True)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="T36 server Docling baseline (local, DEC-274)")
    ap.add_argument("--docs", default="", help="쉼표로 구분한 문서 ID(기본: sample-11p + T35 세트)")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--evidence", type=Path, default=DEFAULT_EVIDENCE)
    ap.add_argument("--errors", action="store_true", help="PRD3 K3 오류 입력도 기록")
    ap.add_argument("--check-against", type=Path, help="이전 manifest.json과 블록·그림 해시 비교(C6)")
    args = ap.parse_args(argv)

    from app.parser import docling_adapter
    from app.parser.base import NoTextLayer, ParseFailed
    from app.parser_version import parser_version
    from app.segments import _build_blocks

    version = parser_version()
    t0 = time.perf_counter()
    settings = docling_settings()  # 변환기 1회 생성(초기화 시간 기록)
    init_ms = round((time.perf_counter() - t0) * 1000, 1)
    adapter = docling_adapter.get_adapter()

    # 비교 기준은 출력 폴더를 지우기 전에 읽는다(같은 폴더의 manifest를 넘겨도 된다)
    prev = json.loads(args.check_against.read_text(encoding="utf-8")) if args.check_against else None
    if args.out.exists():
        shutil.rmtree(args.out)
    args.out.mkdir(parents=True)
    args.evidence.mkdir(parents=True, exist_ok=True)

    docs = [d for d in args.docs.split(",") if d] or None
    hashes_before = score.protected_hashes()
    summaries = run_quality_inputs(adapter, score.load_inputs(docs), args.out, version, settings, _build_blocks,
                                   (NoTextLayer, ParseFailed))
    manifest = {"engine": ENGINE, "engineVersion": version, "settings": settings, "converterInitMs": init_ms,
                "results": summaries}
    if args.errors:
        manifest["k3"] = run_error_inputs(adapter)
    manifest["protectedHashesUnchanged"] = hashes_before == score.protected_hashes()
    text = json.dumps(manifest, ensure_ascii=False, indent=1)
    (args.out / "manifest.json").write_text(text, encoding="utf-8")
    run_name = time.strftime("manifest-%Y%m%d-%H%M%S.json")
    (args.evidence / run_name).write_text(text, encoding="utf-8")
    print(f"manifest: {args.out / 'manifest.json'} , evidence: {args.evidence / run_name}")

    if prev is not None:
        diff = compare_manifests(prev, manifest)
        print("reproducible:", not diff, diff)
        return 1 if diff else 0
    return 0


def compare_manifests(prev: dict, cur: dict) -> list[str]:
    """C6: 같은 결과 파일의 blocksSha256·그림 해시가 같은지. 다른 파일 이름 목록을 돌려준다."""
    p = {r["file"]: (r["blocksSha256"], [a["sha256"] for a in r["assets"]]) for r in prev["results"]}
    c = {r["file"]: (r["blocksSha256"], [a["sha256"] for a in r["assets"]]) for r in cur["results"]}
    return sorted(f for f in set(p) | set(c) if p.get(f) != c.get(f))


if __name__ == "__main__":
    sys.exit(main())
