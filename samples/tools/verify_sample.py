"""PDF와 정답표가 서로 맞는지 확인한다 (파서 사용 안 함, pypdfium2만 사용). T01 완료 조건 검사."""
import json, re, sys
from pathlib import Path
import pypdfium2 as pdfium

ROOT = Path(__file__).resolve().parents[1]
key = json.loads((ROOT / "sample-11p.answer.json").read_text(encoding="utf-8"))
pdf = pdfium.PdfDocument(str(ROOT / "sample-11p.pdf"))
fails = []
ns = lambda s: re.sub(r"\s+", "", s)

print("쪽수:", len(pdf), "(기대 11)")
if len(pdf) != 11: fails.append("쪽수")

by_page = {}
for b in key["blocks"]:
    by_page.setdefault(b["page"], []).append(b)

for pno in range(1, 12):
    page = pdf[pno - 1]
    tp = page.get_textpage()
    full = ns(tp.get_text_range())
    mid = page.get_width() / 2
    images = [o for o in page.get_objects() if o.type == 3]  # FPDF_PAGEOBJ_IMAGE
    exp_figs = sum(1 for b in by_page[pno] if b["kind"] == "figure")
    if len(images) != exp_figs: fails.append(f"p{pno} 그림 {len(images)}!={exp_figs}")
    for b in by_page[pno]:
        if "text" not in b: continue
        t = ns(b["text"])
        if t not in full:
            fails.append(f"p{pno} 텍스트 없음/분할: {b['id']}"); continue
        # 칸 위치: 공백 제거 텍스트에서 블록 위치를 찾아 첫 글자 상자의 x 좌표로 판정
        raw = tp.get_text_range()
        idxs = [i for i, ch in enumerate(raw) if not ch.isspace()]
        pos = full.find(t)
        if full.count(t) != 1: fails.append(f"p{pno} 같은 문장이 여러 번: {b['id']}"); continue
        l, bt, rr, tt = tp.get_charbox(idxs[pos])
        if b["column"] == "left" and l > mid: fails.append(f"p{pno} 왼쪽인데 오른쪽: {b['id']}")
        if b["column"] == "right" and l < mid: fails.append(f"p{pno} 오른쪽인데 왼쪽: {b['id']}")
    print(f"p{pno:02d} 글자 {len(full):4d} 그림 {len(images)} 블록 {len(by_page[pno])}")

# 기타 입력 파일
def probe(name, **kw):
    try:
        d = pdfium.PdfDocument(str(ROOT / name), **kw)
        n = len(d)
        txt = "".join(d[i].get_textpage().get_text_range() for i in range(n)).strip()
        return f"열림 쪽수={n} 글자={len(txt)}"
    except Exception as e:
        return f"열기 실패: {type(e).__name__}: {str(e)[:60]}"
print("other-3p:", probe("sample-other-3p.pdf"))
for n in ("corrupt", "not-a-pdf", "encrypted", "no-text-layer"):
    print(n + ":", probe(f"invalid/{n}.pdf"))

print("결과:", "통과" if not fails else "실패 " + "; ".join(fails))
sys.exit(1 if fails else 0)
