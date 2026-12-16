"""PRD3 K3 크기 경계 PDF를 실행 때 임시 폴더에 만든다(DEC-275: 저장소에 30 MiB 파일을 커밋하지 않음).

- boundary-31457280.pdf: 정확히 31,457,280 B(허용 상한)
- boundary-31457281.pdf: 정확히 31,457,281 B(1바이트 초과)

두 파일 모두 1쪽짜리 유효한 PDF(텍스트층 있음)다. 크기는 참조되지 않는 채움 스트림 객체(내용 0x20)의
길이로 맞추고, xref 오프셋을 정확히 계산한다. 외부 라이브러리를 쓰지 않는다.

사용: backend/.venv/bin/python samples/r3/tools/make_boundary.py [--out DIR]
(--out이 없으면 tempfile.mkdtemp()로 새 임시 폴더를 만들고 경로를 출력한다. 지우는 것은 호출한 쪽 몫.)
"""
import argparse
import tempfile
from pathlib import Path

LIMIT = 31_457_280  # 30 MiB, PRD3 K3
SIZES = (LIMIT, LIMIT + 1)


def _pdf_bytes(pad_len):
    content = b"BT /F1 18 Tf 72 720 Td (FlowReader K3 size boundary test) Tj ET"
    objs = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Contents 4 0 R "
        b"/Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % pad_len + b" " * pad_len + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, body in enumerate(objs, 1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % i + body + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    return bytes(out)


def pdf_of_size(size):
    """정확히 size 바이트인 유효한 PDF 바이트열."""
    pad = size - len(_pdf_bytes(0))
    for _ in range(10):  # 숫자 자릿수 변화(길이·오프셋)를 반영해 수렴시킨다
        data = _pdf_bytes(pad)
        if len(data) == size:
            return data
        pad += size - len(data)
    raise RuntimeError(f"크기 {size}에 맞추지 못함")


def make_boundary(outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    paths = []
    for size in SIZES:
        p = outdir / f"boundary-{size}.pdf"
        p.write_bytes(pdf_of_size(size))
        paths.append(p)
    return paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", help="출력 폴더(없으면 새 임시 폴더)")
    a = ap.parse_args()
    out = Path(a.out) if a.out else Path(tempfile.mkdtemp(prefix="flowreader-k3-boundary-"))
    for p in make_boundary(out):
        print(p, p.stat().st_size)


if __name__ == "__main__":
    main()
