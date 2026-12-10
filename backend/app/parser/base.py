"""파서 어댑터 인터페이스와 결과 타입 (ARCHITECTURE §3). 파서 구현 타입은 이 밖으로 나가지 않는다.

어댑터가 내보내는 블록(dict)의 키:
  page(원본 쪽, int), kind("heading"|"paragraph"|"caption"|"figure"), bbox([x0,y0,x1,y1], 좌상단 원점 0~1),
  text(텍스트 블록만), assetId(그림이고 이미지를 얻은 경우만),
  ref(파서 항목의 불투명 문자열, 선택), captionRefs(그림이 가리키는 캡션 ref 목록, 선택).
blockId·readingOrder는 `segments`가 붙인다(DEC-051).
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


class NoTextLayer(Exception):
    """요청 구간 전체에 텍스트층이 없다(DEC-053). Docling은 호출되지 않았다."""


class ParseFailed(Exception):
    """파서 실패 또는 교차 확인 불일치. 예외 문자열은 응답·로그에 쓰지 않는다."""


@dataclass
class ParsedSegment:
    blocks: list[dict]
    figure_images: dict[str, bytes] = field(default_factory=dict)  # assetId -> PNG 바이트
    input_pages: int = 0
    processed_pages: list[int] = field(default_factory=list)  # 원본 쪽 번호, 오름차순
    skipped_items: int = 0
    no_text_pages: list[int] = field(default_factory=list)  # 원본 쪽 번호


class ParserAdapter(Protocol):
    def parse(self, source_pdf_path: Path, start: int, end: int) -> ParsedSegment: ...
