"""samples/r3 PDF와 정답이 서로 맞는지 확인한다(T35 C1·C2·C5). 파서를 쓰지 않는다(pypdfium2만).

대조 항목: 쪽 수, 쪽마다 /Rotate·MediaBox·텍스트층(글자 수), 그림(이미지 객체) 수와 보이는 쪽 기준 가로세로 비율(±1%),
블록 텍스트 존재(공백 제거 부분 일치, 쪽 안에서 1회), 왼쪽/오른쪽 칸 위치, 캡션의 그림 위/아래 위치,
미지원 요소(표·수식) 글자 존재. 그리고 구성 요구(두 단, 캡션 위·아래, 회전 90·270, 쪽 크기 혼합, 가로 쪽,
5쪽 미만 마지막 구간, 미지원 요소, 구간 12개 이상)를 PDF에서 확인한 값으로 표를 만든다.

사용: backend/.venv/bin/python -I samples/r3/tools/verify_r3.py [--pdf-dir DIR] [--json OUT]
종료 코드: 통과 0, 실패 1.
"""
import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

import pypdfium2 as pdfium

R3 = Path(__file__).resolve().parents[1]
IMAGE = 3  # FPDF_PAGEOBJ_IMAGE
TOL_PT = 0.5
TOL_ASPECT = 0.01


def squash(s):
    """부분 일치용: NFC 뒤 모든 공백 제거(PDF 줄바꿈 위치와 무관하게 비교)."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFC", s))


def to_display(x, y, rot, mw, mh):
    if rot == 0:
        return x, y
    if rot == 90:
        return y, mw - x
    if rot == 270:
        return mh - y, x
    raise ValueError(rot)


def box_to_display(l, b, r, t, rot, mw, mh):
    pts = [to_display(x, y, rot, mw, mh) for x, y in ((l, b), (r, t), (l, t), (r, b))]
    us, vs = [p[0] for p in pts], [p[1] for p in pts]
    return min(us), min(vs), max(us), max(vs)


class PageText:
    def __init__(self, page):
        self.tp = page.get_textpage()
        self.raw = self.tp.get_text_range()
        self.idx = [i for i, ch in enumerate(self.raw) if not ch.isspace()]
        self.flat = "".join(self.raw[i] for i in self.idx)
        self.flat_nfc = unicodedata.normalize("NFC", self.flat)

    def find(self, text):
        t = squash(text)
        return self.flat_nfc.count(t), self.flat_nfc.find(t), len(t)

    def boxes(self, pos, length):
        return [self.tp.get_charbox(self.idx[pos + k]) for k in range(length)]


def check_doc(key, pdf_path, fails):
    did = key["docId"]
    pdf = pdfium.PdfDocument(str(pdf_path))
    rows = []
    if len(pdf) != key["document"]["totalPages"]:
        fails.append(f"{did}: 쪽 수 {len(pdf)} != {key['document']['totalPages']}")
        return None
    by_page = {}
    for b in key["blocks"]:
        by_page.setdefault(b["page"], []).append(b)
    confirmed = {"rotate90": [], "rotate270": [], "landscape": [], "sizes": set(), "captionAbove": [],
                 "captionBelow": [], "unsupported": [], "twoColumn": [], "mixed": []}
    for pg in key["pages"]:
        pno = pg["page"]
        page = pdf[pno - 1]
        rot = page.get_rotation()
        l0, b0, r0, t0 = page.get_mediabox()
        mw, mh = r0 - l0, t0 - b0
        dw, dh = (mh, mw) if rot in (90, 270) else (mw, mh)
        where = f"{did} p{pno}"
        if rot != pg["rotate"]:
            fails.append(f"{where}: 회전 {rot} != {pg['rotate']}")
        if abs(mw - pg["mediaBoxPt"][0]) > TOL_PT or abs(mh - pg["mediaBoxPt"][1]) > TOL_PT:
            fails.append(f"{where}: MediaBox {mw:.1f}x{mh:.1f} != {pg['mediaBoxPt']}")
        pt = PageText(page)
        nchar = len(pt.flat)
        if pg["textLayer"] and nchar == 0:
            fails.append(f"{where}: 텍스트층 없음")
        if not pg["textLayer"] and nchar != 0:
            fails.append(f"{where}: 무텍스트 쪽인데 글자 {nchar}")
        # 그림
        imgs = []
        for o in page.get_objects():
            if o.type == IMAGE:
                imgs.append(box_to_display(*o.get_bounds(), rot, mw, mh))
        figs = [b for b in by_page.get(pno, []) if b["kind"] == "figure"]
        if len(imgs) != len(figs):
            fails.append(f"{where}: 그림 {len(imgs)} != {len(figs)}")
        got_aspects = sorted((u1 - u0) / (v1 - v0) for u0, v0, u1, v1 in imgs)
        want_aspects = sorted(f["aspectRatio"] for f in figs)
        for g, w in zip(got_aspects, want_aspects):
            if abs(g - w) / w > TOL_ASPECT:
                fails.append(f"{where}: 그림 비율 {g:.4f} vs {w:.4f}")
        # 블록 텍스트
        cap_boxes = {}
        for b in by_page.get(pno, []):
            if "text" not in b:
                continue
            cnt, pos, ln = pt.find(b["text"])
            if cnt != 1:
                fails.append(f"{where}: 텍스트 {'없음' if cnt == 0 else f'{cnt}회'}: {b['id']}")
                continue
            dboxes = [box_to_display(*bx, rot, mw, mh) for bx in pt.boxes(pos, ln)]
            u_first = (dboxes[0][0] + dboxes[0][2]) / 2
            if b["column"] == "left" and u_first > dw / 2:
                fails.append(f"{where}: 왼쪽 칸인데 오른쪽: {b['id']}")
            if b["column"] == "right" and u_first < dw / 2:
                fails.append(f"{where}: 오른쪽 칸인데 왼쪽: {b['id']}")
            if b["kind"] == "caption":
                cap_boxes[b["id"]] = (min(x[1] for x in dboxes), max(x[3] for x in dboxes),
                                      u_first < dw / 2)
        # 캡션 위/아래 (보이는 쪽 기준 v는 위로 갈수록 큼)
        for f in key["figurePairs"]:
            if f["page"] != pno or f["captionBlockId"] not in cap_boxes:
                continue
            cb, ct, cleft = cap_boxes[f["captionBlockId"]]
            same_col = [im for im in imgs if f["column"] == "full" or ((im[0] + im[2]) / 2 < dw / 2) == cleft]
            if not same_col:
                fails.append(f"{where}: 캡션 {f['figureKey']}와 같은 칸 그림 없음")
                continue
            im = min(same_col, key=lambda im: min(abs(cb - im[3]), abs(im[1] - ct)))
            if f["captionPosition"] == "above" and cb >= im[3] - 1:
                confirmed["captionAbove"].append(pno)
            elif f["captionPosition"] == "below" and ct <= im[1] + 1:
                confirmed["captionBelow"].append(pno)
            else:
                fails.append(f"{where}: 캡션 위치가 {f['captionPosition']}가 아님: {f['figureKey']}")
        # 미지원 요소
        for u in key["unsupported"]:
            if u["page"] != pno:
                continue
            missing = [t for t in u["texts"] if pt.find(t)[0] == 0]
            if missing:
                fails.append(f"{where}: 미지원 요소 {u['id']} 글자 없음 {missing}")
            else:
                confirmed["unsupported"].append(pno)
        if rot == 90:
            confirmed["rotate90"].append(pno)
        if rot == 270:
            confirmed["rotate270"].append(pno)
        if dw > dh:
            confirmed["landscape"].append(pno)
        confirmed["sizes"].add("A4" if abs(min(mw, mh) - 595.28) < 1 else "Letter" if abs(min(mw, mh) - 612) < 1
                               else f"{mw:.0f}x{mh:.0f}")
        cols = {b["column"] for b in by_page.get(pno, []) if "text" in b}
        if {"left", "right"} <= cols:
            confirmed["twoColumn"].append(pno)
            if "full" in cols:
                confirmed["mixed"].append(pno)
        rows.append({"page": pno, "rotate": rot, "mediaBox": [round(mw, 1), round(mh, 1)],
                     "display": "landscape" if dw > dh else "portrait", "chars": nchar, "images": len(imgs),
                     "blocks": len(by_page.get(pno, []))})
    segs = key["segments"]
    last_len = segs[-1]["end"] - segs[-1]["start"] + 1
    summary = {
        "docId": did, "language": key["document"]["language"], "pages": len(pdf), "segments": len(segs),
        "twoColumnPages": confirmed["twoColumn"], "mixedLayoutPages": confirmed["mixed"],
        "captionAbovePages": confirmed["captionAbove"], "captionBelowPages": confirmed["captionBelow"],
        "rotate90Pages": confirmed["rotate90"], "rotate270Pages": confirmed["rotate270"],
        "landscapePages": confirmed["landscape"], "paperSizes": sorted(confirmed["sizes"]),
        "shortLastSegment": last_len < 5, "unsupportedPages": sorted(set(confirmed["unsupported"])),
        "figures": len(key["figurePairs"]),
        "rotatedSegments": [[s["start"], s["end"]] for s in segs
                            if any(s["start"] <= p <= s["end"] for p in confirmed["rotate90"] + confirmed["rotate270"])],
        "pageTable": rows,
    }
    return summary


def check_k3(fails):
    spec = json.loads((R3 / "k3" / "partial-notext.json").read_text(encoding="utf-8"))
    pdf = pdfium.PdfDocument(str(R3 / "k3" / "partial-notext-5p.pdf"))
    out = []
    if len(pdf) != len(spec["pages"]):
        fails.append("k3: 쪽 수")
    for pg, page in zip(spec["pages"], pdf):
        n = len(squash(page.get_textpage().get_text_range()))
        want = pg.get("textLayer", True)
        if want and n == 0 or not want and n != 0:
            fails.append(f"k3 p{pg['page']}: 글자 {n}, textLayer={want}")
        out.append({"page": pg["page"], "textLayer": want, "chars": n})
    return out


def coverage(summaries):
    ko = [s for s in summaries if s["language"] == "ko"]
    en = [s for s in summaries if s["language"] == "en"]
    any_ = lambda key: [s["docId"] for s in summaries if s[key]]
    return {
        "koDocs>=3": len(ko) >= 3,
        "enDocs>=3": len(en) >= 3,
        "segments>=12": sum(s["segments"] for s in summaries) >= 12,
        "allDocsTwoColumn": all(s["twoColumnPages"] for s in summaries),
        "mixedLayout>=1": bool(any_("mixedLayoutPages")),
        "everyDocFigures>=2": all(s["figures"] >= 2 for s in summaries),
        "captionAbove>=1": bool(any_("captionAbovePages")),
        "captionBelow>=1": bool(any_("captionBelowPages")),
        "rotate90>=1": bool(any_("rotate90Pages")),
        "rotate270>=1": bool(any_("rotate270Pages")),
        "rotatedSegments>=2": sum(len(s["rotatedSegments"]) for s in summaries) >= 2,
        "rotatedSegmentKo>=1": any(s["rotatedSegments"] for s in ko),
        "rotatedSegmentEn>=1": any(s["rotatedSegments"] for s in en),
        "mixedPaperSizeDoc>=1": any(len(s["paperSizes"]) > 1 for s in summaries),
        "landscapePage>=1": bool(any_("landscapePages")),
        "shortLastSegment>=1": bool(any_("shortLastSegment")),
        "unsupported>=1": bool(any_("unsupportedPages")),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf-dir", default=str(R3))
    ap.add_argument("--answers-dir", default=str(R3 / "answers"))
    ap.add_argument("--json", help="결과를 JSON으로 저장할 경로")
    a = ap.parse_args()
    fails = []
    summaries = []
    for kf in sorted(Path(a.answers_dir).glob("*.answer.json")):
        key = json.loads(kf.read_text(encoding="utf-8"))
        s = check_doc(key, Path(a.pdf_dir) / f"{key['docId']}.pdf", fails)
        if s:
            summaries.append(s)
    k3 = check_k3(fails)
    cov = coverage(summaries)
    for k, v in cov.items():
        if not v:
            fails.append(f"구성 요구 미충족: {k}")

    print("| 문서 | 언어 | 쪽 | 구간 | 두 단 쪽 | 혼합 쪽 | 캡션 위 | 캡션 아래 | 회전90 | 회전270 | 가로 | 용지 | 짧은 끝 구간 | 미지원 |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|---|---|")
    for s in summaries:
        print(f"| {s['docId']} | {s['language']} | {s['pages']} | {s['segments']} | {len(s['twoColumnPages'])} | "
              f"{s['mixedLayoutPages']} | {s['captionAbovePages']} | {s['captionBelowPages']} | {s['rotate90Pages']} | "
              f"{s['rotate270Pages']} | {s['landscapePages']} | {'+'.join(s['paperSizes'])} | "
              f"{'예' if s['shortLastSegment'] else '아니오'} | {s['unsupportedPages']} |")
    print("총 구간:", sum(s["segments"] for s in summaries))
    print("k3 partial-notext:", " ".join(f"p{r['page']}={r['chars']}" for r in k3))
    for k, v in cov.items():
        print(f"  {'OK ' if v else 'NG '} {k}")
    for s in summaries:
        for r in s["pageTable"]:
            print(f"  {s['docId']} p{r['page']:02d} rot={r['rotate']:3d} media={r['mediaBox']} {r['display']:9s} "
                  f"글자={r['chars']:5d} 그림={r['images']} 블록={r['blocks']}")
    print("결과:", "통과" if not fails else "실패 " + "; ".join(fails))
    if a.json:
        Path(a.json).write_text(json.dumps({"ok": not fails, "fails": fails, "coverage": cov, "docs": summaries,
                                            "k3": k3}, ensure_ascii=False, indent=1), encoding="utf-8")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
