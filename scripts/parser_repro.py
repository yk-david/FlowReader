"""파서 검증 재현 (읽기 전용). init_check.py가 backend/.venv의 파이썬으로 호출한다.

samples/sample-11p.pdf 에서 [start,end]쪽만 담은 임시 PDF를 만들어 Docling(고정 옵션)으로 변환하고
정답표와 비교한 결과를 JSON 한 줄로 출력한다. 저장소 파일(특히 spike/out)은 쓰지 않는다.
고정 옵션: do_ocr=False, generate_picture_images=True (DECISION D-019, D-020).
"""
import json, re, sys, tempfile, time, warnings
from pathlib import Path

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[1]
ns = lambda s: re.sub(r"\s+", "", s or "")


def main(start, end):
    import pypdfium2 as pdfium
    from docling.datamodel.base_models import InputFormat
    from docling.datamodel.pipeline_options import PdfPipelineOptions
    from docling.document_converter import DocumentConverter, PdfFormatOption

    key = json.loads((ROOT / "samples" / "sample-11p.answer.json").read_text(encoding="utf-8"))
    opts = PdfPipelineOptions()
    opts.do_ocr = False
    opts.generate_picture_images = True
    conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
    with tempfile.TemporaryDirectory() as td:
        tmp = Path(td) / "seg.pdf"
        src = pdfium.PdfDocument(str(ROOT / "samples" / "sample-11p.pdf"))
        new = pdfium.PdfDocument.new()
        new.import_pages(src, list(range(start - 1, end)))
        new.save(str(tmp))
        n_in = len(new)
        t = time.time()
        res = conv.convert(str(tmp))
        sec = round(time.time() - t, 1)
    doc = res.document
    got, pages = [], set()
    for it, _ in doc.iterate_items():
        label = str(getattr(it, "label", "")).split(".")[-1]
        prov = it.prov[0] if getattr(it, "prov", None) else None
        if prov:
            pages.add(prov.page_no + start - 1)
        if label in ("section_header", "title", "text", "paragraph", "caption", "list_item") and getattr(it, "text", None):
            got.append(ns(it.text))
    exp = [ns(b["text"]) for b in key["blocks"] if start <= b["page"] <= end and b["kind"] in ("heading", "paragraph", "caption")]
    exp_figs = sum(1 for b in key["blocks"] if start <= b["page"] <= end and b["kind"] == "figure")
    out = {"start": start, "end": end, "inputPages": n_in, "docPages": len(doc.pages),
           "pagesSeen": sorted(pages), "expectedTextBlocks": len(exp), "gotTextBlocks": len(got),
           "exactOrderMatch": got == exp, "pictures": len(doc.pictures), "expectedPictures": exp_figs, "convertSec": sec}
    out["pass"] = (out["exactOrderMatch"] and out["inputPages"] == out["docPages"] == end - start + 1
                   and out["pictures"] == exp_figs and out["pagesSeen"] == list(range(start, end + 1)))
    print("RESULT " + json.dumps(out, ensure_ascii=False))


if __name__ == "__main__":
    main(int(sys.argv[1]), int(sys.argv[2]))
