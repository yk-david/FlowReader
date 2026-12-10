"""samples/source/manuscript.json(원고)만 읽어 정답표를 만든다.
PDF나 파서 출력을 읽지 않는다. 읽기 순서 규칙: 쪽 제목 → 왼쪽 칸 위→아래 → 오른쪽 칸 위→아래.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
data = json.loads((ROOT / "source" / "manuscript.json").read_text(encoding="utf-8"))

blocks, pairs, order = [], [], 0


def add(page, col, kind, **kw):
    global order
    bid = f"p{page:02d}-b{order:03d}"
    blocks.append({"id": bid, "page": page, "column": col, "kind": kind, "readingOrder": order, **kw})
    order += 1
    return bid


for pg in data["pages"]:
    n = pg["page"]
    if "title" in pg:
        add(n, "full", "heading", level=1, text=pg["title"])
    for col in ("left", "right"):
        for b in pg.get(col, []):
            if b["kind"] == "heading":
                add(n, col, "heading", level=2, text=b["text"])
            elif b["kind"] == "paragraph":
                add(n, col, "paragraph", text=b["text"])
            elif b["kind"] == "figure":
                fid = add(n, col, "figure", figureKey=b["id"])
                cid = add(n, col, "caption", text=b["caption"], captionOf=fid)
                blocks[-2]["captionId"] = cid
                pairs.append({"figureKey": b["id"], "figureBlockId": fid, "captionBlockId": cid,
                              "page": n, "captionText": b["caption"]})

# 북마크 대상: 4쪽 왼쪽 칸의 두 번째 문단 (PRD FR-001/FR-004 예시와 같은 위치)
p4_left_paras = [b for b in blocks if b["page"] == 4 and b["column"] == "left" and b["kind"] == "paragraph"]
bm = p4_left_paras[1]

key = {
    "schemaVersion": 1,
    "kind": "independent-answer-key",
    "authoredFrom": "samples/source/manuscript.json (원고). 파서 출력으로 수정 금지.",
    "document": {"file": "samples/sample-11p.pdf", "totalPages": 11, "columns": 2, "language": "ko"},
    "segments": [{"start": 1, "end": 5}, {"start": 6, "end": 10}, {"start": 11, "end": 11}],
    "readingOrderRule": "쪽 제목(있으면) → 왼쪽 칸 위→아래 → 오른쪽 칸 위→아래. 쪽 번호·머리글은 없다.",
    "blocks": blocks,
    "figurePairs": pairs,
    "designated": {
        "figurePair": next(p for p in pairs if p["page"] == 4),
        "bookmarkBlock": {"id": bm["id"], "page": 4, "text": bm["text"]},
        "boundaryBlocks": {
            "lastOfSegment1": [b["id"] for b in blocks if b["page"] == 5][-1],
            "firstOfSegment2": [b["id"] for b in blocks if b["page"] == 6][0],
            "lastOfSegment2": [b["id"] for b in blocks if b["page"] == 10][-1],
            "firstOfSegment3": [b["id"] for b in blocks if b["page"] == 11][0]
        }
    },
    "expected": {
        "blockCountByPage": {str(p): sum(1 for b in blocks if b["page"] == p) for p in range(1, 12)},
        "figureCount": len(pairs)
    }
}
out = ROOT / "sample-11p.answer.json"
out.write_text(json.dumps(key, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print("blocks", len(blocks), "figures", len(pairs), "->", out.name)
