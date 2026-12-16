"""T52 진단기(읽기 전용): 기기 경로 결과·엔진 원본(`--save-raw`)·정답을 읽어 원본 연결 전수(C2), 변경 영향(C4),
남은 미달 진단표(C6, DEC-322), 채점 불변 확인(C7)을 만든다.

- 입력(결과 폴더, `raw/`, 정답 `samples/**`, 원본 PDF, 비교 결과 폴더)은 **읽기만** 한다. 쓰기는 `--out` 폴더 하나뿐이고
  `samples/`·`bench/r3/out/` 아래로는 쓰지 않는다(거절).
- 채점은 `score.py`의 함수를 그대로 부른다(산식 재구현 0). 이 파일은 진단용 출력만 만든다.
- 원본 연결 전수(C2)는 어댑터(`web/adapter.js`)를 import하지 않고 DEC-321 규칙을 이 파일에서 따로 적어 원본에서
  "내야 할 블록"을 다시 만든 뒤 결과 블록과 맞춘다(독립 대조).
- 원인 분류(DEC-322): 어댑터 / 벤치 실행기·래스터 / 채점 구현이 RULES 문장과 다름 / 엔진 규칙 단계(docling.rs) /
  모델 출력(Heron) / 정답·원고 의심 / 미확정. 자동 분류는 아래 `classify_*`의 규칙만 쓰고, 사람이 정한 분류는
  `--classify` JSON(행 키 → {class, action, note})으로 덮는다(`classSource`에 auto|manual).
- 증거에는 해시·건수와 자체 제작 문서(11쪽 샘플·T35 세트) 대조 결과만 둔다. 글은 앞 80자 발췌만.

사용(저장소 루트):
  backend/.venv/bin/python bench/r3/diagnose.py --results bench/r3/out/t52-heron-fp32-webgpu \\
      --before bench/r3/out/heron-fp32-webgpu --server bench/r3/out/server-docling \\
      --raw-reference docs/evidence/diag-captions --out docs/evidence/T52/diagnose/t52-heron-fp32-webgpu
  # C7 채점 불변: 저장 결과를 지금 score.py로 다시 채점해 저장된 score.json과 판정·수치 필드 대조
  backend/.venv/bin/python bench/r3/diagnose.py --rescore-check bench/r3/out/heron-int8-cpu \\
      docs/evidence/T37/e2e/round3/score/heron-int8-cpu/score.json --out docs/evidence/T52/rescore/heron-int8-cpu
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import score  # noqa: E402

# DEC-021 라벨 매핑(서버 `_LABEL_KIND`, 벤치 `LABEL_KIND`와 같은 표). 여기 없는 라벨은 건너뛰고 센다.
LABEL_KIND = {"section_header": "heading", "title": "heading", "text": "paragraph", "paragraph": "paragraph",
              "list_item": "paragraph", "caption": "caption", "picture": "figure"}
CLASSES = ("어댑터", "벤치 실행기·래스터", "채점 구현이 RULES 문장과 다름", "엔진 규칙 단계(docling.rs)",
           "모델 출력(Heron)", "정답·원고 의심", "미확정")
ACTIONS = {"어댑터": "이 작업에서 일반 규칙으로 수정(단위 테스트·재실행)",
           "벤치 실행기·래스터": "이 작업에서 일반 규칙으로 수정(단위 테스트·재실행)",
           "채점 구현이 RULES 문장과 다름": "수정 0, 멈추고 DEC 초안과 함께 보고(DEC-322)",
           "엔진 규칙 단계(docling.rs)": "기록만(T39 입력)",
           "모델 출력(Heron)": "기록만(T39 입력)",
           "정답·원고 의심": "기록만, 정답 변경 0(T39 입력)",
           "미확정": "기록만(시도한 것과 이유 적음, T39 입력)"}
SIZE_TOL_PT = 0.5  # 쪽 크기 비교 허용(pt). bench.js renumberPages의 sizeMismatches와 같은 값
INSIDE_FIG = 0.5  # 글 블록 넓이의 이 비율 이상이 같은 쪽 그림 bbox 안이면 "그림 영역 안"
EXCERPT = 80
WRITE_GUARD = (ROOT / "samples", HERE / "out")


# ---------------------------------------------------------------- 공용

def _read_json(path: Path):
    with open(path, "rb") as f:  # 읽기 모드만
        return json.loads(f.read().decode("utf-8"))


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def excerpt(s: str | None, n: int = EXCERPT) -> str:
    t = score.normalize(s)
    return t if len(t) <= n else t[:n] + "…"


def resolve_ref(doc: dict, ref) -> dict | None:
    m = re.match(r"^#/(\w+)/(\d+)$", str(ref or ""))
    if not m:
        return None
    arr = doc.get(m.group(1))
    i = int(m.group(2))
    return arr[i] if isinstance(arr, list) and 0 <= i < len(arr) else None


def label_of(item: dict | None) -> str:
    return str((item or {}).get("label") or "").split(".")[-1].lower()


def _round4(v: float) -> float:
    """JS `Math.round(clamp(v) * 1e4) / 1e4`와 같은 반올림(양수에서 floor(x + 0.5))."""
    return math.floor(min(1.0, max(0.0, v)) * 1e4 + 0.5) / 1e4


def norm_bbox(bbox: dict | None, width, height) -> list[float] | None:
    """서버 `_norm_bbox`·벤치 `normBbox`와 같은 식(좌상단 원점 0~1)."""
    if not bbox or not width or not height:
        return None
    origin = str(bbox.get("coord_origin") or "BOTTOMLEFT").upper()
    if "TOPLEFT" in origin:
        y0, y1 = bbox["t"] / height, bbox["b"] / height
    else:
        y0, y1 = (height - bbox["t"]) / height, (height - bbox["b"]) / height
    return [_round4(bbox["l"] / width), _round4(y0), _round4(bbox["r"] / width), _round4(y1)]


def raw_page_map(doc: dict, result: dict) -> dict[int, int] | None:
    """원본 쪽 번호 → 결과(원본 PDF) 쪽 번호. 모델 없는 경로는 그대로, 모델 경로는 1..n → 요청 쪽(renumberPages).

    어느 쪽으로도 맞지 않으면 None(쪽 대응 실패로 기록).
    """
    keys = sorted(int(p.get("page_no")) for p in (doc.get("pages") or {}).values() if isinstance(p, dict))
    processed = list(result.get("processedPages") or [])
    raster = list(result.get("rasterPages") or [])
    if keys and keys == processed:
        return {k: k for k in keys}
    target = raster or processed
    if keys == list(range(1, len(target) + 1)) and target:
        return {i + 1: p for i, p in enumerate(target)}
    return None


# ---------------------------------------------------------------- C2: DEC-321 규칙으로 원본에서 내야 할 블록

def walk_items(doc: dict) -> tuple[list[tuple[dict, str]], int]:
    """docling-core iterate_items() 기본값(그룹은 자식만, body 층만, 그림 안으로 내려가지 않음) +
    DEC-321 예외(내보낸 그림 바로 뒤에 그림 직속 자식 중 caption·body 층만, 엔진 children 순서).

    반환: ([(항목, "body"|"pictureChild")], 내지 않은 그림 직속 자식 수). 같은 항목은 한 번만 본다.
    """
    seen: set[int] = set()
    out: list[tuple[dict, str]] = []
    skipped_children = 0

    def picture_children(pic: dict):
        nonlocal skipped_children
        for c in pic.get("children") or []:
            child = resolve_ref(doc, (c or {}).get("$ref"))
            if child is None or id(child) in seen:
                continue
            seen.add(id(child))
            if label_of(child) == "caption" and (child.get("content_layer") or "body") == "body":
                out.append((child, "pictureChild"))
            else:
                skipped_children += 1

    def walk(node: dict | None, is_root: bool):
        if node is None or id(node) in seen:
            return
        seen.add(id(node))
        ref = str(node.get("self_ref") or "")
        is_group = is_root or ref.startswith("#/groups/")
        emitted = not is_group and (node.get("content_layer") or "body") == "body"
        if emitted:
            out.append((node, "body"))
        if not is_root and ref.startswith("#/pictures/"):
            if emitted:
                picture_children(node)
            return
        for c in node.get("children") or []:
            walk(resolve_ref(doc, (c or {}).get("$ref")), False)

    walk(doc.get("body"), True)
    return out, skipped_children


def expected_blocks(doc: dict, page_map: dict[int, int]) -> dict:
    """원본에서 내야 할 블록 목록(어댑터 `toSegment`와 같은 거르기: 라벨·prov·빈 글·bbox)."""
    sizes = {page_map.get(int(p.get("page_no")), int(p.get("page_no"))): p.get("size") or {}
             for p in (doc.get("pages") or {}).values() if isinstance(p, dict)}
    items, skipped_children = walk_items(doc)
    rows, skipped = [], 0
    for item, origin in items:
        kind = LABEL_KIND.get(label_of(item))
        prov = item.get("prov")[0] if isinstance(item.get("prov"), list) and item.get("prov") else None
        if not kind or not prov:
            skipped += 1
            continue
        text = None
        if kind != "figure":
            text = str(item.get("text") or "").strip()
            if not text:
                skipped += 1
                continue
        page = page_map.get(int(prov.get("page_no")), int(prov.get("page_no")))
        size = sizes.get(page) or {}
        bbox = norm_bbox(prov.get("bbox"), size.get("width"), size.get("height"))
        if bbox is None:
            skipped += 1
            continue
        row = {"ref": item.get("self_ref"), "kind": kind, "page": page, "bbox": bbox, "origin": origin,
               "parent": (item.get("parent") or {}).get("$ref"), "label": label_of(item)}
        if text is not None:
            row["text"] = text
        else:
            row["captionRefs"] = [c.get("$ref") for c in item.get("captions") or [] if isinstance(c, dict)]
            row["childRefs"] = [c.get("$ref") for c in item.get("children") or [] if isinstance(c, dict)]
        rows.append(row)
    return {"blocks": rows, "yielded": len(items), "skippedItems": skipped + skipped_children,
            "skippedPictureChildren": skipped_children}


def _same_bbox(a, b) -> bool:
    return a is not None and b is not None and len(a) == len(b) and all(abs(x - y) < 1e-9 for x, y in zip(a, b))


def check_links(doc: dict, result: dict) -> dict:
    """C2: 원본 captions 참조 ↔ 결과 captionBlockId 전수, 블록 수·건너뜀 수 맞춤."""
    page_map = raw_page_map(doc, result)
    if page_map is None:
        return {"pageMapOk": False}
    exp = expected_blocks(doc, page_map)
    blocks = result.get("blocks") or []
    eb = exp["blocks"]
    seq_mismatch = []
    for i, (e, b) in enumerate(zip(eb, blocks)):
        if (e["kind"], e["page"], e.get("text")) != (b.get("kind"), b.get("page"), b.get("text")) \
                or not _same_bbox(e["bbox"], b.get("bbox")):
            seq_mismatch.append(i)
    count_ok = len(eb) == len(blocks)
    # 기대 연결: 그림마다 captions 참조 중 처음으로 "내보낸 캡션 블록이고 아직 다른 그림에 연결되지 않은 것"
    idx_of_ref = {e["ref"]: i for i, e in enumerate(eb)}
    claimed: set[int] = set()
    rows = []
    for i, e in enumerate(eb):
        if e["kind"] != "figure":
            continue
        refs = e.get("captionRefs") or []
        want = None
        claimed_earlier = []
        for r in refs:
            j = idx_of_ref.get(r)
            if j is None or eb[j]["kind"] != "caption":
                continue
            if j in claimed:
                claimed_earlier.append(r)
                continue
            want = j
            claimed.add(j)
            break
        b = blocks[i] if i < len(blocks) else {}
        want_id = blocks[want].get("blockId") if want is not None and want < len(blocks) else None
        got = b.get("captionBlockId")
        back_ok = want is None or (want < len(blocks) and blocks[want].get("figureBlockId") == b.get("blockId"))
        rows.append({"ref": e["ref"], "blockId": b.get("blockId"), "page": e["page"], "captionRefs": refs,
                     "refsOutsideChildren": [r for r in refs if r not in (e.get("childRefs") or [])],
                     "refsNotEmitted": [r for r in refs if r not in idx_of_ref],
                     "claimedByEarlier": claimed_earlier, "expectedCaptionBlockId": want_id,
                     "captionBlockId": got, "ok": got == want_id and back_ok})
    with_refs = [r for r in rows if r["captionRefs"]]
    # 결과에 있는데 기대에 없는 연결(인접 추정 등)도 센다
    extra_links = [b.get("blockId") for i, b in enumerate(blocks) if b.get("kind") == "figure"
                   and b.get("captionBlockId") and (i >= len(eb) or not eb[i].get("captionRefs"))]
    return {
        "pageMapOk": True, "expectedBlocks": len(eb), "outputBlocks": len(blocks), "countOk": count_ok,
        "sequenceMismatch": seq_mismatch[:20], "sequenceOk": count_ok and not seq_mismatch,
        "yielded": exp["yielded"], "expectedSkippedItems": exp["skippedItems"],
        "resultSkippedItems": result.get("skippedItems"),
        "expectedSkippedPictureChildren": exp["skippedPictureChildren"],
        "resultSkippedPictureChildren": result.get("skippedPictureChildren"),
        "skippedOk": result.get("skippedItems") == exp["skippedItems"]
        and result.get("skippedPictureChildren") == exp["skippedPictureChildren"],
        "sumOk": len(blocks) + (result.get("skippedItems") or 0) == exp["yielded"] + exp["skippedPictureChildren"],
        "pictureChildCaptions": sum(1 for e in eb if e["origin"] == "pictureChild"),
        "figures": len(rows), "figuresWithCaptionRefs": len(with_refs),
        "linksOk": sum(1 for r in with_refs if r["ok"]),
        "linksMissing": sum(1 for r in with_refs if r["expectedCaptionBlockId"] and not r["captionBlockId"]),
        "linksWrong": sum(1 for r in with_refs if r["captionBlockId"] and r["captionBlockId"]
                          != r["expectedCaptionBlockId"]),
        "linksUnresolvable": sum(1 for r in with_refs if r["expectedCaptionBlockId"] is None),
        "refsOutsideChildren": sum(len(r["refsOutsideChildren"]) for r in rows),
        "extraLinks": extra_links,
        "linkRows": rows,
        "_expected": eb,
    }


def load_raw(results_dir: Path, name: str) -> tuple[dict | None, dict]:
    p = Path(results_dir) / "raw" / name
    if not p.is_file():
        return None, {"present": False}
    data = p.read_bytes()
    return json.loads(data.decode("utf-8")), {"present": True, "sha256": hashlib.sha256(data).hexdigest(),
                                              "bytes": len(data)}


def reference_raw_hash(ref_dir: Path | None, doc_id: str, requested) -> str | None:
    """`dump_raw.py` 출력(`<docId>__<요청 시작>-<요청 끝>.raw0.json`)의 SHA-256. 없으면 None."""
    if ref_dir is None or not requested:
        return None
    p = Path(ref_dir) / f"{doc_id}__{requested[0]}-{requested[1]}.raw0.json"
    return _sha256_file(p) if p.is_file() else None


def iter_result_files(results_dir: Path, docs=None):
    for doc_id in docs or ("sample-11p",) + score.R3_DOCS:
        key = score.load_answer(doc_id)
        for seg in key["segments"]:
            name = score.result_name(doc_id, seg["start"], seg["end"])
            p = Path(results_dir) / name
            yield doc_id, (seg["start"], seg["end"]), name, (_read_json(p) if p.is_file() else None)


def links_report(results_dir: Path, ref_dir: Path | None = None, docs=None) -> dict:
    rows, expected_cache = [], {}
    for doc_id, seg, name, res in iter_result_files(results_dir, docs):
        raw, info = load_raw(results_dir, name)
        row = {"file": name, "docId": doc_id, "segment": list(seg), "raw": info}
        if res is None or raw is None:
            row["checked"] = False
            rows.append(row)
            continue
        ref_hash = reference_raw_hash(ref_dir, doc_id, res.get("requestedRange"))
        row["referenceSha256"] = ref_hash
        row["referenceHashEqual"] = None if ref_hash is None else ref_hash == info["sha256"]
        chk = check_links(raw, res)
        expected_cache[name] = chk.pop("_expected", None)
        row.update(chk)
        row["checked"] = True
        rows.append(row)
    checked = [r for r in rows if r.get("checked")]
    with_ref = [r for r in checked if r.get("referenceHashEqual") is not None]
    summary = {
        "files": len(rows), "checked": len(checked),
        "rawMissing": [r["file"] for r in rows if not r["raw"].get("present")],
        "allSequenceOk": bool(checked) and all(r.get("sequenceOk") for r in checked),
        "allSkippedOk": bool(checked) and all(r.get("skippedOk") for r in checked),
        "allSumOk": bool(checked) and all(r.get("sumOk") for r in checked),
        "figuresWithCaptionRefs": sum(r.get("figuresWithCaptionRefs", 0) for r in checked),
        "linksOk": sum(r.get("linksOk", 0) for r in checked),
        "linksMissing": sum(r.get("linksMissing", 0) for r in checked),
        "linksWrong": sum(r.get("linksWrong", 0) for r in checked),
        "linksUnresolvable": sum(r.get("linksUnresolvable", 0) for r in checked),
        "refsOutsideChildren": sum(r.get("refsOutsideChildren", 0) for r in checked),
        "extraLinks": sum(len(r.get("extraLinks") or []) for r in checked),
        "referenceCompared": [r["file"] for r in with_ref],
        "referenceHashAllEqual": (all(r["referenceHashEqual"] for r in with_ref) if with_ref else None),
    }
    summary["c2Ok"] = bool(checked) and not summary["rawMissing"] and summary["allSequenceOk"] \
        and summary["allSumOk"] and summary["linksMissing"] == 0 and summary["linksWrong"] == 0 \
        and summary["extraLinks"] == 0
    return {"summary": summary, "rows": rows, "_expected": expected_cache}


# ---------------------------------------------------------------- C4: 변경 영향 대조

_CMP_KEYS = ("kind", "text", "page", "bbox")


def _seq(blocks: list[dict]) -> list[tuple]:
    return [tuple(json.dumps(b.get(k), sort_keys=True) for k in _CMP_KEYS) for b in blocks]


def impact_row(prev: dict | None, cur: dict | None, expected: list[dict] | None) -> dict:
    """같은 결과 파일의 이전(T36·T37)·지금(T52) 블록 시퀀스 비교. 그림 자식에서 나온 캡션 블록을 뺀 나머지가
    이전과 (kind·text·page·bbox) 같은지 본다(blockId·readingOrder 번호 재배정은 비교에서 뺀다)."""
    if prev is None or cur is None:
        return {"compared": False}
    pb, cb = prev.get("blocks") or [], cur.get("blocks") or []
    pinf = (prev.get("inference") or {}).get("outputSha256")
    cinf = (cur.get("inference") or {}).get("outputSha256")
    row = {"compared": True, "prevBlocks": len(pb), "curBlocks": len(cb),
           "inferenceSame": None if not (pinf or cinf) else pinf == cinf,
           "prevInference": (pinf or "")[:16] or None, "curInference": (cinf or "")[:16] or None,
           "blocksIdentical": _seq(pb) == _seq(cb)}
    if expected is not None and len(expected) == len(cb):
        added = [i for i, e in enumerate(expected) if e["origin"] == "pictureChild"]
        rest = [b for i, b in enumerate(cb) if i not in set(added)]
        row["addedPictureChildCaptions"] = len(added)
        row["restEqualPrev"] = _seq(rest) == _seq(pb)
        if not row["restEqualPrev"]:
            ps, rs = _seq(pb), _seq(rest)
            first = next((i for i, (a, b) in enumerate(zip(ps, rs)) if a != b), min(len(ps), len(rs)))
            row["firstDiffIndex"] = first
            row["diffFields"] = sorted({k for a, b in zip(ps, rs) if a != b
                                        for k, x, y in zip(_CMP_KEYS, a, b) if x != y})
            row["lengthDiff"] = len(rs) - len(ps)
    else:
        row["addedPictureChildCaptions"] = None
        row["restEqualPrev"] = None
    if row["blocksIdentical"]:
        row["explanation"] = "블록 시퀀스 동일"
    elif row.get("restEqualPrev"):
        row["explanation"] = "차이는 그림 자식 캡션 블록 추가(+번호 재배정)뿐"
    elif row["inferenceSame"] is False:
        row["explanation"] = "추론 출력 해시가 다름(실행 환경 차이 등): 캡션 외 차이 있음"
    else:
        row["explanation"] = "캡션 외 차이 있음(C6 수정 또는 원인 확인 필요)"
    return row


def impact_report(results_dir: Path, before_dir: Path, expected_cache: dict | None = None, docs=None) -> dict:
    rows = []
    for doc_id, seg, name, cur in iter_result_files(results_dir, docs):
        p = Path(before_dir) / name
        prev = _read_json(p) if p.is_file() else None
        row = {"file": name, **impact_row(prev, cur, (expected_cache or {}).get(name))}
        rows.append(row)
    return {"before": str(before_dir), "rows": rows,
            "summary": {"compared": sum(1 for r in rows if r.get("compared")),
                        "identical": sum(1 for r in rows if r.get("blocksIdentical")),
                        "onlyCaptionsAdded": sum(1 for r in rows if not r.get("blocksIdentical")
                                                 and r.get("restEqualPrev")),
                        "otherDiff": [r["file"] for r in rows if r.get("compared") and not r.get("blocksIdentical")
                                      and not r.get("restEqualPrev")],
                        "inferenceDiff": [r["file"] for r in rows if r.get("inferenceSame") is False]}}


# ---------------------------------------------------------------- C6: 순서쌍

def raster_mismatch_pages(res: dict | None) -> set[int]:
    """모델 경로 결과의 `sizeMismatches`(bench.js renumberPages: 래스터 크기 ≠ 엔진 쪽 크기, 0.5pt 초과)가 있는 쪽."""
    return {int(x.get("page")) for x in (res or {}).get("sizeMismatches") or [] if isinstance(x, dict)
            and str(x.get("page", "")).isdigit()}


RASTER_BASIS = ("모델 경로에서 이 쪽의 래스터 크기 ≠ 엔진 쪽 크기(가로·세로 바뀜, 회전 쪽): 모델이 본 그림 방향과 "
                "엔진 쪽 좌표(텍스트층)가 다를 수 있음 — 래스터 방향 후보, 재실행으로 확인 필요")

def segment_matches(key: dict, res: dict, seg: tuple[int, int]) -> tuple[dict, list[dict]]:
    """score_document와 같은 입력으로 score.match_answer_blocks를 부른다(산식 재구현 0)."""
    s, e = seg
    ans = sorted((b for b in key["blocks"] if s <= b["page"] <= e and b.get("text")), key=lambda b: b["readingOrder"])
    tb = score.text_blocks(res)
    m = score.match_answer_blocks([(b["id"], score.normalize(b["text"])) for b in ans],
                                  [score.normalize(b.get("text")) for b in tb])
    return m, tb


def _side(m: dict | None, tb: list[dict], blocks: list[dict], expected: list[dict] | None) -> dict:
    if not m:
        return {"matched": False}
    out = {"failed": m["failed"], "lcsRatio": round(m["lcs"] / m["len"], 4) if m["len"] else None,
           "candidateStart": m["start"], "candidateCount": m["count"], "pos": list(m["pos"]) if m["pos"] else None}
    if m["pos"]:
        b = tb[m["pos"][0]]
        out.update({"blockId": b.get("blockId"), "page": b.get("page"), "bbox": b.get("bbox"),
                    "kind": b.get("kind"), "text": excerpt(b.get("text"))})
        bi = next((i for i, x in enumerate(blocks) if x is b), None)
        out["blockIndex"] = bi
        if expected is not None and bi is not None and bi < len(expected):
            ex = expected[bi]
            out.update({"rawRef": ex["ref"], "rawParent": ex["parent"], "rawLabel": ex["label"],
                        "rawOrigin": ex["origin"]})
    return out


def _raw_text_hits(raw: dict | None, text: str) -> list[dict]:
    """정답 글(정규화)이 원본 texts 어디에 있는지(LCS ≥ 0.5×len): 층·라벨·부모·내보냈는지 판단용."""
    if raw is None or not text:
        return []
    hits = []
    for t in raw.get("texts") or []:
        o = score.normalize(t.get("text"))
        if not o:
            continue
        l = score.lcs_len(text, o)
        if l >= score.MATCH_FAIL_RATIO * len(text):
            hits.append({"ref": t.get("self_ref"), "label": label_of(t), "layer": t.get("content_layer") or "body",
                         "parent": (t.get("parent") or {}).get("$ref"), "lcsRatio": round(l / len(text), 4)})
    return sorted(hits, key=lambda h: -h["lcsRatio"])[:3]


def classify_order(row: dict, path: str | None) -> tuple[str, str, str]:
    """순서쌍 자동 분류(근거 문장 포함). 판단할 근거가 없으면 미확정과 시도한 것.

    규칙: ① 이 구간 결과가 원본 트리 순회와 다르면 어댑터. ①' 모델 경로에서 앞·뒤 쪽 중 래스터 크기 ≠ 엔진 쪽 크기인
    쪽이 있으면 벤치 실행기·래스터 후보. ② 대응 실패이고 정답 글이 원본에 있는데 내보내지 않은 body
    층 항목이면 어댑터, furniture 층이면 라벨·층 결정(모델 경로=모델 출력, 모델 없는 경로=엔진). 원본에 없으면 엔진·모델
    구분 불가로 미확정. ③ 둘 다 대응되었고 같은 출력 블록 안이면 블록 병합(모델 없는 경로=엔진, 모델 경로는 서버(같은
    가중치)가 맞으면 미확정, 서버도 틀리면 모델 출력). ④ 다른 블록인데 순서가 바뀌었으면 읽기 순서 규칙 단계(엔진).
    """
    model_path = path not in (None, "nomodel")
    if row.get("segmentSequenceOk") is False:
        return "어댑터", "결과 블록 시퀀스가 원본 트리 순회(DEC-321)와 다름", ""
    if model_path and row.get("rasterSizeMismatchPages"):
        return "벤치 실행기·래스터", RASTER_BASIS, ""
    a, b = row["thisPath"]["before"], row["thisPath"]["after"]
    if a.get("failed") or b.get("failed"):
        side = "before" if a.get("failed") else "after"
        hits = row.get("rawHits", {}).get(side) or []
        if hits:
            h = hits[0]
            if h["layer"] != "body":
                cls = "모델 출력(Heron)" if model_path else "엔진 규칙 단계(docling.rs)"
                return cls, f"{side} 정답 글이 원본 {h['ref']}({h['label']}, 층 {h['layer']})에만 있음", ""
            emitted = row.get("emittedRefs") or set()
            if h["ref"] not in emitted:
                return "어댑터", f"{side} 정답 글이 원본 body 층 {h['ref']}({h['label']})에 있는데 블록으로 안 나옴", ""
            return ("미확정", f"{side} 정답 글이 원본 {h['ref']}에 있고 블록으로도 나왔지만 대응 실패(LCS<0.5)",
                    "원본 texts 전수 LCS 대조·내보냄 여부 확인. 블록이 여러 정답 글을 합쳤거나 잘라 낸 것으로 보이나 "
                    "엔진 규칙·모델 영역 중 어느 쪽인지 원본만으로 가를 수 없음")
        return ("미확정", f"{side} 정답 글이 원본 texts 어디에도 LCS≥0.5로 없음",
                "원본 texts 전수 LCS 대조. 글이 원본에서 빠진 이유(텍스트 셀 배정·영역 미검출)를 원본만으로 가를 수 없음")
    if a.get("blockIndex") is not None and a.get("blockIndex") == b.get("blockIndex"):
        basis = "앞·뒤 정답 글이 같은 출력 블록 하나로 합쳐지고 그 안 위치가 뒤바뀜(영역 병합)"
        if not model_path:
            return "엔진 규칙 단계(docling.rs)", basis, ""
        if (row.get("server") or {}).get("ok"):
            return ("미확정", basis, "서버 Docling(같은 Heron 가중치)은 이 쌍을 맞게 나눔 → 가중치 탓으로 단정 못 함. "
                    "후보: 래스터 입력(pdf.js vs pypdfium2)·엔진 영역 후처리·수치 차이(원본만으로 가를 수 없음)")
        return "모델 출력(Heron)", basis + "; 서버 Docling(같은 가중치)도 이 쌍이 틀림", ""
    return "엔진 규칙 단계(docling.rs)", "앞·뒤가 다른 출력 블록으로 대응되었고 출력 순서가 정답과 반대(읽기 순서 단계)", ""


def order_rows(doc_id: str, key: dict, results: dict, server: dict | None, raws: dict, expected: dict,
               seq_ok: dict, path: str | None) -> list[dict]:
    rows = []
    cache, scache = {}, {}
    for p in key.get("orderPairs") or []:
        seg = tuple(p["segment"])
        res = results.get(seg)
        if res is None or score.is_failed_result(res):
            continue
        if seg not in cache:
            cache[seg] = segment_matches(key, res, seg)
        m, tb = cache[seg]
        a, b = m.get(p["before"]), m.get(p["after"])
        ok = bool(a and b and not a["failed"] and not b["failed"] and a["pos"] and b["pos"] and a["pos"] < b["pos"])
        if ok:
            continue
        name = score.result_name(doc_id, *seg)
        exp = expected.get(name)
        ans = {x["id"]: x for x in key["blocks"]}
        row = {"key": f"order:{doc_id}:{p['before']}>{p['after']}", "docId": doc_id, "segment": list(seg),
               "before": p["before"], "after": p["after"], "type": p["type"],
               "answer": {k: {"page": ans[i]["page"], "column": ans[i].get("column"), "kind": ans[i]["kind"]}
                          for k, i in (("before", p["before"]), ("after", p["after"]))},
               "thisPath": {"before": _side(a, tb, res["blocks"], exp), "after": _side(b, tb, res["blocks"], exp)},
               "segmentSequenceOk": seq_ok.get(name)}
        raw = raws.get(name)
        if raw is not None:
            row["rawHits"] = {k: _raw_text_hits(raw, score.normalize(ans[i]["text"]))
                              for k, i in (("before", p["before"]), ("after", p["after"]))}
            row["emittedRefs"] = {e["ref"] for e in exp} if exp else set()
        sres = (server or {}).get(seg)
        if sres is not None and not score.is_failed_result(sres):
            if seg not in scache:
                scache[seg] = segment_matches(key, sres, seg)
            sm, stb = scache[seg]
            sa, sb = sm.get(p["before"]), sm.get(p["after"])
            row["server"] = {"ok": bool(sa and sb and not sa["failed"] and not sb["failed"] and sa["pos"]
                                        and sb["pos"] and sa["pos"] < sb["pos"]),
                             "before": _side(sa, stb, sres["blocks"], None),
                             "after": _side(sb, stb, sres["blocks"], None)}
        row["rasterSizeMismatchPages"] = sorted(raster_mismatch_pages(res) & {
            ans[p["before"]]["page"], ans[p["after"]]["page"]})
        cls, basis, tried = classify_order(row, path)
        row.pop("emittedRefs", None)
        if row.get("server", {}).get("ok") and cls not in ("어댑터", "미확정"):
            basis += "; 서버 Docling(같은 Heron 가중치)은 이 쌍이 맞음"
        row.update({"autoClass": cls, "basis": basis, "tried": tried})
        rows.append(row)
    return rows


# ---------------------------------------------------------------- C6: 그림 비율

def pdf_page_info(doc_id: str) -> dict[int, dict]:
    """원본 PDF 쪽 크기·MediaBox·CropBox·회전(pypdfium2, 파서 아님, 읽기만)."""
    import pypdfium2 as pdfium  # 지연 import

    pdf = pdfium.PdfDocument(score._read_bytes(score.pdf_path(doc_id)))
    try:
        out = {}
        for i in range(len(pdf)):
            pg = pdf[i]
            out[i + 1] = {"sizePt": list(pg.get_size()), "mediaBox": list(pg.get_mediabox()),
                          "cropBox": list(pg.get_cropbox()), "rotation": pg.get_rotation()}
            pg.close()
        return out
    finally:
        pdf.close()


def _raw_picture(raw: dict | None, page_map: dict | None, page: int, nth: int) -> dict | None:
    """원본 pictures 중 (결과 쪽) page의 nth번째(body 순회 순서) 그림."""
    if raw is None or page_map is None:
        return None
    items, _ = walk_items(raw)
    pics = [it for it, origin in items if label_of(it) == "picture" and it.get("prov")
            and page_map.get(int(it["prov"][0]["page_no"])) == page]
    return pics[nth] if nth < len(pics) else None


def classify_aspect(row: dict) -> tuple[str, str, str]:
    """그림 비율 자동 분류.

    규칙: ① 엔진 쪽 크기가 보이는 쪽 크기(정답 displaySizePt)와 다르거나 쪽이 회전되어 있으면 정규화 의심 → 어댑터.
    ② 원본 bbox(pt)로 잰 비율이 결과 좌표 비율과 다르면(1e-3 넘게) 어댑터 정규화 의심 → 어댑터.
    ③ 쪽 크기·정규화가 맞고 원본 bbox(pt) 비율 자체가 정답과 1% 넘게 다르면 엔진이 낸 그림 영역 → 모델 경로는
    미확정(영역은 모델 출력과 엔진 후처리를 거침), 서버도 같은 그림이 미달이면 근거로 적는다.
    """
    if row.get("pageSizeMatchesDisplay") is False or (row.get("pdfRotation") or 0) != 0:
        return "어댑터", "엔진 쪽 크기 ≠ 보이는 쪽 크기 또는 회전 쪽(정규화 기준 의심)", ""
    if row.get("rawAspectPt") is not None and row.get("aspectBbox") is not None \
            and abs(row["rawAspectPt"] - row["aspectBbox"]) / row["rawAspectPt"] > 1e-3:
        return "어댑터", "원본 bbox(pt) 비율과 결과 좌표 비율이 다름(정규화 손실)", ""
    tried = ("엔진 쪽 크기 = 정답 displaySizePt(±0.5pt)·회전 0 확인, 원본 bbox(pt) 비율 = 결과 좌표 비율 확인 → "
             "어댑터·정규화 원인 아님. 그림 영역 경계는 엔진(모델 영역 + 규칙 후처리) 출력이라 원본만으로 "
             "모델·엔진을 가를 수 없음")
    srv = row.get("server") or {}
    basis = "원본 bbox(pt) 자체의 비율이 정답과 다름(그림 영역 경계)"
    if srv.get("aspectErrBbox") is not None and srv["aspectErrBbox"] > score.ASPECT_TOL:
        basis += f"; 서버 Docling도 같은 그림 좌표 비율 미달(오차 {srv['aspectErrBbox']:.4f})"
    elif srv:
        basis += "; 서버 Docling은 같은 그림 좌표 비율 통과"
    return "미확정", basis, tried


def aspect_rows(doc_id: str, key: dict, fig_rows: list[dict], results: dict, raws: dict,
                server_rows: dict | None) -> list[dict]:
    disp = {p["page"]: p.get("displaySizePt") for p in key.get("pages", [])}
    rot = {p["page"]: p.get("rotate") for p in key.get("pages", [])}
    info = None
    out = []
    for r in fig_rows:
        if r.get("aspectOk") or not r.get("figureFound"):
            continue
        if info is None:
            info = pdf_page_info(doc_id)
        page = r["page"]
        seg = next(((s, e) for (s, e) in results if s <= page <= e), None)
        res = results.get(seg) or {}
        name = score.result_name(doc_id, *seg) if seg else None
        raw = raws.get(name)
        pm = raw_page_map(raw, res) if raw is not None else None
        same_page = [b for b in key["blocks"] if b["kind"] == "figure" and b["page"] == page]
        fp_id = next((fp["figureBlockId"] for fp in key["figurePairs"] if fp["figureKey"] == r["figureKey"]), None)
        nth = [b["id"] for b in same_page].index(fp_id) if fp_id in [b["id"] for b in same_page] else 0
        pic = _raw_picture(raw, pm, page, nth)
        engine_size = None
        if raw is not None and pm is not None:
            for p in (raw.get("pages") or {}).values():
                if pm.get(int(p.get("page_no"))) == page:
                    engine_size = [p.get("size", {}).get("width"), p.get("size", {}).get("height")]
        want_disp = disp.get(page) or (info.get(page, {}).get("sizePt"))
        row = {"key": f"aspect:{r['figureKey']}", "docId": doc_id, "figureKey": r["figureKey"], "page": page,
               "aspectWant": r["aspectWant"], "aspectBbox": r["aspectBbox"], "aspectErrBbox": r["aspectErrBbox"],
               "aspectPixels": r["aspectPixels"], "aspectErrPixels": r["aspectErrPixels"],
               "displaySizePt": want_disp, "answerRotate": rot.get(page), "engineSizePt": engine_size,
               "pdf": info.get(page), "pdfRotation": (info.get(page) or {}).get("rotation"),
               "rasterSizeMismatch": page in raster_mismatch_pages(res)}
        row["pageSizeMatchesDisplay"] = (None if not engine_size or not want_disp else
                                         all(abs(a - b) <= SIZE_TOL_PT for a, b in zip(engine_size, want_disp)))
        if pic is not None:
            bb = pic["prov"][0].get("bbox") or {}
            w, h = bb.get("r", 0) - bb.get("l", 0), abs(bb.get("t", 0) - bb.get("b", 0))
            row["rawBboxPt"] = {k: bb.get(k) for k in ("l", "t", "r", "b", "coord_origin")}
            row["rawAspectPt"] = w / h if h else None
            img = pic.get("image") or {}
            isz = img.get("size") or {}
            row["imageSize"] = [isz.get("width"), isz.get("height")]
            row["imageDpi"] = img.get("dpi")
            if isz.get("width") and isz.get("height") and row["rawAspectPt"]:
                ia = isz["width"] / isz["height"]
                row["imageAspect"] = ia
                row["bboxVsImageRelDiff"] = abs(row["rawAspectPt"] - ia) / ia
        sr = (server_rows or {}).get(r["figureKey"])
        if sr:
            row["server"] = {k: sr.get(k) for k in ("aspectBbox", "aspectErrBbox", "aspectPixels", "aspectErrPixels",
                                                     "aspectOk")}
        cls, basis, tried = classify_aspect(row)
        row.update({"autoClass": cls, "basis": basis, "tried": tried})
        out.append(row)
    return out


# ---------------------------------------------------------------- C6: 생성 의심

def page_text_layer(doc_id: str) -> dict[int, str]:
    """원본 PDF 쪽별 텍스트층(pypdfium2 추출, 정규화). 파서 아님, 읽기만."""
    import pypdfium2 as pdfium  # 지연 import

    pdf = pdfium.PdfDocument(score._read_bytes(score.pdf_path(doc_id)))
    try:
        out = {}
        for i in range(len(pdf)):
            pg = pdf[i]
            tp = pg.get_textpage()
            out[i + 1] = score.normalize(tp.get_text_range())
            tp.close()
            pg.close()
        return out
    finally:
        pdf.close()


def _overlap_ratio(a, b) -> float:
    """a 넓이 중 b 안에 든 비율(둘 다 [x0,y0,x1,y1])."""
    if not a or not b:
        return 0.0
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    area = (a[2] - a[0]) * (a[3] - a[1])
    return ix * iy / area if area > 0 else 0.0


def _best_ref(o: str, ans: list[tuple[str, str]], uns: list[tuple[str, str]]) -> dict:
    best = {"cov": 0.0, "ids": [], "text": ""}
    for k in range(len(ans)):
        for m in (1, 2, 3):
            if k + m > len(ans):
                break
            t = score._join([x[1] for x in ans[k:k + m]])
            c = score.lcs_len(o, t) / len(o) if o else 1.0
            if c > best["cov"]:
                best = {"cov": round(c, 4), "ids": [x[0] for x in ans[k:k + m]], "text": excerpt(t)}
    for uid, t in uns:
        c = score.lcs_len(o, t) / len(o) if o else 1.0
        if c > best["cov"]:
            best = {"cov": round(c, 4), "ids": [uid], "text": excerpt(t)}
    return best


def merged_window(o: str, ans: list[tuple[str, str]], max_join: int = 12) -> dict | None:
    """덮임률 ≥ 0.9가 되는 가장 짧은 이어진 정답 블록 창(§9 후보는 3개까지라 4개 이상 병합이면 생성 의심이 된다)."""
    for m in range(1, max_join + 1):
        best = None
        for k in range(0, len(ans) - m + 1):
            t = score._join([x[1] for x in ans[k:k + m]])
            c = score.lcs_len(o, t) / len(o) if o else 1.0
            if c >= score.GEN_COV and (best is None or c > best["cov"]):
                best = {"blocks": m, "ids": [x[0] for x in ans[k:k + m]], "cov": round(c, 4)}
        if best:
            return best
    return None


def classify_suspect(row: dict, path: str | None) -> tuple[str, str, str]:
    """생성 의심 자동 분류(상태는 늘 판정 보류, RULES §9 사람 대조는 T39).

    규칙: 모델 경로에서 그 쪽 래스터 크기 ≠ 엔진 쪽 크기면 래스터 방향 후보. 텍스트층 덮임률 ≥ 0.9이고 정답 4개 이상을
    한 블록으로 합쳤으면 병합(모델 없는 경로=엔진, 모델 경로는 서버가 나눴으면 미확정, 서버도 합쳤으면 모델 출력).
    텍스트층 덮임률 ≥ 0.9이고 블록이 같은 쪽 출력 그림 안(넓이 50% 이상)이면 그림 안 글이 본문 블록으로 나온 것
    (모델 경로=모델 출력, 모델 없는 경로=엔진). 텍스트층에 있지만 그림 밖이면 정답 밖 원문 글자로 미확정(정답·원고
    의심 후보), 텍스트층에도 없으면 미확정(사람 대조 대상).
    """
    model_path = path not in (None, "nomodel")
    tl = row.get("textLayerCov")
    if model_path and row.get("rasterSizeMismatch"):
        return "벤치 실행기·래스터", RASTER_BASIS, ""
    mw = row.get("mergedWindow")
    if tl is not None and tl >= score.GEN_COV and mw and mw["blocks"] > 3:
        basis = f"원본 텍스트층에 있는 글이고 정답 블록 {mw['blocks']}개를 한 블록으로 합침(§9 후보는 3개까지)"
        if not model_path:
            return "엔진 규칙 단계(docling.rs)", basis, ""
        if row.get("serverBestCov") is not None and row["serverBestCov"] < score.GEN_COV:
            return ("미확정", basis, "서버 Docling(같은 Heron 가중치)은 이 글을 나눠 냄 → 가중치 탓으로 단정 못 함. 후보: "
                    "래스터 입력·엔진 영역 후처리·수치 차이(원본만으로 가를 수 없음)")
        return "모델 출력(Heron)", basis + "; 서버 Docling도 한 블록으로 냄", ""
    if tl is not None and tl >= score.GEN_COV:
        if row.get("insideFigure"):
            return ("모델 출력(Heron)" if model_path else "엔진 규칙 단계(docling.rs)",
                    "원본 텍스트층에 있는 글(덮임률 ≥ 0.9)이고 같은 쪽 출력 그림 영역 안 → 그림 안 글이 본문 블록으로 나옴", "")
        return ("미확정", "원본 텍스트층에 있는 글(덮임률 ≥ 0.9)이지만 정답 블록 밖이고 그림 영역 밖",
                "텍스트층 대조·그림 영역 겹침·정답 1~3블록·미지원 요소 대조. 원고에 없는 위치(머리글·그림 근처 글 등)인지 "
                "사람 대조가 필요(정답·원고 의심 후보)")
    return ("미확정", "원본 텍스트층에도 덮임률 0.9 미만",
            "텍스트층 대조·정답 1~3블록·미지원 요소 대조. 원본에 없는 글일 수 있어 사람 대조 필요(RULES §9)")


def suspect_rows(doc_id: str, key: dict, suspects: list[dict], results: dict, raws: dict, expected: dict,
                 server: dict | None, path: str | None) -> list[dict]:
    if not suspects:
        return []
    layer = page_text_layer(doc_id)
    rows = []
    for s in suspects:
        seg = tuple(s["segment"])
        res = results.get(seg) or {}
        tb = score.text_blocks(res)
        b = tb[s["outIndex"]]
        o = score.normalize(b.get("text"))
        ans = [(x["id"], score.normalize(x["text"])) for x in sorted(key["blocks"], key=lambda x: x["readingOrder"])
               if seg[0] <= x["page"] <= seg[1] and x.get("text")]
        uns = [(u["id"], score._join(u["texts"])) for u in key.get("unsupported", []) if seg[0] <= u["page"] <= seg[1]]
        page = b.get("page")
        pl = layer.get(page, "")
        figs = [x.get("bbox") for x in res.get("blocks", []) if x.get("kind") == "figure" and x.get("page") == page]
        inside = max((_overlap_ratio(b.get("bbox"), f) for f in figs), default=0.0)
        name = score.result_name(doc_id, *seg)
        exp = expected.get(name)
        bi = next((i for i, x in enumerate(res.get("blocks", [])) if x is b), None)
        row = {"key": f"suspect:{doc_id}:{seg[0]}-{seg[1]}:{s['outIndex']}", "docId": doc_id, "segment": list(seg),
               "outIndex": s["outIndex"], "blockId": b.get("blockId"), "page": page, "bbox": b.get("bbox"),
               "kind": b.get("kind"), "chars": len(o), "cov": s["cov"], "text": excerpt(o),
               "textSha256": hashlib.sha256(o.encode("utf-8")).hexdigest()[:16],
               "bestAnswer": _best_ref(o, ans, uns),
               "textLayerCov": round(score.lcs_len(o, pl) / len(o), 4) if o else None,
               "textLayerCovSquash": (round(score.lcs_len(o.replace(" ", ""), pl.replace(" ", ""))
                                            / len(o.replace(" ", "")), 4) if o.replace(" ", "") else None),
               "insideFigureRatio": round(inside, 4), "insideFigure": inside >= INSIDE_FIG,
               "mergedWindow": merged_window(o, ans), "rasterSizeMismatch": page in raster_mismatch_pages(res),
               "status": "판정 보류(사람 대조는 T39, RULES §9)"}
        if exp is not None and bi is not None and bi < len(exp):
            row.update({"rawRef": exp[bi]["ref"], "rawParent": exp[bi]["parent"], "rawLabel": exp[bi]["label"]})
        sres = (server or {}).get(seg)
        if sres is not None and not score.is_failed_result(sres):
            souts = [score.normalize(x.get("text")) for x in score.text_blocks(sres)]
            row["serverBestCov"] = round(max((score.lcs_len(o, t) / len(o) for t in souts if t), default=0.0), 4) \
                if o else None
        cls, basis, tried = classify_suspect(row, path)
        row.update({"autoClass": cls, "basis": basis, "tried": tried})
        rows.append(row)
    return rows


# ---------------------------------------------------------------- 진단표 조립

def _load_dir(results_dir: Path | None, doc_id: str, key: dict) -> dict | None:
    return score.load_results(results_dir, doc_id, key) if results_dir else None


def apply_overrides(rows: list[dict], overrides: dict) -> None:
    for r in rows:
        o = overrides.get(r["key"])
        if o:
            cls = o.get("class")
            if cls not in CLASSES:
                raise ValueError(f"{r['key']}: 분류 {cls!r}는 DEC-322 목록에 없음")
            r.update({"class": cls, "classSource": "manual", "action": o.get("action") or ACTIONS[cls],
                      "note": o.get("note"), "evidence": o.get("evidence")})
        else:
            r.update({"class": r["autoClass"], "classSource": "auto", "action": ACTIONS[r["autoClass"]]})


def diagnose(results_dir: Path, server_dir: Path | None = None, docs=None, overrides: dict | None = None,
             expected: dict | None = None, seq_ok: dict | None = None) -> dict:
    scored = score.score_dir(results_dir, docs)
    path = (scored.get("run") or {}).get("pathInfo", {}) or {}
    path = path.get("path")
    srv_scored = score.score_dir(server_dir, docs) if server_dir else None
    order, aspect, suspects = [], [], []
    for doc_id in docs or ("sample-11p",) + score.R3_DOCS:
        key = score.load_answer(doc_id)
        res = score.load_results(results_dir, doc_id, key)
        srv = _load_dir(server_dir, doc_id, key)
        raws = {}
        for seg in key["segments"]:
            name = score.result_name(doc_id, seg["start"], seg["end"])
            raws[name], _ = load_raw(results_dir, name)
        if doc_id == "sample-11p":
            d = scored["sample11p"]
            sd = (srv_scored or {}).get("sample11p")
        else:
            d = next(x for x in scored["documents"] if x["docId"] == doc_id)
            sd = next((x for x in (srv_scored or {}).get("documents") or [] if x["docId"] == doc_id), None)
            order += order_rows(doc_id, key, res, srv, raws, expected or {}, seq_ok or {}, path)
        srows = {r["figureKey"]: r for r in (sd or {}).get("figureRows") or []}
        if doc_id == "sample-11p":
            src = score.source_aspects_11p()
            key = {**key, "pages": [{"page": p, "displaySizePt": list(v)} for p, v in src["sizes"].items()]}
        aspect += aspect_rows(doc_id, key, d["figureRows"], res, raws, srows)
        suspects += suspect_rows(doc_id, key, d["generationSuspects"], res, raws, expected or {}, srv, path)
    rows = order + aspect + suspects
    apply_overrides(rows, overrides or {})
    counts: dict[str, int] = {}
    for r in rows:
        counts[r["class"]] = counts.get(r["class"], 0) + 1
    return {"results": str(results_dir), "path": path, "server": str(server_dir) if server_dir else None,
            "order": order, "aspect": aspect, "suspects": suspects, "classCounts": counts,
            "fixRequired": [r["key"] for r in rows if r["class"] in ("어댑터", "벤치 실행기·래스터")],
            "scoringSuspect": [r["key"] for r in rows if r["class"] == "채점 구현이 RULES 문장과 다름"],
            "serverScore": ({d["docId"]: {"orderAccuracy": d["orderAccuracy"], "recall": d["recall"],
                                          "status": d["status"]} for d in srv_scored["documents"]}
                            if srv_scored else None)}


# ---------------------------------------------------------------- C7: 채점 불변

def compare_scores(stored, new, path: str = "") -> list[str]:
    """저장된 score.json의 키만 따라가며 값이 같은지(판정·수치 필드). 다른 경로 목록을 돌려준다.
    저장본에 없는 키(진단용 새 필드)는 비교하지 않는다. 수치는 반올림 없이 그대로 같아야 한다.

    실행 환경 값(`protectedHashes*`)은 뺀다(작업 전후 해시 대조라 실행마다 같아야 하지만 판정 필드가 아님).
    """
    if path in ("protectedHashes", "protectedHashesUnchanged"):
        return []
    if isinstance(stored, dict):
        if not isinstance(new, dict):
            return [path or "/"]
        out = []
        for k, v in stored.items():
            if k not in new:
                out.append(f"{path}/{k} (없음)")
                continue
            out += compare_scores(v, new[k], f"{path}/{k}" if path else k)
        return out
    if isinstance(stored, list):
        if not isinstance(new, list) or len(stored) != len(new):
            return [f"{path} (길이)"]
        out = []
        for i, (a, b) in enumerate(zip(stored, new)):
            out += compare_scores(a, b, f"{path}[{i}]")
        return out
    return [] if stored == new else [path]


def rescore_check(results_dir: Path, stored_score: Path) -> dict:
    stored = _read_json(stored_score)
    docs = ["sample-11p"] if stored.get("sample11p") else []
    docs += [d["docId"] for d in stored.get("documents") or []]
    new = score.score_dir(results_dir, docs or None)
    diff = compare_scores({k: v for k, v in stored.items() if k not in ("protectedHashes", "protectedHashesUnchanged")},
                          new)
    return {"results": str(results_dir), "stored": str(stored_score), "docs": docs, "same": not diff,
            "differences": diff[:50], "differenceCount": len(diff)}


# ---------------------------------------------------------------- 출력

def _md_cell(v) -> str:
    s = "—" if v is None else (f"{v:.4f}" if isinstance(v, float) else str(v))
    return s.replace("|", "\\|").replace("\n", " ")


def render_markdown(rep: dict) -> str:
    L = [f"# T52 진단 — {rep.get('results')}", "",
         "읽기 전용 진단(DEC-322). 채점은 `score.py` 그대로, 분류는 자동 규칙(`diagnose.py` classify_*) 또는 "
         "사람 분류(`--classify`, classSource=manual). 생성 의심의 RULES §9 판정은 T39(판정 보류 유지).", ""]
    lk = rep.get("links")
    if lk:
        s = lk["summary"]
        L += ["## C2 원본 연결 전수", "",
              f"- 결과 {s['files']}개 중 원본 대조 {s['checked']}개, 원본 없음 {s['rawMissing'] or '없음'}",
              f"- 블록 시퀀스 = 원본 규칙(DEC-321) 전부 {s['allSequenceOk']}, 건너뜀 수 일치 {s['allSkippedOk']}, "
              f"블록+건너뜀 = 순회 항목+그림 자식 건너뜀 {s['allSumOk']}",
              f"- captions 참조가 있는 그림 {s['figuresWithCaptionRefs']}: 연결 맞음 {s['linksOk']}, 누락 "
              f"{s['linksMissing']}, 오연결 {s['linksWrong']}, 참조 대상이 블록이 아님 {s['linksUnresolvable']}, "
              f"참조 없는 연결 {s['extraLinks']}, 그림 children 밖 참조 {s['refsOutsideChildren']}",
              f"- dump_raw.py 원본과 해시 대조: {s['referenceCompared'] or '없음'} → 모두 같음 "
              f"{s['referenceHashAllEqual']}", f"- C2 판정 입력: {s['c2Ok']}", "",
              "| 결과 | 원본 SHA-256(앞 16) | 기대/출력 블록 | 그림 자식 캡션 | 건너뜀(기대/결과) | 그림 자식 건너뜀 | "
              "참조 그림 | 연결 맞음 | 시퀀스 | 기준 해시 같음 |", "|---|---|---|---|---|---|---|---|---|---|"]
        for r in lk["rows"]:
            if not r.get("checked"):
                L.append(f"| {r['file']} | 원본 없음 | — | — | — | — | — | — | — | — |")
                continue
            L.append(f"| {r['file']} | {r['raw']['sha256'][:16]} | {r['expectedBlocks']}/{r['outputBlocks']} | "
                     f"{r['pictureChildCaptions']} | {r['expectedSkippedItems']}/{r['resultSkippedItems']} | "
                     f"{r['expectedSkippedPictureChildren']}/{r['resultSkippedPictureChildren']} | "
                     f"{r['figuresWithCaptionRefs']} | {r['linksOk']} | {r['sequenceOk']} | "
                     f"{_md_cell(r.get('referenceHashEqual'))} |")
        L.append("")
    im = rep.get("impact")
    if im:
        s = im["summary"]
        L += [f"## C4 변경 영향 (이전: {im['before']})", "",
              f"- 비교 {s['compared']}, 동일 {s['identical']}, 캡션 추가뿐 {s['onlyCaptionsAdded']}, "
              f"그 밖 차이 {s['otherDiff'] or '없음'}, 추론 해시 다름 {s['inferenceDiff'] or '없음'}", "",
              "| 결과 | 이전/지금 블록 | 추가 캡션 | 캡션 뺀 나머지 = 이전 | 추론 해시 같음 | 설명 |",
              "|---|---|---|---|---|---|"]
        for r in im["rows"]:
            if not r.get("compared"):
                L.append(f"| {r['file']} | 비교 못 함 | — | — | — | — |")
                continue
            L.append(f"| {r['file']} | {r['prevBlocks']}/{r['curBlocks']} | {_md_cell(r.get('addedPictureChildCaptions'))} | "
                     f"{_md_cell(r.get('restEqualPrev'))} | {_md_cell(r.get('inferenceSame'))} | "
                     f"{r['explanation']}"
                     + (f" (첫 차이 {r.get('firstDiffIndex')}, 필드 {r.get('diffFields')}, 길이 차 {r.get('lengthDiff')})"
                        if r.get('restEqualPrev') is False else "") + " |")
        L.append("")
    dg = rep.get("diagnosis")
    if dg:
        L += ["## C6 남은 미달 진단", "", f"- 경로: {dg.get('path')}, 서버 비교: {dg.get('server') or '없음'}",
              f"- 분류 수: {dg['classCounts'] or '없음'}", f"- 고칠 대상(어댑터·벤치): {dg['fixRequired'] or '없음'}",
              f"- 채점 구현 의심: {dg['scoringSuspect'] or '없음'}", ""]
        if dg.get("serverScore"):
            L += ["서버 기준선 현재 값(이 진단에 쓴 서버 결과를 지금 score.py로 채점): " + ", ".join(
                f"{k} 순서쌍 {score._pct(v['orderAccuracy'])}" for k, v in dg["serverScore"].items()), ""]
        L += ["### 순서쌍 (틀린 쌍 전부)", "",
              "| 행 키 | 유형 | 앞(위치·블록·쪽) | 뒤(위치·블록·쪽) | 대응 실패 | 래스터≠엔진 쪽 | 서버 | 분류 | 근거 | 조치 | 시도한 것 |",
              "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in dg["order"]:
            a, b = r["thisPath"]["before"], r["thisPath"]["after"]
            L.append(f"| {r['key']} | {r['type']} | {a.get('pos')}·{a.get('blockId')}·p{a.get('page')} | "
                     f"{b.get('pos')}·{b.get('blockId')}·p{b.get('page')} | "
                     f"{a.get('failed')}/{b.get('failed')} | {r.get('rasterSizeMismatchPages') or '—'} | "
                     f"{_md_cell((r.get('server') or {}).get('ok'))} | "
                     f"{r['class']}({r['classSource']}) | {_md_cell(r['basis'])} | {r['action']} | "
                     f"{_md_cell(r.get('note') or r.get('tried') or '')} |")
        L += ["", "### 그림 비율 (미달 그림 전부)", "",
              "| 행 키 | 정답 | 좌표 비율(오차) | 픽셀 비율(오차) | 원본 bbox pt 비율 | 엔진 쪽 크기 | 보이는 쪽 | 회전 | "
              "래스터≠엔진 쪽 | bbox↔이미지 차 | 서버 좌표 오차 | 분류 | 근거 | 조치 | 시도한 것 |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in dg["aspect"]:
            L.append(f"| {r['key']} | {_md_cell(r['aspectWant'])} | {_md_cell(r['aspectBbox'])}({_md_cell(r['aspectErrBbox'])}) | "
                     f"{_md_cell(r['aspectPixels'])}({_md_cell(r['aspectErrPixels'])}) | {_md_cell(r.get('rawAspectPt'))} | "
                     f"{_md_cell(r.get('engineSizePt'))} | {_md_cell(r.get('displaySizePt'))} | "
                     f"{_md_cell(r.get('pdfRotation'))} | {r.get('rasterSizeMismatch')} | "
                     f"{_md_cell(r.get('bboxVsImageRelDiff'))} | "
                     f"{_md_cell((r.get('server') or {}).get('aspectErrBbox'))} | {r['class']}({r['classSource']}) | "
                     f"{_md_cell(r['basis'])} | {r['action']} | {_md_cell(r.get('note') or r.get('tried') or '')} |")
        L += ["", "### 생성 의심 (블록 전부, 상태 판정 보류)", "",
              "| 행 키 | 쪽 | 글(앞 80자) | 덮임률 | 가장 가까운 정답 | 병합 창(블록 수) | 텍스트층 덮임률 | 그림 안 | 래스터≠엔진 쪽 | "
              "서버 최고 덮임률 | 분류 | 근거 | 조치 | 시도한 것 |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in dg["suspects"]:
            L.append(f"| {r['key']} | {r['page']} | {_md_cell(r['text'])} | {r['cov']} | "
                     f"{_md_cell(r['bestAnswer']['ids'])} {r['bestAnswer']['cov']} | "
                     f"{_md_cell((r.get('mergedWindow') or {}).get('blocks'))} | {_md_cell(r['textLayerCov'])} | "
                     f"{r['insideFigure']}({r['insideFigureRatio']}) | {r.get('rasterSizeMismatch')} | "
                     f"{_md_cell(r.get('serverBestCov'))} | "
                     f"{r['class']}({r['classSource']}) | {_md_cell(r['basis'])} | {r['action']} | "
                     f"{_md_cell(r.get('note') or r.get('tried') or '')} |")
        L.append("")
    return "\n".join(L)


def _guard_out(out: Path) -> None:
    o = out.resolve()
    for g in WRITE_GUARD:
        if o == g.resolve() or g.resolve() in o.parents:
            raise SystemExit(f"--out {out}: {g} 아래에는 쓰지 않는다(읽기 전용 입력)")


def _json_default(o):
    if isinstance(o, set):
        return sorted(o)
    raise TypeError(type(o))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="T52 진단기(읽기 전용)")
    ap.add_argument("--results", type=Path, help="결과 폴더(raw/ 포함이면 C2 원본 대조)")
    ap.add_argument("--before", type=Path, help="C4: 이전 결과 폴더(T36·T37)")
    ap.add_argument("--server", type=Path, help="서버 Docling 결과 폴더(대조용)")
    ap.add_argument("--raw-reference", type=Path, help="dump_raw.py 원본 폴더(<doc>__<요청>.raw0.json) 해시 대조")
    ap.add_argument("--classify", type=Path, help="사람 분류 JSON {행 키: {class, action?, note?, evidence?}}")
    ap.add_argument("--docs", default="", help="쉼표로 구분한 문서 ID(기본 전체)")
    ap.add_argument("--rescore-check", nargs=2, type=Path, metavar=("RESULTS", "SCORE_JSON"),
                    help="C7: 저장 결과를 지금 score.py로 다시 채점해 저장된 score.json과 대조")
    ap.add_argument("--out", required=True, type=Path)
    args = ap.parse_args(argv)
    _guard_out(args.out)
    before = score.protected_hashes()
    if args.rescore_check:
        rep = rescore_check(*args.rescore_check)
        rep["protectedHashesUnchanged"] = before == score.protected_hashes()
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "rescore-check.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"rescore same: {rep['same']} differences={rep['differenceCount']} {rep['differences'][:5]}")
        return 0 if rep["same"] and rep["protectedHashesUnchanged"] else 1
    if args.results is None:
        ap.error("--results 또는 --rescore-check가 필요하다")
    docs = [d for d in args.docs.split(",") if d] or None
    rep: dict = {"results": str(args.results)}
    links = links_report(args.results, args.raw_reference, docs)
    expected = links.pop("_expected")
    rep["links"] = links
    seq_ok = {r["file"]: r.get("sequenceOk") for r in links["rows"] if r.get("checked")}
    if args.before:
        rep["impact"] = impact_report(args.results, args.before, expected, docs)
    overrides = _read_json(args.classify) if args.classify else {}
    rep["diagnosis"] = diagnose(args.results, args.server, docs, overrides, expected, seq_ok)
    rep["protectedHashesUnchanged"] = before == score.protected_hashes()
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "diagnose.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1, default=_json_default),
                                            encoding="utf-8")
    md = render_markdown(rep)
    (args.out / "diagnose.md").write_text(md, encoding="utf-8")
    print(md)
    return 0 if rep["protectedHashesUnchanged"] else 2


if __name__ == "__main__":
    sys.exit(main())
