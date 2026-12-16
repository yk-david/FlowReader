"""T36 채점기: 변환 결과 JSON을 독립 정답과 대조한다(PRD3 K1·K2·K4, `samples/r3/RULES.md`, DEC-275·282·283·290).

- 정답(`samples/sample-11p.answer.json`, `samples/r3/answers/*.answer.json`)과 RULES.md는 **읽기만** 한다.
  이 모듈의 파일 열기는 모두 `_read_json`·`_read_bytes`(읽기 모드)를 거치며 쓰기는 `--out` 폴더에만 한다.
- 결과 JSON 형식(두 Generator 계약): {engine, engineVersion, settings, documentId, startPage, endPage,
  inputPages, processedPages, blocks: Block[], assets: [{assetId, width, height, sha256}], timings, error?}
  파일 이름은 `<docId>__<start>-<end>.json`(정답 구간 기준, 11쪽 샘플의 11–15 요청은 `__11-11`).
- 외부 패키지 없음(11쪽 샘플 원본 그림 비율 측정만 pypdfium2를 지연 import).

사용: backend/.venv/bin/python bench/r3/score.py --results bench/r3/out/server-docling \
        --out docs/evidence/T36/score/server-docling
경로 나란히 보기(T37 C2): backend/.venv/bin/python bench/r3/score.py \
        --compare docs/evidence/T36/score/server-docling/score.json docs/evidence/T36/score/wasm-nomodel/score.json \
                  docs/evidence/T37/score/heron-int8-cpu/score.json docs/evidence/T37/score/heron-fp32-webgpu/score.json \
        --out docs/evidence/T37/score/compare
T37 결과 필드: path·model·modelSha256·backend(최상위, 없으면 settings 안)와 `stages: [{name, kind: rule|model}]`(C8).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SAMPLES = ROOT / "samples"
R3 = SAMPLES / "r3"
ANSWER_11P = SAMPLES / "sample-11p.answer.json"
RULES_MD = R3 / "RULES.md"
R3_DOCS = ("ko-a", "ko-b", "ko-c", "en-a", "en-b", "en-c")

THRESHOLD = 0.98  # RULES §5
MATCH_FAIL_RATIO = 0.5  # RULES §4 (DEC-282)
GEN_COV = 0.9  # RULES §9 (DEC-283)
ASPECT_TOL = 0.01  # RULES §7
SAMPLE_11P_REQUESTS = ((1, 5), (6, 10), (11, 15))  # T36 C1: 11–15 요청 → 실제 11


# ---------------------------------------------------------------- 읽기 전용 입력

def _read_bytes(path: Path) -> bytes:
    with open(path, "rb") as f:  # 읽기 모드만
        return f.read()


def _read_json(path: Path):
    return json.loads(_read_bytes(path).decode("utf-8"))


def answer_path(doc_id: str) -> Path:
    return ANSWER_11P if doc_id == "sample-11p" else R3 / "answers" / f"{doc_id}.answer.json"


def pdf_path(doc_id: str) -> Path:
    return SAMPLES / "sample-11p.pdf" if doc_id == "sample-11p" else R3 / f"{doc_id}.pdf"


def load_answer(doc_id: str) -> dict:
    return _read_json(answer_path(doc_id))


def load_inputs(docs=None) -> list[dict]:
    """대조 입력 목록: 문서별 (요청 구간, 정답 구간). 순서는 11쪽 샘플 → T35 세트."""
    out = []
    for doc_id in docs or ("sample-11p",) + R3_DOCS:
        key = load_answer(doc_id)
        total = key["document"]["totalPages"]
        if doc_id == "sample-11p":
            reqs = SAMPLE_11P_REQUESTS
        else:
            reqs = tuple((s["start"], s["end"]) for s in key["segments"])
        for s, e in reqs:
            out.append({
                "docId": doc_id,
                "pdf": pdf_path(doc_id),
                "requestStart": s,
                "requestEnd": e,
                "start": s,
                "end": min(e, total),
                "totalPages": total,
            })
    return out


def result_name(doc_id: str, start: int, end: int) -> str:
    return f"{doc_id}__{start}-{end}.json"


def protected_hashes() -> dict:
    """C7: 정답·규칙 파일 해시(작업 전후 대조용)."""
    files = [ANSWER_11P, RULES_MD] + [R3 / "answers" / f"{d}.answer.json" for d in R3_DOCS]
    return {str(p.relative_to(ROOT)): hashlib.sha256(_read_bytes(p)).hexdigest() for p in files}


# ---------------------------------------------------------------- 정규화·LCS (RULES §2·§3)

def normalize(s: str | None) -> str:
    """RULES §2: NFC → 공백 문자 연속을 공백 1개로 → 앞뒤 제거(make_r3_answers.normalize와 같은 식)."""
    s = unicodedata.normalize("NFC", s or "")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def squash(s: str | None) -> str:
    """RULES §6 캡션 비교: 정규화 뒤 공백을 모두 지운 값."""
    return normalize(s).replace(" ", "")


def lcs_len(a: str, b: str) -> int:
    """코드 포인트 단위 최장 공통 부분열 길이(Hyyrö 비트 병렬, 정확값)."""
    if not a or not b:
        return 0
    n = len(a)
    full = (1 << n) - 1
    masks: dict[str, int] = {}
    for i, ch in enumerate(a):
        masks[ch] = masks.get(ch, 0) | (1 << i)
    v = full
    for ch in b:
        u = v & masks.get(ch, 0)
        v = ((v + u) | (v - u)) & full
    return n - bin(v).count("1")


def lcs_len_dp(a: str, b: str) -> int:
    """테스트 대조용 고전 DP(느림)."""
    prev = [0] * (len(b) + 1)
    for ca in a:
        cur = [0]
        for j, cb in enumerate(b):
            cur.append(prev[j] + 1 if ca == cb else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def first_match_pos(a: str, c: str, total: int | None = None) -> int | None:
    """RULES §4: LCS(a, c)를 이루는 정렬 가운데 c에서 처음 맞춘 글자 위치의 최솟값(가장 앞쪽 정렬).

    위치 j가 어떤 최적 정렬의 첫 일치일 조건: c[j]가 a에 있고, a에서 c[j]의 첫 위치 i0에 대해
    LCS(a[i0+1:], c[j+1:]) == L - 1. (L == 0이면 None)
    """
    L = lcs_len(a, c) if total is None else total
    if L == 0:
        return None
    for j, ch in enumerate(c):
        i0 = a.find(ch)
        if i0 < 0:
            continue
        if 1 + lcs_len(a[i0 + 1:], c[j + 1:]) == L:
            return j
    return None  # 도달하지 않는다


# ---------------------------------------------------------------- 블록 대응 (RULES §3·§4)

def _join(parts: list[str]) -> str:
    return normalize(" ".join(parts))


def build_candidates(out_texts: list[str], max_join: int = 3) -> list[dict]:
    """출력 글 블록 하나 또는 이어진 2·3개를 공백 1개로 이어 붙인 후보. offsets[k] = k번째 블록의 시작 위치."""
    cands = []
    for k in range(len(out_texts)):
        for m in range(1, max_join + 1):
            if k + m > len(out_texts):
                break
            parts = out_texts[k:k + m]
            offsets, pos = [], 0
            for p in parts:
                offsets.append(pos)
                pos += len(p) + 1
            cands.append({"start": k, "count": m, "text": _join(parts), "offsets": offsets})
    return cands


def _position(cand: dict, c: int) -> tuple[int, int]:
    """후보 문자열 안 위치 c → (출력 글 블록 번호, 그 블록 안 글자 위치). 이음 공백은 다음 블록 0으로 본다."""
    idx = 0
    for i, off in enumerate(cand["offsets"]):
        if c >= off:
            idx = i
    off = cand["offsets"][idx]
    nxt = cand["offsets"][idx + 1] if idx + 1 < len(cand["offsets"]) else None
    if nxt is not None and c == nxt - 1:  # 이음 공백
        return cand["start"] + idx + 1, 0
    return cand["start"] + idx, c - off


def match_answer_blocks(answer_texts: list[tuple[str, str]], out_texts: list[str]) -> dict:
    """정답 글 블록마다 가장 큰 LCS 후보를 고른다(동률: 이어 붙인 수 적은 것 → 시작 번호 작은 것, RULES §3·DEC-290).

    answer_texts: [(정답 id, 정규화 텍스트)], out_texts: 정규화된 출력 글 블록(읽기 순서).
    반환 {id: {lcs, len, start, count, pos(tuple|None), failed}}
    """
    # 후보를 (이어 붙인 수, 시작 번호) 오름차순으로 두고 엄격히 클 때만 바꾸면 RULES §3 동률 규칙이 된다
    cands = sorted(build_candidates(out_texts), key=lambda c: (c["count"], c["start"]))
    res = {}
    for aid, a in answer_texts:
        best, best_l = None, -1
        for cand in cands:
            l = lcs_len(a, cand["text"])
            if l > best_l:
                best, best_l = cand, l
        failed = best is None or best_l < MATCH_FAIL_RATIO * len(a)
        pos = None
        if best is not None and best_l > 0:
            c = first_match_pos(a, best["text"], best_l)
            pos = _position(best, c) if c is not None else None
        res[aid] = {
            "lcs": max(best_l, 0),
            "len": len(a),
            "start": best["start"] if best else None,
            "count": best["count"] if best else None,
            "pos": pos,
            "failed": failed,
        }
    return res


# ---------------------------------------------------------------- 결과 읽기

def _seg_pages(key: dict, start: int, end: int):
    return lambda b: start <= b["page"] <= end


def is_failed_result(res: dict | None) -> str | None:
    """RULES §10: 결과 없음·오류·시간 초과·빈 출력이면 이유, 아니면 None."""
    if res is None:
        return "missing"
    err = res.get("error")
    if err:
        return str(err.get("code") if isinstance(err, dict) else err)
    if not res.get("blocks"):
        return "empty_output"
    return None


def text_blocks(res: dict) -> list[dict]:
    return [b for b in res.get("blocks", []) if b.get("kind") != "figure" and normalize(b.get("text"))]


# ---------------------------------------------------------------- 그림–캡션·비율 (RULES §6·§7)

def linked_caption(blocks: list[dict], fig_index: int) -> tuple[dict | None, str, list[dict]]:
    """그림에 연결된 캡션 후보. 명시 연결(captionBlockId)이 있으면 그것만, 없으면 읽기 순서 바로 앞·뒤 글 블록."""
    fig = blocks[fig_index]
    if fig.get("captionBlockId"):
        by_id = {b.get("blockId"): b for b in blocks}
        cap = by_id.get(fig["captionBlockId"])
        return cap, "explicit", [cap] if cap else []
    adj = []
    for j in (fig_index - 1, fig_index + 1):
        if 0 <= j < len(blocks) and blocks[j].get("kind") != "figure" and normalize(blocks[j].get("text")):
            adj.append(blocks[j])
    return (adj[0] if adj else None), "adjacent", adj


def bbox_ok(bbox) -> bool:
    try:
        x0, y0, x1, y1 = (float(v) for v in bbox)
    except (TypeError, ValueError):
        return False
    return 0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1


def aspect_from_bbox(bbox, page_w: float, page_h: float) -> float | None:
    if not bbox_ok(bbox):
        return None
    x0, y0, x1, y1 = bbox
    return (x1 - x0) * page_w / ((y1 - y0) * page_h)


def aspect_error(got: float | None, want: float) -> float | None:
    return None if got is None else abs(got - want) / want


def score_figure_pairs(key: dict, results: dict, page_size, source_aspects=None) -> list[dict]:
    """정답 figurePairs마다 §6 세 조건과 §7 비율·좌표를 판정한다.

    results: {(start, end): 결과}. page_size(page) -> (W, H) 보이는 쪽 pt.
    source_aspects: 정답에 aspectRatio가 없을 때(11쪽 샘플) 원본 PDF에서 잰 비율 {figureKey: 값}.
    출력 그림은 같은 쪽 그림들을 읽기 순서대로 정답의 같은 쪽 그림 순서와 짝짓는다. 쪽의 그림 수가 다르면 그 쌍은 실패.
    """
    rows = []
    fig_answers = [b for b in key["blocks"] if b["kind"] == "figure"]
    for fp in key["figurePairs"]:
        page = fp["page"]
        seg = next(((s, e) for (s, e) in results if s <= page <= e), None)
        res = results.get(seg) if seg else None
        row = {"figureKey": fp["figureKey"], "page": page, "figureFound": False, "figurePageOk": False,
               "captionLinked": False, "captionTextOk": False, "captionPageOk": False, "linkMethod": None,
               "bboxOk": False, "aspectBbox": None, "aspectPixels": None, "aspectWant": None,
               "aspectErrBbox": None, "aspectErrPixels": None, "aspectOk": False, "reason": None}
        want = fp.get("aspectRatio") or (source_aspects or {}).get(fp["figureKey"])
        row["aspectWant"] = want
        if res is None or is_failed_result(res):
            row["reason"] = "segment_failed"
            rows.append(row)
            continue
        blocks = res["blocks"]
        out_figs = [i for i, b in enumerate(blocks) if b.get("kind") == "figure" and b.get("page") == page]
        ans_figs = [b["id"] for b in fig_answers if b["page"] == page]
        if len(out_figs) != len(ans_figs) or fp["figureBlockId"] not in ans_figs:
            row["reason"] = f"figure_count_on_page out={len(out_figs)} answer={len(ans_figs)}"
            rows.append(row)
            continue
        fi = out_figs[ans_figs.index(fp["figureBlockId"])]
        fig = blocks[fi]
        row["figureFound"] = True
        row["figurePageOk"] = fig.get("page") == page
        cap, method, cands = linked_caption(blocks, fi)
        row["linkMethod"] = method
        want_cap = squash(fp["captionText"])
        hit = next((c for c in cands if squash(c.get("text")) == want_cap), None)
        if hit is not None:
            cap = hit
        if cap is not None:
            row["captionLinked"] = True
            row["captionTextOk"] = squash(cap.get("text")) == want_cap
            row["captionPageOk"] = cap.get("page") == page
        row["bboxOk"] = bbox_ok(fig.get("bbox"))
        w, h = page_size(page)
        row["aspectBbox"] = aspect_from_bbox(fig.get("bbox"), w, h)
        asset = next((a for a in res.get("assets", []) if a.get("assetId") == fig.get("assetId")), None)
        if asset and asset.get("width") and asset.get("height"):
            row["aspectPixels"] = asset["width"] / asset["height"]
        if want:
            row["aspectErrBbox"] = aspect_error(row["aspectBbox"], want)
            row["aspectErrPixels"] = aspect_error(row["aspectPixels"], want)
            errs = [e for e in (row["aspectErrBbox"], row["aspectErrPixels"]) if e is not None]
            # 잴 수 있는 값이 모두 ±1% 안이어야 통과(좌표와 픽셀이 모두 있으면 둘 다)
            row["aspectOk"] = bool(errs) and all(e <= ASPECT_TOL for e in errs)
        rows.append(row)
    for r in rows:
        r["pairOk"] = r["figureFound"] and r["figurePageOk"] and r["captionLinked"] and r["captionTextOk"] \
            and r["captionPageOk"]
    return rows


# ---------------------------------------------------------------- 생성 의심 (RULES §9)

def _ref_strings(ans_texts: list[str], unsupported_texts: list[str]) -> list[str]:
    refs = []
    for k in range(len(ans_texts)):
        for m in (1, 2, 3):
            if k + m <= len(ans_texts):
                refs.append(_join(ans_texts[k:k + m]))
    refs.extend(unsupported_texts)
    return refs


def generation_suspects(out_texts: list[str], ans_texts: list[str], unsupported_texts: list[str]) -> list[dict]:
    refs = _ref_strings(ans_texts, unsupported_texts)
    sus = []
    for i, o in enumerate(out_texts):
        best = max((lcs_len(o, r) for r in refs), default=0)
        cov = best / len(o) if o else 1.0
        if cov < GEN_COV:
            sus.append({"outIndex": i, "chars": len(o), "cov": round(cov, 4),
                        "sha256": hashlib.sha256(o.encode("utf-8")).hexdigest()[:16]})
    return sus


# ---------------------------------------------------------------- 문서 채점 (K2, RULES §3~§10)

def score_document(doc_id: str, key: dict, results: dict) -> dict:
    """results: {(start, end): 결과 dict 또는 None}. 정답 구간마다 채점하고 문서 지표를 합친다."""
    disp = {p["page"]: tuple(p["displaySizePt"]) for p in key.get("pages", [])}
    segs = [(s["start"], s["end"]) for s in key["segments"]]
    seg_failures = {}
    num = den = 0
    pairs_ok = 0
    order_pairs = key.get("orderPairs") or []
    match_by_id = {}
    suspects = []
    per_segment = []
    for s, e in segs:
        res = results.get((s, e))
        why = is_failed_result(res)
        if why:
            seg_failures[f"{s}-{e}"] = why
            per_segment.append({"segment": [s, e], "failed": why})
            continue
        in_seg = _seg_pages(key, s, e)
        ans = [b for b in key["blocks"] if in_seg(b) and b.get("text")]
        ans.sort(key=lambda b: b["readingOrder"])
        a_norm = [(b["id"], normalize(b["text"])) for b in ans]
        out_norm = [normalize(b.get("text")) for b in text_blocks(res)]
        m = match_answer_blocks(a_norm, out_norm)
        match_by_id.update(m)
        seg_num = sum(v["lcs"] for v in m.values())
        seg_den = sum(v["len"] for v in m.values())
        num += seg_num
        den += seg_den
        uns = [_join(u["texts"]) for u in key.get("unsupported", []) if s <= u["page"] <= e]
        sus = generation_suspects(out_norm, [t for _, t in a_norm], uns)
        for x in sus:
            x["segment"] = [s, e]
        suspects.extend(sus)
        per_segment.append({
            "segment": [s, e], "failed": None, "outputBlocks": len(res.get("blocks", [])),
            "outputTextBlocks": len(out_norm), "answerTextBlocks": len(a_norm),
            "recall": seg_num / seg_den if seg_den else None,
            "inputPages": res.get("inputPages"), "processedPages": res.get("processedPages"),
            "processedMatchesRequest": res.get("processedPages") == list(range(s, e + 1)),
        })
    pair_rows = []
    for p in order_pairs:
        seg = tuple(p["segment"])
        if f"{seg[0]}-{seg[1]}" in seg_failures:
            pair_rows.append({**p, "ok": False, "reason": "segment_failed"})
            continue
        a, b = match_by_id.get(p["before"]), match_by_id.get(p["after"])
        ok = bool(a and b and not a["failed"] and not b["failed"] and a["pos"] and b["pos"] and a["pos"] < b["pos"])
        if ok:
            pairs_ok += 1
        pair_rows.append({**p, "ok": ok})
    fig_rows = score_figure_pairs(key, {k: v for k, v in results.items()}, lambda pg: disp.get(pg, (1.0, 1.0)))
    unsupported = describe_unsupported(key, results)
    recall = num / den if den else None
    order_acc = pairs_ok / len(order_pairs) if order_pairs else None
    fig_ok = sum(1 for r in fig_rows if r["pairOk"])
    verdict = {
        "recallOk": recall is not None and recall >= THRESHOLD,
        "orderOk": order_acc is not None and order_acc >= THRESHOLD,
        "figurePairsOk": bool(fig_rows) and fig_ok == len(fig_rows),
        "aspectOk": bool(fig_rows) and all(r["aspectOk"] for r in fig_rows),
        "bboxOk": bool(fig_rows) and all(r["bboxOk"] for r in fig_rows),
        "generationSuspects": len(suspects),
    }
    if seg_failures:
        status = "실패 문서"
    elif suspects:
        status = "판정 보류(생성 의심, 사람 대조 필요)"
    elif all(v for k, v in verdict.items() if k != "generationSuspects"):
        status = "통과"
    else:
        status = "미달"
    return {
        "docId": doc_id, "status": status, "failedSegments": seg_failures,
        "recall": recall, "recallNum": num, "recallDen": den,
        "orderAccuracy": order_acc, "orderPairsOk": pairs_ok, "orderPairs": len(order_pairs),
        "matchFailures": sorted(k for k, v in match_by_id.items() if v["failed"]),
        "figurePairsOk": fig_ok, "figurePairs": len(fig_rows), "figureRows": fig_rows,
        "generationSuspects": suspects, "unsupported": unsupported, "verdict": verdict,
        "segments": per_segment, "orderPairRows": pair_rows,
    }


def describe_unsupported(key: dict, results: dict) -> list[dict]:
    """RULES §8: 미지원 요소마다 출력에 원래 글자가 얼마나 나왔는지(자동 분류: 생략·원문 글자·부분)."""
    rows = []
    for u in key.get("unsupported", []):
        seg = next(((s, e) for (s, e) in results if s <= u["page"] <= e), None)
        res = results.get(seg) if seg else None
        if res is None or is_failed_result(res):
            rows.append({"id": u["id"], "type": u["type"], "page": u["page"], "result": "segment_failed"})
            continue
        flat = "".join(squash(b.get("text")) for b in text_blocks(res) if b.get("page") == u["page"])
        found = sum(1 for t in u["texts"] if squash(t) and squash(t) in flat)
        cat = "생략" if found == 0 else ("원문 글자" if found == len(u["texts"]) else "부분")
        rows.append({"id": u["id"], "type": u["type"], "page": u["page"], "textsFound": found,
                     "textsTotal": len(u["texts"]), "result": cat})
    return rows


# ---------------------------------------------------------------- 11쪽 샘플 전수 대조 (K1, C1)

def source_aspects_11p() -> dict:
    """11쪽 샘플 정답에는 그림 비율이 없어 원본 PDF 그림 객체 경계로 잰다(pypdfium2, 파서 아님)."""
    import pypdfium2 as pdfium  # 지연 import

    key = load_answer("sample-11p")
    pdf = pdfium.PdfDocument(_read_bytes(pdf_path("sample-11p")))
    try:
        out = {}
        for fp in key["figurePairs"]:
            page = pdf[fp["page"] - 1]
            boxes = [o.get_bounds() for o in page.get_objects(max_depth=2) if o.type == 3]
            figs = [b for b in key["blocks"] if b["kind"] == "figure" and b["page"] == fp["page"]]
            if len(boxes) == len(figs) == 1:
                l, b, r, t = boxes[0]
                out[fp["figureKey"]] = (r - l) / (t - b)
            page.close()
        sizes = {}
        for i in range(len(pdf)):
            w, h = pdf[i].get_size()
            sizes[i + 1] = (w, h)
        return {"aspects": out, "sizes": sizes}
    finally:
        pdf.close()


def score_11p(results: dict, source: dict | None = None) -> dict:
    """K1: 76개 정답 블록의 종류·텍스트·순서·원본 쪽 전수 대조 + 그림–캡션 3쌍 + 대응표.

    대응: 글 블록은 같은 구간 출력 글 블록 중 LCS가 가장 큰 단일 블록(동률이면 앞 블록),
    그림은 같은 쪽 출력 그림을 읽기 순서대로 짝짓는다. 텍스트 일치는 기존 정답 대조(Q-FR002-1)와 같이
    모든 공백을 지운 문자열의 완전 일치, 순서 일치는 대응된 출력 위치가 구간 안에서 앞 정답 블록보다 엄격히 뒤.
    """
    key = load_answer("sample-11p")
    source = source if source is not None else source_aspects_11p()
    rows, extra_total = [], 0
    seg_info = []
    for seg in key["segments"]:
        s, e = seg["start"], seg["end"]
        res = results.get((s, e))
        ans = sorted((b for b in key["blocks"] if s <= b["page"] <= e), key=lambda b: b["readingOrder"])
        why = is_failed_result(res)
        if why:
            for x in ans:
                rows.append({"id": x["id"], "segment": [s, e], "mappedTo": None, "kindOk": False, "textOk": False,
                             "pageOk": False, "orderOk": False, "allOk": False, "reason": why})
            seg_info.append({"segment": [s, e], "failed": why})
            continue
        blocks = res["blocks"]
        text_idx = [i for i, b in enumerate(blocks) if b.get("kind") != "figure" and normalize(b.get("text"))]
        out_norm = [normalize(blocks[i].get("text")) for i in text_idx]
        used = set()
        mapped = {}
        for x in ans:
            if x["kind"] == "figure":
                figs = [i for i, b in enumerate(blocks) if b.get("kind") == "figure" and b.get("page") == x["page"]]
                same = [b["id"] for b in ans if b["kind"] == "figure" and b["page"] == x["page"]]
                k = same.index(x["id"])
                mapped[x["id"]] = figs[k] if k < len(figs) else None
            else:
                a = normalize(x["text"])
                best, best_l = None, -1
                for j, o in enumerate(out_norm):
                    l = lcs_len(a, o)
                    if l > best_l:
                        best, best_l = text_idx[j], l
                mapped[x["id"]] = best if best_l > 0 else None
        prev = -1
        for x in ans:
            i = mapped[x["id"]]
            g = blocks[i] if i is not None else None
            kind_ok = g is not None and g.get("kind") == x["kind"]
            if x["kind"] == "figure":
                text_ok = g is not None and not normalize(g.get("text"))
            else:
                text_ok = g is not None and squash(g.get("text")) == squash(x["text"])
            page_ok = g is not None and g.get("page") == x["page"]
            order_ok = i is not None and i > prev
            if i is not None:
                prev = max(prev, i)
                used.add(i)
            rows.append({"id": x["id"], "segment": [s, e], "mappedTo": g.get("blockId") if g else None,
                         "outIndex": i, "kindOk": kind_ok, "textOk": text_ok, "pageOk": page_ok,
                         "orderOk": order_ok, "allOk": kind_ok and text_ok and page_ok and order_ok})
        extra = [i for i in range(len(blocks)) if i not in used]
        extra_total += len(extra)
        seg_info.append({"segment": [s, e], "failed": None, "outputBlocks": len(blocks), "answerBlocks": len(ans),
                         "unmappedOutputBlocks": len(extra), "inputPages": res.get("inputPages"),
                         "processedPages": res.get("processedPages"),
                         "processedMatchesRequest": res.get("processedPages") == list(range(s, e + 1))})
    sizes = source.get("sizes", {})
    fig_rows = score_figure_pairs(key, results, lambda pg: sizes.get(pg, (595.2756, 841.8898)),
                                  source.get("aspects"))
    count = lambda f: sum(1 for r in rows if r[f])  # noqa: E731
    # 11쪽 샘플에도 §9 생성 의심을 적용한다(미지원 요소 없음)
    suspects = []
    for seg in key["segments"]:
        s, e = seg["start"], seg["end"]
        res = results.get((s, e))
        if is_failed_result(res):
            continue
        ans_t = [normalize(b["text"]) for b in sorted(key["blocks"], key=lambda b: b["readingOrder"])
                 if s <= b["page"] <= e and b.get("text")]
        sus = generation_suspects([normalize(b.get("text")) for b in text_blocks(res)], ans_t, [])
        for x in sus:
            x["segment"] = [s, e]
        suspects.extend(sus)
    total = len(rows)
    return {
        "docId": "sample-11p", "answerBlocks": total,
        "kindOk": count("kindOk"), "textOk": count("textOk"), "pageOk": count("pageOk"),
        "orderOk": count("orderOk"), "allOk": count("allOk"), "mismatch": total - count("allOk"),
        "unmappedOutputBlocks": extra_total, "segments": seg_info,
        "figurePairsOk": sum(1 for r in fig_rows if r["pairOk"]), "figurePairs": len(fig_rows),
        "figureRows": fig_rows, "generationSuspects": suspects, "rows": rows,
        "exactMatch": total == count("allOk") and extra_total == 0 and total == 76,
    }


# ---------------------------------------------------------------- 결과 폴더 채점

def load_results(results_dir: Path, doc_id: str, key: dict) -> dict:
    out = {}
    for seg in key["segments"]:
        p = Path(results_dir) / result_name(doc_id, seg["start"], seg["end"])
        out[(seg["start"], seg["end"])] = _read_json(p) if p.exists() else None
    return out


def _pct(v):
    return "—" if v is None else f"{v * 100:.3f}%"


def render_markdown(engine: str, s11: dict | None, docs: list[dict], run: dict | None = None) -> str:
    lines = [f"# 채점표 — {engine}", "",
             "규칙: `samples/r3/RULES.md`(DEC-275·282·283·290). 판정은 기록이며 결과 왜곡·목표 하향 0.", ""]
    if run:
        info = run.get("pathInfo") or {}
        lines += [f"- 경로: " + ", ".join(f"{k}={info.get(k)}" for k in PATH_FIELDS)
                  + f" (결과 간 일관 {run.get('pathInfoConsistent')})",
                  f"- 규칙/모델 단계 표기(C8): 모든 성공 결과에 있음 {run.get('stagesAvailableAll')}, "
                  f"모델 단계가 있는 결과 {run.get('modelStageResults')}, 규칙만 {run.get('ruleOnlyResults')}, "
                  f"잘못된 kind {run.get('invalidStageResults')}", ""]
    if s11:
        lines += ["## 11쪽 샘플 (PRD3 K1, 정답 76블록)", "",
                  "| 항목 | 일치 | 불일치 |", "|---|---|---|"]
        for f, name in (("kindOk", "종류"), ("textOk", "텍스트"), ("orderOk", "순서"), ("pageOk", "원본 쪽"),
                        ("allOk", "네 항목 모두")):
            lines.append(f"| {name} | {s11[f]} | {s11['answerBlocks'] - s11[f]} |")
        lines += [f"| 그림–캡션 쌍 | {s11['figurePairsOk']} | {s11['figurePairs'] - s11['figurePairsOk']} |",
                  "", f"- 대응되지 않은 출력 블록: {s11['unmappedOutputBlocks']}, "
                  f"생성 의심: {len(s11['generationSuspects'])}, 전수 일치: {s11['exactMatch']}"]
        for si in s11["segments"]:
            lines.append(f"- 구간 {si['segment']}: " + (f"실패 {si['failed']}" if si.get("failed") else
                         f"출력 {si['outputBlocks']}블록, 입력 쪽 {si['inputPages']}, 처리 쪽 {si['processedPages']}, "
                         f"요청=처리 {si['processedMatchesRequest']}"))
        for r in s11["figureRows"]:
            lines.append(f"- {r['figureKey']}(p{r['page']}): 쌍 {r['pairOk']}, 연결 {r['linkMethod']}, "
                         f"bbox 0~1 {r['bboxOk']}, 비율 오차(좌표) {r['aspectErrBbox']}, (픽셀) {r['aspectErrPixels']}")
        lines.append("")
    if docs:
        lines += ["## T35 세트 (PRD3 K2·K4)", "",
                  "| 문서 | 상태 | 재현율 | 순서쌍 | 그림–캡션 | 비율 ±1% | bbox 0~1 | 생성 의심 | 미지원 요소 | 실패 구간 |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
        for d in docs:
            uns = ", ".join(f"{u['id']}:{u['result']}" for u in d["unsupported"]) or "없음"
            lines.append(
                f"| {d['docId']} | {d['status']} | {_pct(d['recall'])} | {_pct(d['orderAccuracy'])} "
                f"({d['orderPairsOk']}/{d['orderPairs']}) | {d['figurePairsOk']}/{d['figurePairs']} | "
                f"{d['verdict']['aspectOk']} | {d['verdict']['bboxOk']} | {len(d['generationSuspects'])} | {uns} | "
                f"{d['failedSegments'] or '없음'} |")
        lines.append("")
    return "\n".join(lines)


PATH_FIELDS = ("path", "model", "modelSha256", "backend")


def result_path_info(res: dict | None) -> dict:
    """경로 구분 필드(최상위 우선, 없으면 settings 안)."""
    r = res or {}
    st = r.get("settings") if isinstance(r.get("settings"), dict) else {}
    return {k: r.get(k, st.get(k)) for k in PATH_FIELDS}


def stage_kinds(res: dict | None) -> dict:
    """C8: 결과 하나의 단계 구분. stages가 없으면 available=False."""
    st = (res or {}).get("stages")
    if not isinstance(st, list):
        return {"available": False, "rule": 0, "model": 0, "invalid": 0}
    kinds = [x.get("kind") if isinstance(x, dict) else None for x in st]
    return {"available": True, "rule": kinds.count("rule"), "model": kinds.count("model"),
            "invalid": sum(1 for k in kinds if k not in ("rule", "model"))}


def summarize_run(per_file: list[dict]) -> dict:
    """결과 파일들의 경로 필드가 하나로 같은지, 단계 구분이 모든 성공 결과에 있는지 모은다."""
    infos = [f["pathInfo"] for f in per_file if not f["failed"]]
    distinct = {tuple(i.get(k) for k in PATH_FIELDS) for i in infos}
    stages = [f["stages"] for f in per_file if not f["failed"]]
    return {"pathInfo": dict(zip(PATH_FIELDS, next(iter(distinct)))) if len(distinct) == 1 else None,
            "pathInfoConsistent": len(distinct) <= 1,
            "stagesAvailableAll": bool(stages) and all(s["available"] for s in stages),
            "modelStageResults": sum(1 for s in stages if s["model"] > 0),
            "ruleOnlyResults": sum(1 for s in stages if s["available"] and s["model"] == 0),
            "invalidStageResults": sum(1 for s in stages if s["invalid"] > 0),
            "results": len(per_file)}


def score_dir(results_dir: Path, docs=None) -> dict:
    docs = list(docs or ("sample-11p",) + R3_DOCS)
    engine = None
    s11 = None
    out_docs = []
    per_file = []
    for doc_id in docs:
        key = load_answer(doc_id)
        res = load_results(results_dir, doc_id, key)
        for (s, e), r in res.items():
            if r and not engine:
                engine = f"{r.get('engine')} {r.get('engineVersion')}"
            per_file.append({"file": result_name(doc_id, s, e), "failed": is_failed_result(r),
                             "pathInfo": result_path_info(r), "stages": stage_kinds(r)})
        if doc_id == "sample-11p":
            s11 = score_11p(res)
        else:
            out_docs.append(score_document(doc_id, key, res))
    return {"engine": engine or "unknown", "run": summarize_run(per_file), "files": per_file,
            "sample11p": s11, "documents": out_docs}


def _cell_doc_extra(d: dict) -> str:
    """C2(재작업 2): 그림·캡션 원본 쪽(RULES §6, figureRows의 figurePageOk·captionPageOk 개수/전체),
    미지원 요소 처리(RULES §8, unsupported의 result 그대로), 실패 구간(없으면 '없음')을 늘 함께 쓴다."""
    rows = d.get("figureRows") or []
    fig_page = sum(1 for r in rows if r.get("figurePageOk"))
    cap_page = sum(1 for r in rows if r.get("captionPageOk"))
    uns = ", ".join(f"{u['id']}:{u['result']}" for u in d.get("unsupported") or []) or "없음"
    failed = d.get("failedSegments") or {}
    fails = ", ".join(f"{k}({v})" for k, v in failed.items()) or "없음"
    return (f"그림 원본 쪽 {fig_page}/{len(rows)}; 캡션 원본 쪽 {cap_page}/{len(rows)}; "
            f"미지원 요소 {uns}; 실패 구간 {fails}")


def _cell_doc(d: dict | None) -> str:
    if d is None:
        return "결과 없음"
    if d.get("failedSegments"):
        return f"{d['status']} (실패 구간 {', '.join(d['failedSegments'])}); {_cell_doc_extra(d)}"
    return (f"{d['status']}; 재현율 {_pct(d['recall'])}; 순서쌍 {_pct(d['orderAccuracy'])}; "
            f"그림–캡션 {d['figurePairsOk']}/{d['figurePairs']}; 비율 {d['verdict']['aspectOk']}; "
            f"bbox {d['verdict']['bboxOk']}; 생성 의심 {len(d['generationSuspects'])}; {_cell_doc_extra(d)}")


def render_compare(scores: list[tuple[str, dict]]) -> str:
    """C2: 여러 경로의 score.json을 같은 표에 나란히(열 = 경로). 값은 각 score.json 그대로(재계산 0)."""
    names = [n for n, _ in scores]
    head = "| 항목 | " + " | ".join(names) + " |"
    sep = "|---|" + "---|" * len(names)
    lines = ["# G1 경로 비교 — 같은 정답·같은 산식", "",
             "규칙: `samples/r3/RULES.md`(DEC-275·282·283·290). 각 열은 그 경로 score.json 값 그대로다.", "",
             "## 경로", "", head, sep]
    run = [sc.get("run") or {} for _, sc in scores]
    info = [r.get("pathInfo") or {} for r in run]
    lines.append("| 엔진 | " + " | ".join(sc.get("engine") or "—" for _, sc in scores) + " |")
    for k in PATH_FIELDS:
        lines.append(f"| {k} | " + " | ".join(str(i.get(k)) if i.get(k) is not None else "—" for i in info) + " |")
    lines.append("| 경로 필드 일관 | " + " | ".join(str(r.get("pathInfoConsistent", "—")) for r in run) + " |")
    lines.append("| 규칙/모델 단계 표기(C8) | " + " | ".join(
        (f"전 결과 {r.get('stagesAvailableAll')}, 모델 단계 결과 {r.get('modelStageResults')}, "
         f"규칙만 {r.get('ruleOnlyResults')}" if r else "—") for r in run) + " |")
    lines += ["", "## 11쪽 샘플 (PRD3 K1, 정답 76블록)", "", head, sep]
    s11 = [sc.get("sample11p") for _, sc in scores]
    for f, label in (("kindOk", "종류"), ("textOk", "텍스트"), ("orderOk", "순서"), ("pageOk", "원본 쪽"),
                     ("allOk", "네 항목 모두")):
        lines.append(f"| {label} | " + " | ".join(f"{x[f]}/{x['answerBlocks']}" if x else "—" for x in s11) + " |")
    lines.append("| 그림–캡션 쌍 | " + " | ".join(f"{x['figurePairsOk']}/{x['figurePairs']}" if x else "—"
                                              for x in s11) + " |")
    lines.append("| 생성 의심 | " + " | ".join(str(len(x["generationSuspects"])) if x else "—" for x in s11) + " |")
    lines.append("| 전수 일치 | " + " | ".join(str(x["exactMatch"]) if x else "—" for x in s11) + " |")
    lines.append("| 11–15 요청 처리 쪽 | " + " | ".join(
        (str(next((si.get("processedPages") for si in x["segments"] if si["segment"][0] == 11), "—"))
         if x else "—") for x in s11) + " |")
    lines += ["", "## T35 세트 (PRD3 K2·K4)", "", head, sep]
    doc_ids = []
    for _, sc in scores:
        for d in sc.get("documents") or []:
            if d["docId"] not in doc_ids:
                doc_ids.append(d["docId"])
    for doc_id in doc_ids:
        cells = [_cell_doc(next((d for d in sc.get("documents") or [] if d["docId"] == doc_id), None))
                 for _, sc in scores]
        lines.append(f"| {doc_id} | " + " | ".join(cells) + " |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--results", type=Path, help="결과 JSON 폴더(<docId>__<s>-<e>.json)")
    ap.add_argument("--out", required=True, type=Path, help="채점표 출력 폴더(score.json, score.md / compare.md)")
    ap.add_argument("--docs", default="", help="쉼표로 구분한 문서 ID(기본 전체)")
    ap.add_argument("--compare", nargs="+", type=Path,
                    help="score.json 여러 개를 같은 표에 나란히(compare.md). 열 이름은 각 파일의 상위 폴더 이름")
    args = ap.parse_args(argv)
    if args.compare:
        scores = [(p.parent.name, _read_json(p)) for p in args.compare]
        text = render_compare(scores)
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "compare.md").write_text(text, encoding="utf-8")
        print(text)
        return 0
    if args.results is None:
        ap.error("--results 또는 --compare가 필요하다")
    docs = [d for d in args.docs.split(",") if d] or None
    before = protected_hashes()
    result = score_dir(args.results, docs)
    result["protectedHashes"] = before
    after = protected_hashes()
    result["protectedHashesUnchanged"] = before == after
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "score.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
    md = render_markdown(result["engine"], result["sample11p"], result["documents"], result.get("run"))
    (args.out / "score.md").write_text(md, encoding="utf-8")
    print(md)
    return 0 if before == after else 2


if __name__ == "__main__":
    sys.exit(main())
