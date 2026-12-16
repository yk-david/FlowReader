"""T35 R3 시험 PDF 세트 자동 검사 (Q-R3-TESTSET-1, 완료 조건 C1~C8).

실제 시험 PDF와 원고·정답을 읽는다(R, 파서 없음). Docling·docling.rs 등 어떤 파서도 import·실행하지 않는다.
실행: backend/.venv/bin/python -m pytest samples/r3/tests -q
"""
import ast
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

import pypdfium2 as pdfium
import pytest

R3 = Path(__file__).resolve().parents[1]
REPO = R3.parents[1]
TOOLS = R3 / "tools"
PY = sys.executable
PARSER_MODULES = ("docling", "docling_core", "docling_parse", "fitz", "pymupdf", "pdfplumber", "pdfminer",
                  "pypdf", "pypdfium2", "reportlab", "PIL", "marker", "unstructured")


def normalize(s):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", s)).strip()


def manuscripts():
    return {json.loads(p.read_text(encoding="utf-8"))["docId"]: json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((R3 / "source").glob("*.json"))}


def answers():
    return {json.loads(p.read_text(encoding="utf-8"))["docId"]: json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((R3 / "answers").glob("*.answer.json"))}


@pytest.fixture(scope="module")
def verify_report(tmp_path_factory):
    out = tmp_path_factory.mktemp("verify") / "verify.json"
    r = subprocess.run([PY, "-I", str(TOOLS / "verify_r3.py"), "--json", str(out)], capture_output=True, text=True)
    return r, json.loads(out.read_text(encoding="utf-8"))


# ---------- C1 문서 수·텍스트층 ----------
def test_q_r3_testset_1_c1_six_docs_with_text_layer():
    ms = manuscripts()
    langs = [m["language"] for m in ms.values()]
    assert langs.count("ko") >= 3 and langs.count("en") >= 3
    for did, key in answers().items():
        pdf = pdfium.PdfDocument(str(R3 / f"{did}.pdf"))
        assert len(pdf) == key["document"]["totalPages"]
        for pg, page in zip(key["pages"], pdf):
            n = len(re.sub(r"\s+", "", page.get_textpage().get_text_range()))
            assert pg["textLayer"] is True
            assert n > 0, f"{did} p{pg['page']} 텍스트층 없음"


def test_q_r3_testset_1_c1_k3_partial_no_text_layer():
    spec = json.loads((R3 / "k3" / "partial-notext.json").read_text(encoding="utf-8"))
    pdf = pdfium.PdfDocument(str(R3 / "k3" / "partial-notext-5p.pdf"))
    assert len(pdf) == len(spec["pages"]) == 5
    counts = [len(re.sub(r"\s+", "", p.get_textpage().get_text_range())) for p in pdf]
    want = [pg.get("textLayer", True) for pg in spec["pages"]]
    assert want.count(False) == 1
    for c, w in zip(counts, want):
        assert (c > 0) == w


# ---------- C2 구간 구성 ----------
def test_q_r3_testset_1_c2_composition_confirmed_in_pdf(verify_report):
    r, rep = verify_report
    assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
    cov = rep["coverage"]
    assert cov and all(cov.values()), cov
    assert sum(d["segments"] for d in rep["docs"]) >= 12
    for key in ("captionAbove>=1", "captionBelow>=1", "rotate90>=1", "rotate270>=1", "rotatedSegmentKo>=1",
                "rotatedSegmentEn>=1", "mixedPaperSizeDoc>=1", "landscapePage>=1", "shortLastSegment>=1",
                "unsupported>=1", "mixedLayout>=1", "allDocsTwoColumn", "everyDocFigures>=2", "segments>=12"):
        assert cov[key] is True, key


def test_q_r3_testset_1_c2_every_doc_has_caption_above_and_below():
    for did, key in answers().items():
        pos = {f["captionPosition"] for f in key["figurePairs"]}
        assert len(key["figurePairs"]) >= 2 and pos == {"above", "below"}, did


# ---------- C3 정답 독립성 ----------
def test_q_r3_testset_1_c3_answer_tool_static_imports_and_no_pdf():
    src = (TOOLS / "make_r3_answers.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            mods.add((node.module or "").split(".")[0])
    assert mods <= {"argparse", "json", "re", "unicodedata", "pathlib"}, mods
    assert not (mods & set(PARSER_MODULES))
    # 파일을 읽는 호출은 원고 경로(glob("*.json")로 얻은 src)의 read_text뿐이다. open·read_bytes·PDF glob 없음.
    reads, globs = [], []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            f = node.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name in ("open", "read_bytes", "read_text", "load", "loads_file"):
                reads.append((name, ast.unparse(f)))
            if name in ("glob", "rglob"):
                globs.append(ast.unparse(node.args[0]))
    assert reads == [("read_text", "src.read_text")], reads
    assert globs == ["'*.json'"], globs
    assert "__import__" not in src and "importlib" not in src and "subprocess" not in src


HOOK = r"""
import sys, json, runpy
opened = []
def hook(event, args):
    if event == "open" and args and isinstance(args[0], (str, bytes)):
        opened.append(str(args[0]))
    if event == "import" and args and str(args[0]).split(".")[0] in {mods}:
        raise RuntimeError("금지 모듈 import: " + str(args[0]))
sys.addaudithook(hook)
script, out, log = sys.argv[1], sys.argv[2], sys.argv[3]
sys.argv = [script, "--out", out]
runpy.run_path(script, run_name="__main__")
opened_copy = list(opened)
open(log, "w").write(json.dumps(opened_copy))
"""


def test_q_r3_testset_1_c3_answers_regenerate_from_manuscripts_only(tmp_path):
    # PDF가 하나도 없는 폴더에 원고와 도구만 복사해 실행 → 정답이 커밋본과 바이트 동일해야 한다.
    work = tmp_path / "r3"
    (work / "tools").mkdir(parents=True)
    shutil.copytree(R3 / "source", work / "source")
    shutil.copy(TOOLS / "make_r3_answers.py", work / "tools")
    assert not list(work.rglob("*.pdf"))
    out, log = tmp_path / "answers", tmp_path / "opened.json"
    hook = tmp_path / "hook.py"
    hook.write_text(HOOK.replace("{mods}", repr(set(PARSER_MODULES))), encoding="utf-8")
    r = subprocess.run([PY, "-I", str(hook), str(work / "tools" / "make_r3_answers.py"), str(out), str(log)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    opened = json.loads(log.read_text())
    data_files = [p for p in opened if not p.endswith((".py", ".pyc", ".so", ".pth")) and "/lib/python" not in p
                  and "site-packages" not in p and not p.startswith("/dev/")]
    srcs = {str(p) for p in (work / "source").glob("*.json")}
    outs = {str(out / f"{d}.answer.json") for d in manuscripts()}
    assert set(data_files) <= srcs | outs | {str(out)}, data_files
    assert srcs <= set(data_files)
    assert not [p for p in opened if p.lower().endswith(".pdf")]
    for d in manuscripts():
        assert (out / f"{d}.answer.json").read_bytes() == (R3 / "answers" / f"{d}.answer.json").read_bytes(), d


# ---------- C4 정답 내용·스키마 ----------
def _validate(inst, sch, path="$"):
    errs = []
    t = sch.get("type")
    types = {"object": dict, "array": list, "string": str, "boolean": bool, "integer": int, "number": (int, float)}
    if t:
        ok = isinstance(inst, types[t]) and not (t in ("integer", "number") and isinstance(inst, bool))
        if not ok:
            return [f"{path}: type {t}"]
    if "enum" in sch and inst not in sch["enum"]:
        errs.append(f"{path}: enum {inst!r}")
    if "minimum" in sch and inst < sch["minimum"]:
        errs.append(f"{path}: minimum")
    if "minLength" in sch and len(inst) < sch["minLength"]:
        errs.append(f"{path}: minLength")
    if "minItems" in sch and len(inst) < sch["minItems"]:
        errs.append(f"{path}: minItems")
    if t == "object":
        for k in sch.get("required", []):
            if k not in inst:
                errs.append(f"{path}: required {k}")
        props = sch.get("properties", {})
        for k, v in inst.items():
            if k in props:
                errs += _validate(v, props[k], f"{path}.{k}")
            elif sch.get("additionalProperties") is False:
                errs.append(f"{path}: 추가 키 {k}")
    if t == "array" and "items" in sch:
        for i, v in enumerate(inst):
            errs += _validate(v, sch["items"], f"{path}[{i}]")
    return errs


def test_q_r3_testset_1_c4_schema_valid():
    sch = json.loads((R3 / "answer.schema.json").read_text(encoding="utf-8"))
    for did, key in answers().items():
        assert _validate(key, sch) == [], did
    # 검사기가 실제로 잡는지 확인(필수 키 삭제·잘못된 kind)
    bad = answers()["ko-a"]
    del bad["orderPairs"]
    bad["blocks"][0]["kind"] = "table"
    assert len(_validate(bad, sch)) >= 2


def test_q_r3_testset_1_c4_every_manuscript_block_once():
    ms, ans = manuscripts(), answers()
    assert set(ms) == set(ans)
    for did, m in ms.items():
        key = ans[did]
        want = []
        for pg in m["pages"]:
            if "title" in pg:
                want.append(("heading", pg["page"], normalize(pg["title"])))
            for col in ("full", "left", "right"):
                for b in pg.get(col, []):
                    if b["kind"] in ("heading", "paragraph"):
                        want.append((b["kind"], pg["page"], normalize(b["text"])))
                    elif b["kind"] == "figure":
                        want.append(("caption", pg["page"], normalize(b["caption"])))
        got = [(b["kind"], b["page"], b["text"]) for b in key["blocks"] if "text" in b]
        assert sorted(got) == sorted(want), did
        assert len({t for _, _, t in got}) == len(got), f"{did}: 같은 글이 두 번"
        n_fig = sum(1 for pg in m["pages"] for c in ("full", "left", "right") for b in pg.get(c, [])
                    if b["kind"] == "figure")
        assert key["expected"]["figureCount"] == len(key["figurePairs"]) == n_fig
        n_uns = sum(1 for pg in m["pages"] for c in ("full", "left", "right") for b in pg.get(c, [])
                    if b["kind"] in ("table", "equation"))
        assert len(key["unsupported"]) == n_uns


def test_q_r3_testset_1_c4_links_order_and_pairs_consistent():
    total_unsupported = 0
    for did, key in answers().items():
        ids = {b["id"]: b for b in key["blocks"]}
        assert [b["readingOrder"] for b in key["blocks"]] == list(range(len(key["blocks"])))
        pages = [b["page"] for b in key["blocks"]]
        assert pages == sorted(pages)
        for f in key["figurePairs"]:
            fig, cap = ids[f["figureBlockId"]], ids[f["captionBlockId"]]
            assert fig["kind"] == "figure" and cap["kind"] == "caption"
            assert fig["captionId"] == cap["id"] and cap["captionOf"] == fig["id"]
            assert fig["page"] == cap["page"] == f["page"] and cap["text"] == f["captionText"]
            if f["captionPosition"] == "above":
                assert cap["readingOrder"] + 1 == fig["readingOrder"]
            else:
                assert fig["readingOrder"] + 1 == cap["readingOrder"]
        n = key["document"]["totalPages"]
        segs = [(s["start"], s["end"]) for s in key["segments"]]
        assert segs[0][0] == 1 and segs[-1][1] == n
        assert all(e - s + 1 <= 5 for s, e in segs) and all(b[0] == a[1] + 1 for a, b in zip(segs, segs[1:]))
        for p in key["orderPairs"]:
            a, b = ids[p["before"]], ids[p["after"]]
            assert a["kind"] in ("heading", "paragraph") and b["kind"] in ("heading", "paragraph")
            assert a["readingOrder"] < b["readingOrder"]
            s, e = p["segment"]
            assert s <= a["page"] <= e and s <= b["page"] <= e
        assert len(key["orderPairs"]) == key["expected"]["orderPairCount"] > 0
        for u in key["unsupported"]:
            assert u["afterBlockId"] in ids and u["texts"]
        total_unsupported += len(key["unsupported"])
    assert total_unsupported >= 1


# ---------- C5 PDF–정답 정합 ----------
def test_q_r3_testset_1_c5_verify_r3_all_ok(verify_report):
    r, rep = verify_report
    assert r.returncode == 0 and rep["ok"] is True and rep["fails"] == [], rep["fails"]
    assert "결과: 통과" in r.stdout


def test_q_r3_testset_1_c5_verify_r3_detects_mismatch(tmp_path):
    # 검사가 실제로 어긋남을 잡는지: 정답 사본에서 회전·그림 비율·문단 글자를 바꾸면 실패해야 한다.
    bad = tmp_path / "answers"
    shutil.copytree(R3 / "answers", bad)
    p = bad / "ko-b.answer.json"
    key = json.loads(p.read_text(encoding="utf-8"))
    next(pg for pg in key["pages"] if pg["page"] == 7)["rotate"] = 0
    next(b for b in key["blocks"] if b["kind"] == "figure")["aspectRatio"] *= 1.05
    next(b for b in key["blocks"] if b["kind"] == "paragraph")["text"] += " 원고에 없는 문장"
    p.write_text(json.dumps(key, ensure_ascii=False), encoding="utf-8")
    r = subprocess.run([PY, "-I", str(TOOLS / "verify_r3.py"), "--answers-dir", str(bad)],
                       capture_output=True, text=True)
    assert r.returncode == 1
    assert "회전 90 != 0" in r.stdout and "그림 비율" in r.stdout and "텍스트 없음" in r.stdout


def test_q_r3_testset_1_c5_existing_verify_sample_unchanged():
    r = subprocess.run([PY, "-I", str(REPO / "samples" / "tools" / "verify_sample.py")],
                       capture_output=True, text=True, cwd=REPO)
    assert r.returncode == 0 and "결과: 통과" in r.stdout, r.stdout[-1500:]


def test_q_r3_testset_1_c5_pdfs_rebuild_byte_identical(tmp_path):
    fonts = [Path("/mnt/c/Windows/Fonts/malgun.ttf"), Path("C:/Windows/Fonts/malgun.ttf")]
    if not any(f.exists() for f in fonts):
        pytest.skip("malgun.ttf 없음(DEC-281: Windows 글꼴이 있는 기기에서만 재생성 확인)")
    r = subprocess.run([PY, str(TOOLS / "build_r3.py"), "--out", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-2000:]
    for pdf in list(R3.glob("*.pdf")) + list((R3 / "k3").glob("*.pdf")):
        rel = pdf.relative_to(R3)
        assert (tmp_path / rel).read_bytes() == pdf.read_bytes(), rel


# ---------- C6 30 MiB 경계 파일 ----------
def test_q_r3_testset_1_c6_boundary_files_exact_size(tmp_path):
    sys.path.insert(0, str(TOOLS))
    try:
        import make_boundary
    finally:
        sys.path.pop(0)
    paths = make_boundary.make_boundary(tmp_path)
    sizes = sorted(p.stat().st_size for p in paths)
    assert sizes == [31_457_280, 31_457_281]
    for p in paths:
        data = p.read_bytes()
        assert data.startswith(b"%PDF-") and data.rstrip().endswith(b"%%EOF")
        doc = pdfium.PdfDocument(str(p))
        assert len(doc) == 1 and "boundary" in doc[0].get_textpage().get_text_range()
        doc.close()
        p.unlink()


def test_q_r3_testset_1_c6_no_large_files_in_r3():
    big = [p for p in R3.rglob("*") if p.is_file() and p.stat().st_size > 20 * 1024 * 1024]
    assert big == []


# ---------- C7 규칙 고정 ----------
def test_q_r3_testset_1_c7_rules_content():
    t = (R3 / "RULES.md").read_text(encoding="utf-8")
    for need in ("NFC", "공백 1개", "앞뒤 공백을 제거", "하이픈", "재현율", "LCS", "순서쌍", "98%", "±1%", "0~1",
                 "DEC-275", "보이는 쪽", "생성 의심", "미지원", "실패 문서"):
        assert need in t, need


# ---------- C8 파서 출력 없음 ----------
ALLOWED = re.compile(r"^(README\.md|RULES\.md|answer\.schema\.json|[a-z]{2}-[a-z]\.pdf|source/[a-z]{2}-[a-z]\.json|"
                     r"answers/[a-z]{2}-[a-z]\.answer\.json|k3/partial-notext(\.json|-5p\.pdf)|"
                     r"tools/(build_r3|make_r3_answers|verify_r3|make_boundary)\.py|tests/test_r3_testset\.py)$")


def test_q_r3_testset_1_c8_no_parser_outputs_or_imports():
    files = [p.relative_to(R3).as_posix() for p in R3.rglob("*") if p.is_file()
             and "__pycache__" not in p.parts and ".pytest_cache" not in p.parts]
    stray = [f for f in files if not ALLOWED.match(f)]
    assert stray == [], stray
    for py in list(TOOLS.glob("*.py")) + [Path(__file__)]:
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            for n in names:
                assert not n.startswith(("docling", "fitz", "pymupdf", "marker", "unstructured")), (py, n)
