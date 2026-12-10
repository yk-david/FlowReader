"""S1 스파이크: Docling이 '요청 구간만 담은 임시 PDF'에서 정답표와 맞는 결과를 내는지 확인.

사용: backend/.venv/Scripts/python.exe spike/s1_docling.py [start end]
- 정답표를 읽기만 한다. 수정하지 않는다.
- 결과는 spike/out/ 에 JSON으로 남긴다.
"""
import json, re, sys, time, tempfile, tracemalloc
from pathlib import Path
import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "spike" / "out"
OUT.mkdir(exist_ok=True, parents=True)
SRC = ROOT / "samples" / "sample-11p.pdf"
KEY = json.loads((ROOT / "samples" / "sample-11p.answer.json").read_text(encoding="utf-8"))
ns = lambda s: re.sub(r"\s+", "", s or "")


def subset_pdf(start, end, dst):
    """원본 start..end(1-기반, 양 끝 포함)쪽만 담은 임시 PDF."""
    src = pdfium.PdfDocument(str(SRC))
    new = pdfium.PdfDocument.new()
    new.import_pages(src, list(range(start - 1, end)))
    new.save(str(dst))
    return len(new)


def run(start, end):
    from docling.document_converter import DocumentConverter
    t0 = time.time()
    conv = DocumentConverter()
    t_init = time.time() - t0
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "seg.pdf"
        n_in = subset_pdf(start, end, tmp)
        t1 = time.time()
        res = conv.convert(str(tmp))
        t_conv = time.time() - t1
    doc = res.document
    items = []
    for item, _lvl in doc.iterate_items():
        label = str(getattr(item, "label", "")).split(".")[-1]
        prov = getattr(item, "prov", None) or []
        page_local = prov[0].page_no if prov else None
        bbox = prov[0].bbox.as_tuple() if prov and prov[0].bbox else None
        text = getattr(item, "text", None)
        items.append({"label": label, "page_local": page_local, "page": (page_local + start - 1) if page_local else None,
                      "text": text, "bbox": bbox})
    pages_seen = sorted({i["page_local"] for i in items if i["page_local"]})
    info = {"start": start, "end": end, "inputPages": n_in,
            "docPages": len(doc.pages), "pagesWithItems": [p + start - 1 for p in pages_seen],
            "initSec": round(t_init, 1), "convertSec": round(t_conv, 1), "itemCount": len(items)}
    (OUT / f"docling_{start}_{end}.json").write_text(
        json.dumps({"info": info, "items": items}, ensure_ascii=False, indent=2), encoding="utf-8")
    return info, items, doc


def compare(start, end, items):
    """정답표(해당 쪽 범위)와 파서 출력의 문단 순서·개수를 비교."""
    exp = [b for b in KEY["blocks"] if start <= b["page"] <= end and b["kind"] in ("heading", "paragraph", "caption")]
    got = [i for i in items if i["label"] in ("section_header", "title", "text", "paragraph", "caption", "list_item") and i["text"]]
    exp_t = [ns(b["text"]) for b in exp]
    got_t = [ns(i["text"]) for i in got]
    report = {"expectedTextBlocks": len(exp_t), "gotTextBlocks": len(got_t),
              "exactOrderMatch": exp_t == got_t,
              "missing": [b["id"] for b, t in zip(exp, exp_t) if t not in got_t],
              "extra": [i["text"][:30] for i, t in zip(got, got_t) if t not in exp_t]}
    # 순서 비교: 일치하는 항목만 모아 순서가 같은지
    common = [t for t in got_t if t in exp_t]
    report["orderOfCommonMatches"] = common == [t for t in exp_t if t in got_t]
    first_diff = next((k for k, (a, b) in enumerate(zip(exp_t, got_t)) if a != b), None)
    report["firstDiffIndex"] = first_diff
    if first_diff is not None:
        report["firstDiff"] = {"expected": exp[first_diff]["text"][:40], "got": got[first_diff]["text"][:40] if first_diff < len(got) else None}
    pics = [i for i in items if i["label"] == "picture"]
    exp_figs = [b for b in KEY["blocks"] if start <= b["page"] <= end and b["kind"] == "figure"]
    report["pictures"] = {"expected": len(exp_figs), "got": len(pics),
                          "gotPages": [p["page"] for p in pics], "expectedPages": [b["page"] for b in exp_figs]}
    return report


if __name__ == "__main__":
    start, end = (int(sys.argv[1]), int(sys.argv[2])) if len(sys.argv) == 3 else (1, 5)
    info, items, doc = run(start, end)
    print("INFO", json.dumps(info, ensure_ascii=False))
    rep = compare(start, end, items)
    print("COMPARE", json.dumps(rep, ensure_ascii=False, indent=2))
    (OUT / f"compare_{start}_{end}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
