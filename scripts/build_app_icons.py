"""FlowReader 홈 화면 아이콘 생성기 (T32, R2-012, DEC-219 (a) 사용자 선택: 파란 바탕 + 흰 책 선).

원본은 이 파일 안의 SVG 문자열이다: 기존 `BookIcon`(frontend/src/ui/icons.tsx)의 두 경로 그대로,
바탕은 `--accent` 라이트 `#2b5fa6`로 꽉 채우고 책 선은 `--surface` 라이트 `#ffffff`, 선 굵기는 viewBox 24 기준 2(BookIcon과 같음).
새 색·새 모양을 만들지 않는다. 새 패키지 없이 설치된 Playwright(Python) + 시스템 Chrome(channel="chrome")으로
SVG를 크기별 PNG로 찍는다(화면 캡처라 투명 없음 = 모든 아이콘 불투명).

출력(frontend/public/, 커밋 대상)
  icon-192.png           192x192  매니페스트 purpose "any"
  icon-512.png           512x512  매니페스트 purpose "any"
  icon-maskable-512.png  512x512  매니페스트 purpose "maskable" (그림이 가운데 지름 80% 안전 원 안)
  apple-touch-icon.png   180x180  iOS 홈 화면(불투명)

그림 크기: 책 그림의 viewBox 24를 아이콘 한 변의 GLYPH_RATIO(0.625)로 그린다(모든 크기 같은 비율).
책 그림(선 굵기 포함)의 가장 먼 점은 중심에서 viewBox 약 12.5 단위 -> 512px 아이콘에서 약 167px로,
maskable 안전 원 반지름 204.8px(지름 80%) 안에 들어간다. 아래 check_safe_zone()이 이 계산을 확인한다.

사용법(저장소 루트에서): backend/.venv/bin/python scripts/build_app_icons.py
  --out DIR  출력 폴더(기본 frontend/public). 같은 입력이면 같은 크기의 PNG가 나온다.
"""
import argparse
import math
import struct
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BG = "#2b5fa6"  # --accent (라이트)
FG = "#ffffff"  # --surface (라이트)
GLYPH_RATIO = 0.625
STROKE = 2  # viewBox 24 기준(BookIcon과 같음)
# BookIcon 경로(frontend/src/ui/icons.tsx)를 그대로 옮긴다.
BOOK_PATHS = (
    "M12 6c-2-1.5-5-2-8-1.5v13c3-.5 6 0 8 1.5 2-1.5 5-2 8-1.5v-13C17 4 14 4.5 12 6z",
    "M12 6v13",
)
ICONS = (
    ("icon-192.png", 192),
    ("icon-512.png", 512),
    ("icon-maskable-512.png", 512),
    ("apple-touch-icon.png", 180),
)
# 책 그림의 바깥 한계(viewBox 단위, 선 굵기 반쪽 1 포함): x 3..21, y 약 3.3..20.
GLYPH_EXTENT = ((3.0, 3.3), (21.0, 20.0))


def svg(size: int) -> str:
    g = size * GLYPH_RATIO
    off = (size - g) / 2
    paths = "".join(f'<path d="{d}"/>' for d in BOOK_PATHS)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
        f'<rect width="{size}" height="{size}" fill="{BG}"/>'
        f'<svg x="{off}" y="{off}" width="{g}" height="{g}" viewBox="0 0 24 24" fill="none" stroke="{FG}" '
        f'stroke-width="{STROKE}" stroke-linecap="round" stroke-linejoin="round">{paths}</svg>'
        "</svg>"
    )


def check_safe_zone(size: int = 512) -> float:
    """책 그림 바깥 한계의 가장 먼 모서리까지 거리(px). maskable 안전 원(반지름 0.4*size) 안이어야 한다."""
    unit = size * GLYPH_RATIO / 24
    far = max(math.hypot((x - 12) * unit, (y - 12) * unit) for x in (GLYPH_EXTENT[0][0], GLYPH_EXTENT[1][0]) for y in (GLYPH_EXTENT[0][1], GLYPH_EXTENT[1][1]))
    assert far < 0.4 * size, (far, 0.4 * size)
    return far


def png_size(data: bytes) -> tuple[int, int]:
    assert data[:8] == b"\x89PNG\r\n\x1a\n" and data[12:16] == b"IHDR"
    return struct.unpack(">II", data[16:24])


def build(out: Path) -> list[dict]:
    check_safe_zone()
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome")
        try:
            for name, size in ICONS:
                ctx = browser.new_context(viewport={"width": size, "height": size}, device_scale_factor=1)
                pg = ctx.new_page()
                html = f'<!doctype html><html><body style="margin:0;background:{BG}">{svg(size)}</body></html>'
                pg.set_content(html)
                data = pg.screenshot(type="png", clip={"x": 0, "y": 0, "width": size, "height": size}, omit_background=False)
                ctx.close()
                assert png_size(data) == (size, size), (name, png_size(data))
                (out / name).write_bytes(data)
                rows.append({"file": name, "size": size, "bytes": len(data), "colorType": data[25]})
        finally:
            browser.close()
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "frontend" / "public")
    a = ap.parse_args(argv)
    for r in build(a.out):
        print(f"{r['file']}\t{r['size']}x{r['size']}\t{r['bytes']} bytes\tcolorType={r['colorType']}")
    print(f"maskable safe zone: farthest glyph point {check_safe_zone():.1f}px < {0.4 * 512:.1f}px")
    return 0


if __name__ == "__main__":
    sys.exit(main())
