# samples/r3 — R3 추가 시험 PDF 세트 (T35, PRD3 K2·K3)

G1 비교(T36~T39)의 입력. 모두 이 프로젝트에서 직접 만든 **가상** 기술 문서라 사용·평가 권한 문제가 없다(DEC-270). 실존 자료를 인용·복제하지 않았고 외부 LLM으로 만들지 않았다(원고는 2026-12-16 Claude Code 세션에서 직접 작성, 외부 API 호출 0).

## 파일

| 파일 | 내용 |
|---|---|
| `source/<docId>.json` | 원고(정본). 쪽마다 용지(`size`)·방향(`orientation`)·회전(`rotate`)과 `title`·`full`(한 단 영역)·`left`·`right` 블록 |
| `<docId>.pdf` | 원고로 만든 시험 PDF(텍스트층 있음) |
| `answers/<docId>.answer.json` | 원고에서만 만든 정답(블록·읽기 순서·그림–캡션·원본 쪽·구간·문단 순서쌍·미지원 요소) |
| `answer.schema.json` | 정답 JSON 구조 |
| `RULES.md` | 정규화·두 산식(DEC-275)·그림 비율·좌표 규칙. **파서 실행 전 고정** |
| `k3/partial-notext.json`, `k3/partial-notext-5p.pdf` | K3: 3쪽만 텍스트층이 없는 5쪽 PDF |
| `tools/build_r3.py` | 원고 → PDF(reportlab·Pillow) |
| `tools/make_r3_answers.py` | 원고 → 정답(표준 라이브러리만, PDF·파서 출력 읽기 0) |
| `tools/verify_r3.py` | PDF와 정답 대조 + 구성 요구 표(pypdfium2만, 파서 아님) |
| `tools/make_boundary.py` | K3 크기 경계 PDF(31,457,280 B / 31,457,281 B)를 실행 때 임시 폴더에 생성(저장소에 넣지 않음) |
| `tests/test_r3_testset.py` | 자동 검사(T35 C1~C8, Q-R3-TESTSET-1) |

| 문서 | 언어 | 쪽 | 구간 | 특징 |
|---|---|---|---|---|
| `ko-a` 가상 사내 메시지 큐 운영 안내서 | ko | 11 | 1–5, 6–10, 11 | 표(5쪽, 미지원), 캡션 아래(2·9쪽)·위(6쪽), 마지막 구간 1쪽 |
| `ko-b` 소형 기상 관측 장치 설계 노트 | ko | 10 | 1–5, 6–10 | 가로 A4(3쪽), `/Rotate 90`(7쪽), 캡션 위(2쪽)·아래(8쪽) |
| `ko-c` 가상 도서관 검색 색인 구조 | ko | 10 | 1–5, 6–10 | `/Rotate 270`(4쪽), 수식(6쪽, 미지원), 한 단 쪽(8쪽), 캡션 아래(3쪽)·위(9쪽) |
| `en-a` Field Notes on a Fictional Tram Scheduler | en | 12 | 1–5, 6–10, 11–12 | Letter+A4 혼합(4·9쪽 A4), 표(7쪽), 캡션 아래(2·10쪽)·위(5쪽), 마지막 구간 2쪽 |
| `en-b` Design Memo: A Toy Key-Value Store | en | 10 | 1–5, 6–10 | `/Rotate 270`(3쪽), 한 단 쪽(6쪽), 수식(8쪽), 캡션 위(4쪽)·아래(9쪽) |
| `en-c` Workshop Handbook: Hobby Greenhouse Sensors | en | 10 | 1–5, 6–10 | 가로 Letter(5쪽), `/Rotate 90`(8쪽), 캡션 아래(2쪽)·위(7쪽) |

모든 문서는 두 단 본문이고 1쪽은 제목 + 한 단 요약 + 두 단(혼합 배치)이다. 구간은 모두 14개다. 머리글·쪽 번호는 없다.

## 재생성 (저장소 루트에서)

```
backend/.venv/bin/python samples/r3/tools/build_r3.py          # PDF (malgun.ttf 필요, DEC-281)
backend/.venv/bin/python samples/r3/tools/make_r3_answers.py   # 정답 (원고만)
backend/.venv/bin/python -I samples/r3/tools/verify_r3.py      # 대조·구성 표
backend/.venv/bin/python samples/r3/tools/make_boundary.py     # 경계 파일 → 새 임시 폴더
backend/.venv/bin/python -m pytest samples/r3/tests -q -p no:cacheprovider
```

- 한국어 글꼴은 Windows 맑은 고딕(`malgun.ttf`, 제목 `malgunbd.ttf`)을 WSL2 `/mnt/c/Windows/Fonts`에서 읽는다(DEC-281). 글꼴은 저장소에 넣지 않는다. Windows 글꼴이 없는 기기에서는 PDF를 다시 만들 수 없지만 커밋된 PDF를 읽는 것은 문제없다(재생성 테스트는 그 기기에서 skip).
- `invariant=1`과 메모리 이미지로 만들어, 같은 기기에서 다시 만들면 바이트가 같다.
- 회전 쪽은 용지(MediaBox)를 세로로 두고 내용을 반대로 돌려 그렸다. 뷰어가 `/Rotate`를 적용하면 바로 선 글이 된다. 정답의 좌표·비율 기준은 보이는 쪽이다(RULES.md §7).

## 독립성 서약

- 원고를 먼저 쓰고, PDF와 정답을 원고에서 따로 만들었다. 정답 생성기는 PDF·파서 출력을 열지 않는다(테스트가 열린 파일 목록으로 확인).
- 이 세트를 만드는 동안 Docling·docling.rs·그 밖의 어떤 파서·변환 엔진도 실행하지 않았다. `verify_r3.py`는 pypdfium2로 쪽 정보·글자층·이미지 객체만 읽는다.
- 정답과 `RULES.md`는 파서 출력에 맞춰 고치지 않는다. 고쳐야 하면 사유를 `docs/DECISION.md`에 먼저 기록한다.
- 기존 `samples/sample-11p.*`, `samples/source/`, `samples/tools/`, `samples/invalid/`는 바꾸지 않았다. K3의 암호화·손상·비PDF·텍스트층 없음 입력은 `samples/invalid/`를 그대로 쓴다.

## 한계

가상 문서라 실제 출판물보다 텍스트층과 배치가 깔끔하다(한 글꼴, 머리글·각주·쪽 번호 없음, 단순한 그림). 기기 엔진 품질을 과대평가할 수 있으므로 결과 보고(T39)에 이 한계를 적는다(DEC-270 Impact).
