"""S1 보충: OCR 끔 + 그림 이미지 추출 + 캡션 연결 + bbox 좌표계 확인 (1~5쪽)."""
import json, sys, time, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
from s1_docling import subset_pdf, compare, OUT, ROOT
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption

start, end = 1, 5
opts = PdfPipelineOptions()
opts.do_ocr = False
opts.generate_picture_images = True
opts.images_scale = 2.0
conv = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
with tempfile.TemporaryDirectory() as td:
    tmp = Path(td) / "seg.pdf"; n = subset_pdf(start, end, tmp)
    t = time.time(); res = conv.convert(str(tmp)); sec = time.time() - t
doc = res.document
print("convertSec(no OCR)", round(sec, 1), "pages", len(doc.pages))
for pno, pg in doc.pages.items():
    print("page", pno, "size", pg.size.width, pg.size.height)
items = []
for it, _ in doc.iterate_items():
    label = str(getattr(it, "label", "")).split(".")[-1]
    prov = it.prov[0] if getattr(it, "prov", None) else None
    items.append({"label": label, "page_local": prov.page_no if prov else None, "page": prov.page_no + start - 1 if prov else None,
                  "text": getattr(it, "text", None), "bbox": prov.bbox.as_tuple() if prov else None,
                  "origin": str(prov.bbox.coord_origin) if prov else None})
rep = compare(start, end, items)
print("exactOrderMatch", rep["exactOrderMatch"], "pictures", rep["pictures"])
print("bbox sample:", [(i["label"], i["origin"], [round(x) for x in i["bbox"]]) for i in items[:3]])
out = OUT / "figs"; out.mkdir(exist_ok=True)
for k, pic in enumerate(doc.pictures):
    img = pic.get_image(doc)
    caps = [c.resolve(doc).text for c in pic.captions]
    p = pic.prov[0]
    print("picture", k, "page", p.page_no + start - 1, "image", None if img is None else img.size, "caption:", caps, "bboxOrigin", p.bbox.coord_origin)
    if img: img.save(out / f"pic{k}.png")
