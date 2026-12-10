# samples

FlowReader 검증용 **가상** 입력 파일. 실존 단체·자료와 무관한 임의 본문이며, 이 프로젝트에서 직접 만들었으므로 사용 권한 문제가 없다.

| 파일 | 용도 | 검증 ID |
|---|---|---|
| `sample-11p.pdf` | 11쪽 2단, 텍스트층 있음, 그림 3개(2·4·8쪽)와 캡션 | FR-001~004, UI-* 전부 (실제 검증 R) |
| `sample-11p.answer.json` | 독립 정답표 (블록 76개, 그림–캡션 3쌍, 북마크 대상, 구간 경계 블록) | Q-FR002-1, Q-FR001-2, Q-FR003-1, Q-FR004-1~3 |
| `sample-other-3p.pdf` | 북마크가 문서별로 분리되는지 확인용 두 번째 문서 | Q-FR004-2 |
| `invalid/corrupt.pdf` | 잘린 PDF | Q-FR001-3 (`corrupt_pdf`) |
| `invalid/not-a-pdf.pdf` | 확장자만 .pdf인 텍스트 | Q-FR001-3 (`unsupported_file`) |
| `invalid/encrypted.pdf` | 비밀번호 PDF | Q-FR001-3 (`encrypted_pdf`) |
| `invalid/no-text-layer.pdf` | 글자가 그림뿐인 1쪽 PDF | Q-FR001-3 (`no_text_layer`, 원본 안내) |

## 독립성

- 원고 `source/manuscript.json`을 먼저 사람이 작성했다 (파서는 한 번도 실행하지 않았다. 이 PC에 Docling·PyMuPDF가 없다).
- `tools/build_sample.py`는 원고로 PDF를 만든다. `tools/make_answer_key.py`는 **원고만** 읽어 정답표를 만든다. PDF와 파서 출력은 읽지 않는다.
- 정답표를 파서 출력에 맞춰 고치지 않는다. 고쳐야 한다면 사유와 시각을 `docs/DECISION.md`에 기록한다.
- `tools/verify_sample.py`는 PDF와 정답표가 서로 맞는지(쪽수, 텍스트층, 문단 존재, 왼쪽/오른쪽 칸, 그림 수)를 pypdfium2로만 확인한다.

재생성: `python samples/tools/build_sample.py && python samples/tools/make_answer_key.py && python -I samples/tools/verify_sample.py`

## 정답표 규칙

- 읽기 순서: 쪽 제목(1쪽만) → 왼쪽 칸 위→아래 → 오른쪽 칸 위→아래. 머리글·쪽 번호는 없다.
- 블록 `id`(`p04-b026` 등)는 정답표 안의 이름이다. 서버의 `blockId`와 다르며, 비교는 `readingOrder`·`kind`·`page`·`text`로 한다.
- `kind`: `heading`(level 1=쪽 제목, 2=절 제목), `paragraph`, `figure`, `caption`. 그림 블록은 텍스트가 없고 `captionId`를 가진다.
- 4쪽 왼쪽 칸 두 번째 문단이 북마크 대상 (`designated.bookmarkBlock`), 4쪽의 그림 2가 지정 그림–캡션 쌍 (`designated.figurePair`).
- 구간 경계: 1~5쪽 / 6~10쪽 / 11쪽. 11쪽은 왼쪽 칸에 제목과 문단 2개뿐이다.
