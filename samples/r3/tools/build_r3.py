"""samples/r3/source/*.json(원고) -> samples/r3/<docId>.pdf, k3/partial-notext.json -> k3/partial-notext-5p.pdf.

정답은 이 스크립트가 만들지 않는다(make_r3_answers.py가 원고만 읽음).
파서(Docling·docling.rs 등)를 import하거나 실행하지 않는다. reportlab·Pillow만 쓴다.

글꼴(DEC-281): 한국어는 Windows 맑은 고딕(malgun.ttf, 제목 malgunbd.ttf)을 WSL2 경로
/mnt/c/Windows/Fonts 또는 Windows 경로 C:/Windows/Fonts에서 읽는다(저장소에 넣지 않음).
영어는 reportlab 내장 Helvetica.

좌표 규칙: 원고는 "보이는 쪽"(회전 적용 뒤) 기준으로 배치한다. /Rotate 90·270 쪽은
용지(MediaBox)를 세로로 두고 내용을 반대로 돌려 그려, 뷰어가 회전을 적용하면 바로 선 글이 된다.

사용: backend/.venv/bin/python samples/r3/tools/build_r3.py [--out DIR]
"""
import argparse
import json
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, LETTER
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import Frame, Image as RLImage, Paragraph, Spacer, Table, TableStyle

R3 = Path(__file__).resolve().parents[1]
SRC = R3 / "source"
SIZES = {"A4": A4, "Letter": LETTER}
M, GAP, TOP_PAD, BOTTOM = 50, 24, 60, 60

FONT_DIRS = [Path("/mnt/c/Windows/Fonts"), Path("C:/Windows/Fonts")]


def register_fonts():
    for d in FONT_DIRS:
        reg, bold = d / "malgun.ttf", d / "malgunbd.ttf"
        if reg.exists() and bold.exists():
            pdfmetrics.registerFont(TTFont("KoBody", str(reg)))
            pdfmetrics.registerFont(TTFont("KoBold", str(bold)))
            return
    raise SystemExit("malgun.ttf/malgunbd.ttf 없음 (DEC-281: Windows 글꼴 필요)")


def styles(lang):
    body, bold = ("KoBody", "KoBold") if lang == "ko" else ("Helvetica", "Helvetica-Bold")
    lead = 17 if lang == "ko" else 14
    return {
        "p": ParagraphStyle("p", fontName=body, fontSize=10, leading=lead, spaceAfter=9),
        "h": ParagraphStyle("h", fontName=bold, fontSize=13, leading=20, spaceAfter=8, spaceBefore=4),
        "t": ParagraphStyle("t", fontName=bold, fontSize=20, leading=28, spaceAfter=6),
        "c": ParagraphStyle("c", fontName=body, fontSize=8.5, leading=13, spaceAfter=10, textColor="#444444"),
        "cell": ParagraphStyle("cell", fontName=body, fontSize=9, leading=12),
        "eq": ParagraphStyle("eq", fontName=body, fontSize=11, leading=22, spaceBefore=6, spaceAfter=12,
                             alignment=1),
        "body": body,
    }


def draw_figure(fig, outdir):
    """그림 PNG를 원고의 px(가로, 세로) 그대로 만든다. 비율은 정답의 aspectRatio와 같다."""
    w, h = fig["px"]
    img = Image.new("RGB", (w, h), (246, 243, 236))
    d = ImageDraw.Draw(img)
    ink, accent, soft = (60, 60, 60), (40, 96, 160), (150, 160, 175)
    st = fig["style"]
    if st == "bars":
        vals = [0.35, 0.55, 0.42, 0.8, 0.6, 0.7]
        bw = (w - 120) / len(vals)
        for i, v in enumerate(vals):
            x = 70 + i * bw
            d.rectangle([x, h - 40 - v * (h - 80), x + bw * 0.6, h - 40], fill=accent if i == 3 else soft)
        d.line([(50, h - 40), (w - 30, h - 40)], fill=ink, width=3)
    elif st == "line":
        pts = [(60 + i * (w - 120) / 7, h - 50 - ((i * 37) % 7 + 1) * (h - 100) / 8) for i in range(8)]
        d.line(pts, fill=accent, width=5)
        for x, y in pts:
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill=ink)
        d.line([(50, h - 40), (w - 30, h - 40)], fill=ink, width=3)
    elif st == "boxes":
        n = 3
        bw = (w - 80) / (2 * n - 1)
        for i in range(n):
            x = 40 + 2 * i * bw
            d.rectangle([x, h * 0.35, x + bw, h * 0.65], outline=ink, width=4, fill=(220, 228, 240))
            if i < n - 1:
                d.line([(x + bw, h * 0.5), (x + 2 * bw, h * 0.5)], fill=accent, width=5)
    elif st == "grid":
        cols, rows = 6, 4
        for r in range(rows):
            for c in range(cols):
                v = (r * 53 + c * 31) % 160
                x0, y0 = 30 + c * (w - 60) / cols, 30 + r * (h - 60) / rows
                d.rectangle([x0, y0, x0 + (w - 60) / cols - 6, y0 + (h - 60) / rows - 6],
                            fill=(240 - v, 235 - v // 2, 225 - v // 3))
    elif st == "pie":
        d.pieslice([w * 0.2, h * 0.1, w * 0.8, h * 0.9], 0, 130, fill=accent)
        d.pieslice([w * 0.2, h * 0.1, w * 0.8, h * 0.9], 130, 250, fill=soft)
        d.pieslice([w * 0.2, h * 0.1, w * 0.8, h * 0.9], 250, 360, fill=(200, 180, 120))
    else:
        raise SystemExit(f"모르는 그림 style: {st}")
    path = outdir / f"{fig['id']}.png"
    img.save(path)
    return path


def flowables(blocks, width, st, figdir):
    out = []
    for b in blocks:
        k = b["kind"]
        if k == "heading":
            out.append(Paragraph(b["text"], st["h"]))
        elif k == "paragraph":
            out.append(Paragraph(b["text"], st["p"]))
        elif k == "figure":
            p = draw_figure(b, figdir)
            pw, ph = b["px"]
            fw = width * b.get("widthFraction", 1.0)
            fig = [RLImage(str(p), width=fw, height=fw * ph / pw)]
            cap = Paragraph(b["caption"], st["c"])
            if b["captionPosition"] == "above":
                out += [cap, Spacer(1, 2)] + fig + [Spacer(1, 12)]
            else:
                out += fig + [Spacer(1, 4), cap]
        elif k == "table":
            data = [[Paragraph(c, st["cell"]) for c in row] for row in b["rows"]]
            t = Table(data, colWidths=[width / len(b["rows"][0])] * len(b["rows"][0]))
            t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.6, colors.grey),
                                   ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e8e8e8")),
                                   ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
            out += [t, Spacer(1, 10)]
        elif k == "equation":
            out.append(Paragraph(b["markup"], st["eq"]))
        else:
            raise SystemExit(f"모르는 블록 kind: {k}")
    return out


def height_of(items, width):
    h = 0
    for f in items:
        h += f.wrap(width, 10000)[1] + f.getSpaceBefore() + f.getSpaceAfter()
    return h + 6


def fill(c, items, x, y, w, h, where):
    frame = Frame(x, y, w, h, 0, 0, 0, 0, showBoundary=0)
    n = len(items)
    frame.addFromList(items, c)
    if items:
        raise SystemExit(f"{where}: 칸에 다 들어가지 않음 (남은 {len(items)}/{n})")


def page_geometry(doc, pg):
    """(media_w, media_h, rotate, display_w, display_h)"""
    w, h = SIZES[pg.get("size", doc["defaultSize"])]
    if pg.get("orientation", "portrait") == "landscape":
        w, h = h, w
    rot = pg.get("rotate", 0)
    dw, dh = (h, w) if rot in (90, 270) else (w, h)
    return w, h, rot, dw, dh


def draw_page(c, doc, pg, st, figdir):
    w, h, rot, dw, dh = page_geometry(doc, pg)
    # reportlab은 /Rotate 90·270이면 MediaBox를 [0 0 pageheight pagewidth]로 뒤집어 쓴다.
    # 그래서 보이는 쪽 크기(dw, dh)를 넘겨야 MediaBox가 용지 크기(w, h)가 된다. 회전은 쪽마다 다시 정한다.
    c.setPageSize((dw, dh))
    c.setPageRotation(rot)
    c.saveState()
    # 보이는 쪽 좌표(u, v) -> 용지 좌표. /Rotate 90: x = w - v, y = u. /Rotate 270: x = v, y = h - u.
    if rot == 90:
        c.translate(w, 0)
        c.rotate(90)
    elif rot == 270:
        c.translate(0, h)
        c.rotate(-90)
    elif rot != 0:
        raise SystemExit(f"지원하지 않는 회전 {rot}")
    where = f"{doc['docId']} 쪽 {pg['page']}"
    top = dh - TOP_PAD
    fullw = dw - 2 * M
    if "title" in pg:
        fill(c, [Paragraph(pg["title"], st["t"])], M, top - 40, fullw, 40, where + " 제목")
        top -= 48
    if pg.get("full"):
        items = flowables(pg["full"], fullw, st, figdir)
        if not pg.get("left") and not pg.get("right"):
            fill(c, items, M, BOTTOM, fullw, top - BOTTOM, where + " full")
        else:
            fh = height_of(items, fullw)
            fill(c, items, M, top - fh, fullw, fh, where + " full")
            top -= fh + 8
    colw = (dw - 2 * M - GAP) / 2
    for side, x in (("left", M), ("right", M + colw + GAP)):
        if pg.get(side):
            fill(c, flowables(pg[side], colw, st, figdir), x, BOTTOM, colw, top - BOTTOM, f"{where} {side}")
    c.restoreState()
    c.showPage()


def build_doc(doc, out, figdir):
    st = styles(doc["language"])
    c = canvas.Canvas(str(out), invariant=1)
    c.setTitle(doc["title"])
    c.setAuthor("FlowReader R3 test set (fictional)")
    for i, pg in enumerate(doc["pages"], 1):
        if pg["page"] != i:
            raise SystemExit(f"{doc['docId']}: 쪽 번호가 연속이 아님 ({pg['page']} != {i})")
        draw_page(c, doc, pg, st, figdir)
    c.save()


def build_partial_notext(spec, out):
    """K3: 텍스트층이 일부 쪽에만 없는 PDF. textLayer=false 쪽은 글자 모양 막대 그림만 둔다."""
    st = styles(spec["language"])
    c = canvas.Canvas(str(out), pagesize=A4, invariant=1)
    c.setTitle(spec["title"])
    W, H = A4
    for pg in spec["pages"]:
        if pg.get("textLayer", True):
            items = [Paragraph(pg["heading"], st["h"])] + [Paragraph(t, st["p"]) for t in pg["paragraphs"]]
            fill(c, items, M, BOTTOM, W - 2 * M, H - TOP_PAD - BOTTOM, f"k3 쪽 {pg['page']}")
        else:
            img = Image.new("RGB", (1240, 1754), (255, 255, 255))
            d = ImageDraw.Draw(img)
            for i in range(36):
                d.rectangle([120, 150 + i * 40, 1120 - (i % 4) * 90, 170 + i * 40], fill=(70, 70, 70))
            c.drawImage(ImageReader(img), 0, 0, W, H)  # 경로 대신 메모리 이미지(재생성 바이트 동일)
        c.showPage()
    c.save()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(R3), help="PDF를 쓸 폴더(기본 samples/r3)")
    a = ap.parse_args()
    out = Path(a.out)
    (out / "k3").mkdir(parents=True, exist_ok=True)
    register_fonts()
    with tempfile.TemporaryDirectory() as td:
        for src in sorted(SRC.glob("*.json")):
            doc = json.loads(src.read_text(encoding="utf-8"))
            target = out / f"{doc['docId']}.pdf"
            build_doc(doc, target, Path(td))
            print("built", target.relative_to(out), len(doc["pages"]), "pages")
    spec = json.loads((R3 / "k3" / "partial-notext.json").read_text(encoding="utf-8"))
    target = out / "k3" / "partial-notext-5p.pdf"
    build_partial_notext(spec, target)
    print("built", target.relative_to(out))


if __name__ == "__main__":
    main()
