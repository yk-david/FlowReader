"""기준선: 전체 11쪽을 한 번에 변환했을 때의 시간 (선변환 금지의 비용 근거). 제품 경로에서는 쓰지 않는다."""
import time
from pathlib import Path
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
o = PdfPipelineOptions(); o.do_ocr = False; o.generate_picture_images = True
c = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=o)})
t = time.time(); r = c.convert(str(Path(__file__).resolve().parents[1] / "samples" / "sample-11p.pdf"))
print("FULL 11p convertSec", round(time.time() - t, 1), "pages", len(r.document.pages))
