"""samples/source/manuscript.json -> samples/sample-11p.pdf (2단, 텍스트층 있음) 및 보조 입력 파일.

정답표는 이 스크립트가 만들지 않는다 (make_answer_key.py, 원고만 읽음).
파서를 import 하거나 실행하지 않는다.
"""
import json, sys
from pathlib import Path
from PIL import Image, ImageDraw
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Frame, Paragraph, Image as RLImage, Spacer

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "source" / "manuscript.json"
FIGS = ROOT / "source" / "figs"
FIGS.mkdir(parents=True, exist_ok=True)

pdfmetrics.registerFont(TTFont("Body", "C:/Windows/Fonts/malgun.ttf"))
pdfmetrics.registerFont(TTFont("BodyBold", "C:/Windows/Fonts/malgunbd.ttf"))

W, H = A4
M, GAP = 50, 24
COLW = (W - 2 * M - GAP) / 2
TOP = H - 60
BOTTOM = 60

PARA = ParagraphStyle("p", fontName="Body", fontSize=10, leading=17, spaceAfter=9)
HEAD = ParagraphStyle("h", fontName="BodyBold", fontSize=13, leading=20, spaceAfter=8, spaceBefore=4)
TITLE = ParagraphStyle("t", fontName="BodyBold", fontSize=22, leading=30, spaceAfter=6)
CAP = ParagraphStyle("c", fontName="Body", fontSize=8.5, leading=13, spaceAfter=12, textColor="#444444")


def draw_figure(fid, style):
    img = Image.new("RGB", (640, 380), (247, 244, 238))
    d = ImageDraw.Draw(img)
    ink, accent = (60, 60, 60), (178, 74, 46)
    d.line([(50, 330), (610, 330)], fill=ink, width=3)
    d.line([(50, 30), (50, 330)], fill=ink, width=3)
    if style == "bars":
        for i, v in enumerate([150, 170, 160, 175, 250, 220, 235]):
            x = 80 + i * 76
            d.rectangle([x, 330 - v, x + 50, 330], fill=accent if i == 4 else (150, 130, 110))
    elif style == "line":
        pts = [(60, 80), (140, 110), (220, 280), (300, 250), (380, 200), (460, 150), (540, 220), (600, 120)]
        d.line(pts, fill=accent, width=5)
        for p in pts:
            d.ellipse([p[0] - 7, p[1] - 7, p[0] + 7, p[1] + 7], fill=ink)
    elif style == "grid":
        shades = [[230, 200, 120, 90, 150], [210, 170, 90, 60, 120], [190, 140, 70, 40, 100], [220, 180, 110, 80, 140]]
        for r, row in enumerate(shades):
            for c, v in enumerate(row):
                x0, y0 = 70 + c * 108, 40 + r * 70
                d.rectangle([x0, y0, x0 + 100, y0 + 62], fill=(255 - v, 240 - v // 2, 230 - v // 2))
    path = FIGS / f"{fid}.png"
    img.save(path)
    return path


def build_main(out):
    data = json.loads(SRC.read_text(encoding="utf-8"))
    c = canvas.Canvas(str(out), pagesize=A4, invariant=1)
    c.setTitle(data["title"])
    c.setAuthor("FlowReader sample (fictional)")
    for pg in data["pages"]:
        top = TOP
        if "title" in pg:
            f = Frame(M, TOP - 50, W - 2 * M, 50, 0, 0, 0, 0, showBoundary=0)
            f.addFromList([Paragraph(pg["title"], TITLE)], c)
            top = TOP - 60
        for side, x in (("left", M), ("right", M + COLW + GAP)):
            items = []
            for b in pg.get(side, []):
                if b["kind"] == "heading":
                    items.append(Paragraph(b["text"], HEAD))
                elif b["kind"] == "paragraph":
                    items.append(Paragraph(b["text"], PARA))
                elif b["kind"] == "figure":
                    p = draw_figure(b["id"], b["style"])
                    h = COLW * 380 / 640
                    items += [RLImage(str(p), width=COLW, height=h), Spacer(1, 4), Paragraph(b["caption"], CAP)]
            frame = Frame(x, BOTTOM, COLW, top - BOTTOM, 0, 0, 0, 0, showBoundary=0)
            before = len(items)
            frame.addFromList(items, c)
            if items:
                raise SystemExit(f"쪽 {pg['page']} {side}: 칸에 다 들어가지 않음 (남은 {len(items)}/{before})")
        c.showPage()
    c.save()


def build_other(out):
    c = canvas.Canvas(str(out), pagesize=A4, invariant=1)
    texts = [["다른 문서 첫 쪽", "이 파일은 북마크가 문서별로 분리되는지 확인하기 위한 두 번째 가상 문서이다."],
             ["다른 문서 둘째 쪽", "이 문서의 문단은 첫 번째 샘플과 겹치지 않는다."],
             ["다른 문서 셋째 쪽", "마지막 쪽에는 짧은 문장만 둔다."]]
    for head, body in texts:
        Frame(M, BOTTOM, COLW, TOP - BOTTOM, 0, 0, 0, 0).addFromList([Paragraph(head, HEAD), Paragraph(body, PARA)], c)
        c.showPage()
    c.save()


def build_bad(dirpath):
    dirpath.mkdir(exist_ok=True)
    main = (ROOT / "sample-11p.pdf").read_bytes()
    (dirpath / "corrupt.pdf").write_bytes(main[: len(main) // 3])            # 잘린 PDF
    (dirpath / "not-a-pdf.pdf").write_text("이것은 PDF가 아닌 일반 텍스트 파일입니다.\n", encoding="utf-8")
    # 암호화
    c = canvas.Canvas(str(dirpath / "encrypted.pdf"), pagesize=A4, invariant=1)
    from reportlab.lib.pdfencrypt import StandardEncryption
    c._doc.encrypt = StandardEncryption("user-pass", "owner-pass")
    c.setFont("Body", 12); c.drawString(M, TOP, "encrypted sample"); c.showPage(); c.save()
    # 텍스트층 없는 PDF (그림만)
    img = Image.new("RGB", (1240, 1754), (255, 255, 255))
    d = ImageDraw.Draw(img)
    for i in range(40):
        d.rectangle([120, 150 + i * 36, 1120 - (i % 5) * 80, 168 + i * 36], fill=(80, 80, 80))
    img.save(dirpath / "no-text-layer.pdf", "PDF", resolution=150)


if __name__ == "__main__":
    build_main(ROOT / "sample-11p.pdf")
    build_other(ROOT / "sample-other-3p.pdf")
    build_bad(ROOT / "invalid")
    print("built")
