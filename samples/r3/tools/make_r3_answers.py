"""samples/r3/source/*.json(원고)만 읽어 samples/r3/answers/<docId>.answer.json 정답을 만든다.

- PDF, 그림 파일, 파서 출력은 열지 않는다. 파서·PDF 라이브러리(docling, pypdfium2, reportlab 등)를 import하지 않는다.
- 표준 라이브러리(json, re, unicodedata, pathlib, argparse)만 쓴다.
- 읽기 순서 규칙: 쪽 제목 → full(한 단 영역) 위→아래 → 왼쪽 칸 위→아래 → 오른쪽 칸 위→아래.
  "보이는 쪽"(회전 적용 뒤) 기준이다. 머리글·쪽 번호는 없다.
- 규칙과 산식은 samples/r3/RULES.md(DEC-275)를 따른다.

사용: backend/.venv/bin/python samples/r3/tools/make_r3_answers.py [--out DIR]
"""
import argparse
import json
import re
import unicodedata
from pathlib import Path

R3 = Path(__file__).resolve().parents[1]
SRC = R3 / "source"
SEGMENT = 5
# 용지 크기(pt, 세로 기준). 원고의 이름만 숫자로 옮긴다(PDF를 읽지 않음).
SIZES_PT = {"A4": [595.2756, 841.8898], "Letter": [612.0, 792.0]}
ORDER_KINDS = ("heading", "paragraph")


def normalize(s):
    """RULES.md §2: NFC → 공백 문자 연속을 공백 1개로 → 앞뒤 공백 제거."""
    s = unicodedata.normalize("NFC", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def strip_markup(markup):
    return normalize(re.sub(r"<[^>]+>", "", markup))


def segments_of(n):
    return [{"start": s, "end": min(s + SEGMENT - 1, n)} for s in range(1, n + 1, SEGMENT)]


def segment_of(page, segs):
    return next(i for i, s in enumerate(segs) if s["start"] <= page <= s["end"])


def make(doc):
    did = doc["docId"]
    n = len(doc["pages"])
    segs = segments_of(n)
    blocks, pairs, unsupported, pages = [], [], [], []
    order = 0

    def add(page, col, kind, **kw):
        nonlocal order
        b = {"id": f"{did}-p{page:02d}-b{order:03d}", "page": page, "column": col, "kind": kind,
             "readingOrder": order, **kw}
        blocks.append(b)
        order += 1
        return b

    for pg in doc["pages"]:
        p = pg["page"]
        size = pg.get("size", doc["defaultSize"])
        orient = pg.get("orientation", "portrait")
        rot = pg.get("rotate", 0)
        mw, mh = SIZES_PT[size]
        if orient == "landscape":
            mw, mh = mh, mw
        dw, dh = (mh, mw) if rot in (90, 270) else (mw, mh)
        has_cols = bool(pg.get("left") or pg.get("right"))
        layout = ("mixed" if pg.get("full") or "title" in pg else "two-column") if has_cols else "one-column"
        pages.append({"page": p, "size": size, "orientation": orient, "rotate": rot,
                      "mediaBoxPt": [mw, mh], "displaySizePt": [dw, dh],
                      "layout": layout, "textLayer": pg.get("textLayer", True)})
        if "title" in pg:
            add(p, "full", "heading", level=1, text=normalize(pg["title"]))
        last_id = None
        for col in ("full", "left", "right"):
            for b in pg.get(col, []):
                k = b["kind"]
                if k == "heading":
                    last_id = add(p, col, "heading", level=2, text=normalize(b["text"]))["id"]
                elif k == "paragraph":
                    last_id = add(p, col, "paragraph", text=normalize(b["text"]))["id"]
                elif k == "figure":
                    w, h = b["px"]
                    pos = b["captionPosition"]
                    if pos not in ("above", "below"):
                        raise SystemExit(f"{did} 쪽 {p}: captionPosition {pos}")
                    cap_text = normalize(b["caption"])
                    if pos == "above":
                        cap = add(p, col, "caption", text=cap_text)
                        fig = add(p, col, "figure", figureKey=b["id"], aspectRatio=round(w / h, 6))
                        last_id = fig["id"]
                    else:
                        fig = add(p, col, "figure", figureKey=b["id"], aspectRatio=round(w / h, 6))
                        cap = add(p, col, "caption", text=cap_text)
                        last_id = cap["id"]
                    fig["captionId"] = cap["id"]
                    cap["captionOf"] = fig["id"]
                    pairs.append({"figureKey": b["id"], "figureBlockId": fig["id"], "captionBlockId": cap["id"],
                                  "page": p, "column": col, "captionPosition": pos, "captionText": cap_text,
                                  "aspectRatio": round(w / h, 6)})
                elif k in ("table", "equation"):
                    if k == "table":
                        texts = [normalize(c) for row in b["rows"] for c in row]
                    else:
                        texts = [strip_markup(b["markup"])]
                    unsupported.append({"id": b["id"], "type": k, "page": p, "column": col,
                                        "afterBlockId": last_id, "texts": texts})
                else:
                    raise SystemExit(f"{did} 쪽 {p}: 모르는 kind {k}")

    # 문단 순서쌍(RULES.md §4): 같은 구간 안에서 heading·paragraph 블록을 읽기 순서로 늘어놓고 이웃한 두 블록.
    order_pairs = []
    for si, s in enumerate(segs):
        seq = [b for b in blocks if b["kind"] in ORDER_KINDS and s["start"] <= b["page"] <= s["end"]]
        for a, b in zip(seq, seq[1:]):
            if a["page"] != b["page"]:
                typ = "page-change"
            elif a["column"] != b["column"]:
                typ = "column-change"
            else:
                typ = "same-column"
            order_pairs.append({"segment": [s["start"], s["end"]], "before": a["id"], "after": b["id"],
                                "type": typ})

    def has(pred):
        return [p["page"] for p in pages if pred(p)]

    return {
        "schemaVersion": 1,
        "kind": "r3-independent-answer-key",
        "docId": did,
        "authoredFrom": f"samples/r3/source/{did}.json (원고만). PDF·파서 출력 미사용. 파서 출력으로 수정 금지.",
        "rules": "samples/r3/RULES.md (DEC-275)",
        "document": {"file": f"samples/r3/{did}.pdf", "language": doc["language"], "title": normalize(doc["title"]),
                     "totalPages": n},
        "readingOrderRule": "쪽 제목(있으면) → full(한 단 영역) 위→아래 → 왼쪽 칸 위→아래 → 오른쪽 칸 위→아래. "
                            "회전 적용 뒤 보이는 쪽 기준. 캡션이 그림 위면 caption → figure, 아래면 figure → caption.",
        "pages": pages,
        "segments": segs,
        "blocks": blocks,
        "figurePairs": pairs,
        "orderPairs": order_pairs,
        "unsupported": unsupported,
        "features": {
            "twoColumnPages": has(lambda p: p["layout"] in ("two-column", "mixed")),
            "mixedLayoutPages": has(lambda p: p["layout"] == "mixed"),
            "oneColumnPages": has(lambda p: p["layout"] == "one-column"),
            "rotate90Pages": has(lambda p: p["rotate"] == 90),
            "rotate270Pages": has(lambda p: p["rotate"] == 270),
            "landscapePages": has(lambda p: p["displaySizePt"][0] > p["displaySizePt"][1]),
            "paperSizes": sorted({p["size"] for p in pages}),
            "captionAbovePages": [f["page"] for f in pairs if f["captionPosition"] == "above"],
            "captionBelowPages": [f["page"] for f in pairs if f["captionPosition"] == "below"],
            "shortLastSegment": (segs[-1]["end"] - segs[-1]["start"] + 1) < SEGMENT,
            "unsupportedPages": sorted({u["page"] for u in unsupported}),
        },
        "expected": {
            "blockCountByPage": {str(p["page"]): sum(1 for b in blocks if b["page"] == p["page"]) for p in pages},
            "figureCountByPage": {str(p["page"]): sum(1 for f in pairs if f["page"] == p["page"]) for p in pages},
            "figureCount": len(pairs),
            "segmentCount": len(segs),
            "orderPairCount": len(order_pairs),
        },
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(R3 / "answers"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for src in sorted(SRC.glob("*.json")):
        doc = json.loads(src.read_text(encoding="utf-8"))
        key = make(doc)
        target = out / f"{doc['docId']}.answer.json"
        target.write_text(json.dumps(key, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(doc["docId"], "blocks", len(key["blocks"]), "figures", len(key["figurePairs"]),
              "segments", len(key["segments"]), "orderPairs", len(key["orderPairs"]))


if __name__ == "__main__":
    main()
