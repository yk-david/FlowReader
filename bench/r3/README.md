# bench/r3 — R3 G1 벤치 하네스 (T36)

PRD3 G1 비교(T36~T39)에 쓰는 벤치 하네스다. 제품 코드(`frontend/`, `backend/`)와 분리되어 있고 배포하지 않는다. 서버 Docling 기준선은 제품 어댑터를 **import만** 한다(코드 변경 0). Railway·외부 주소 호출 0, 외부 LLM 호출 0.

## 구성

| 파일 | 담당 | 내용 |
|---|---|---|
| `web/` | generator-frontend | 정적 벤치 페이지(엔진 초기화 → 구간 변환(Web Worker) → 제품 Block 형식 어댑터 → 첫 문단 표시, 단계별 시각 JSON) |
| `serve.py` | generator-backend | 표준 라이브러리 정적 서버. `127.0.0.1:8020`, COOP/COEP(cross-origin isolation), gzip 전송, `no-store` |
| `run_quality.py` | generator-backend | Playwright + 시스템 Chrome으로 벤치 페이지를 열어 문서·구간 변환, 구간 순서(K3), 오류 입력(K3), 전송량(K8) 기록 |
| `server_baseline.py` | generator-backend | 서버 Docling 2.157.0 기준선(DEC-274, 로컬 동일 버전·설정) |
| `score.py` | generator-backend | 정답 대조(`samples/r3/RULES.md`, DEC-275·282·283·290). 정답·규칙은 읽기만 |
| `tests/` | generator-backend | `score.py`·`serve.py`·`run_quality.py`·`server_baseline.py` 단위 테스트(M) + 실제 Docling 기준선 1개(R) |
| `out/` | (Git 제외) | 결과 원문 JSON·그림 PNG. 증거 폴더에는 해시·건수만 |

결과 JSON(두 경로 공통 계약): `{engine, engineVersion, settings, documentId, startPage, endPage, inputPages, processedPages, blocks: Block[], assets: [{assetId, width, height, sha256}], timings: {...}}`. `blocks`는 `frontend/src/api/types.ts`의 `Block`(bbox 좌상단 원점 0~1). 실패 구간은 `error: {code}`와 빈 `blocks`. 하네스가 `requestedRange`(요청 구간)를 덧붙인다. 파일 이름은 `<docId>__<start>-<end>.json`(정답 구간 기준, 11쪽 샘플 11–15 요청은 `__11-11`).

## 실행 (저장소 루트, macOS·Linux)

```
# 새 체크아웃 준비(1회): 엔진 패키지 설치(lock 고정, 설치 스크립트 실행 안 함) → web/vendor/로 복사
# (node_modules/·web/vendor/는 Git 제외. vendor-engine.mjs는 내려받기 0, 복사만)
npm --prefix bench/r3 ci --ignore-scripts
npm --prefix bench/r3 run vendor

# 서버 기준선(약 20초, 모델 캐시 있을 때, 네트워크 0: HF_HUB_OFFLINE=1)
backend/.venv/bin/python bench/r3/server_baseline.py --errors
# 재현 확인(C6): 같은 명령 재실행, 블록·그림 해시 비교(같으면 exit 0)
backend/.venv/bin/python bench/r3/server_baseline.py --errors --check-against bench/r3/out/server-docling/manifest.json
# 채점
backend/.venv/bin/python bench/r3/score.py --results bench/r3/out/server-docling --out docs/evidence/T36/score/server-docling

# 기기 경로(모델 없는 WASM): 포트 8020이 비어 있어야 한다(기존 서버를 끄지 않는다)
backend/.venv/bin/python bench/r3/run_quality.py --label wasm-nomodel
backend/.venv/bin/python bench/r3/run_quality.py --label wasm-nomodel --check-against bench/r3/out/wasm-nomodel/manifest.json
backend/.venv/bin/python bench/r3/score.py --results bench/r3/out/wasm-nomodel --out docs/evidence/T36/score/wasm-nomodel

# 벤치 페이지만 손으로 볼 때
backend/.venv/bin/python bench/r3/serve.py            # http://127.0.0.1:8020/

# 테스트
backend/.venv/bin/python -m pytest bench/r3/tests -q -p no:cacheprovider -m "not real"   # 약 1초
backend/.venv/bin/python -m pytest bench/r3/tests -q -p no:cacheprovider -m real         # 약 15초
```

- `run_quality.py`는 `serve.py`를 같은 프로세스 스레드로 띄우고 끝나면 끈다. K3 경계 파일(31,457,280 B / +1 B)은 `samples/r3/tools/make_boundary.py`로 임시 폴더에 만들어 `/extra/`로 내보내고 끝나면 지운다.
- 벤치 페이지 자동화 계약(`window.flowBench`): `convert({url, start, end, docId})` 필수, `init()`·`checkFile({url})`·`stats()`·`downloadInfo()` 선택. 선택 항목이 없으면 그 측정은 `not_available`로 남는다(통과로 세지 않음).
- 증거: `docs/evidence/T36/server-baseline/manifest-*.json`, `docs/evidence/T36/<label>/manifest-*.json`, `docs/evidence/T36/score/<label>/score.{json,md}`.

## 재현 기록 (PRD3 K9)

### 서버 Docling 기준선 (DEC-274)

| 항목 | 값 |
|---|---|
| 엔진 | Docling 2.157.0 (MIT), `backend/.venv` |
| 함께 쓰는 패키지 | docling-core 2.110.0, docling-parse 7.29.1, docling-ibm-models 4.0.5 (모두 MIT), pypdfium2 5.15.2, torch 2.15.0 |
| 설정 | `do_ocr=False`, `generate_picture_images=True`(변환기 객체에서 읽어 manifest `settings`에 기록), 그 밖은 Docling 기본값 |
| 입력 방식 | 요청 구간 쪽만 담은 임시 PDF(`pypdfium2 import_pages`), `inputPages`·`processedPages` 교차 확인(제품 어댑터 그대로) |
| 블록 조립 | `backend/app/segments.py` `_build_blocks`(blockId·readingOrder·captionRefs 기반 그림–캡션 연결) |
| 모델 | 로컬 Hugging Face 캐시(`docling-project/docling-layout-heron` 스냅샷 `8f39ad3c…`, `docling-project/docling-models` 스냅샷 `fc0f2d45…`), `HF_HUB_OFFLINE=1` |
| 실행 환경 | WSL2(Linux 6.18), 16 논리 코어, 메모리 7 GB, Python 3.11, CPU |
| 재현 | 2회 실행 블록·그림 SHA-256 동일(2026-12-16, `--check-against` exit 0) |

### 기기 경로: 모델 없는 WASM

| 항목 | 값 |
|---|---|
| 엔진 이름·버전 | npm `docling.rs-wasm@2.100.1`(`--save-exact --ignore-scripts`, `bench/r3/package.json`·`package-lock.json`), `/web` 대상, 모델 없는 경로(DEC-285 승인 2026-12-16) |
| SHA-256 | `web/docling_wasm_bg.wasm` 17,575,232 B `fee00eeab63df8a73a2855db3ed7689bb7c0d15a1ebf3ba624e71a4bd15fc14e`, `web/docling_wasm.js` 43,346 B `4cf7e6f617a6371dbc7acbcabdfa6841aa4a7c52c2de63f3f0d35512ab74c9f4`. npm integrity sha512-gtyABhUMUgaJ/+0MoDwW+bC4HD5vqx33J1TuXbeGt7L0er/QgIwZATaHn3T292TUiv3h7fxWChUnlNkrzym9/A== |
| 배포 출처 | github.com/docling-project/docling.rs 태그 v2.100.1 `crates/docling-wasm`, 2026-12-05 GitHub Actions OIDC 출처 증명(npm provenance) |
| 라이선스 | MIT(+ `LICENSE-adobe-glyph-list.txt` Adobe 글리프 목록 BSD형 고지 유지). 의존성·선택 의존성 0 |
| 실행 설정·지원 연산 | 쪽 범위 `convert_with_options(..., {"to":"json","pages":"A-B"})`(DEC-286). 통합 실행(2026-12-16) `settings`: 모델 없는 경로(PDF 텍스트층만), 출력 `to:"json"`, 엔진 입력은 파일 전체 바이트 + 쪽 옵션, 라벨 매핑은 서버 어댑터와 같은 DEC-021. 지원 연산(관측): 이 경로의 출력 항목은 `text` 라벨뿐(그림·표·제목·그룹 0, 11쪽 1–5쪽 원출력 texts 69·pictures 0), 텍스트층 없는 문서는 `no_text_layer`, 암호화 PDF는 `corrupt_pdf`로 거절 |
| Worker·스레드 | 모듈 Web Worker 1개, `crossOriginIsolated=true`(serve.py COOP/COEP), `sharedMemory=false` |
| 재현 | 2회 실행 블록 해시 동일(2026-12-16, `run_quality.py --check-against` → `reproducible: True`, exit 0) |
| 전송량(K8) | 추가 전송 5,513,884 B(압축 전송, 엔진 WASM 5,489,375 B 포함) ≤ 15,000,000 B, 외부 요청 0 |
| 브라우저 | 시스템 Google Chrome 159.0.8154.58(WSL2, Playwright `channel="chrome"`, 헤드리스) |

## 결과 해석

- 채점 규칙은 `samples/r3/RULES.md`가 정본이다. 결과는 기록이며 미달이어도 결과를 바꾸거나 목표를 낮추지 않는다.
- 11쪽 샘플(K1): 정답 76블록마다 출력 블록 하나를 대응시켜(글: 같은 구간 출력 글 블록 중 LCS 최대 단일 블록, 그림: 같은 쪽 그림 순서) 종류·텍스트(공백 제거 완전 일치)·순서(대응 위치가 앞 정답 블록보다 엄격히 뒤)·원본 쪽을 각각 센다. 대응표(`rows[].mappedTo`)가 정답 ID ↔ 출력 blockId다. 그림 비율의 원본 값은 원본 PDF 그림 객체 경계(pypdfium2, 파서 아님)로 잰다.
- T35 세트(K2·K4): 문서별 재현율·순서쌍 정확도(각 98%), 그림–캡션·원본 쪽(100%), 비율 ±1%, bbox 0~1, 생성 의심(`cov<0.9`, 1개라도 있으면 사람 대조 전까지 판정 보류), 실패 문서, 미지원 요소 처리(생략·원문 글자·부분)를 적는다.
- 그림 비율은 좌표(bbox × 보이는 쪽 크기)와 그림 픽셀(assets 폭·높이)이 둘 다 있으면 **둘 다** ±1% 안이어야 통과로 센다.
- RULES §3 동률 규칙은 DEC-290(2026-12-16 사용자 결정)으로 "이어 붙인 수가 적은 것 → 시작 출력 블록 번호가 작은 것"이다. 후보 엔진을 실행하기 전 서버 기준선에서 발견한 측정 결함 수정이며 임계·정답은 그대로다. 수정 뒤 서버 기준선: ko-a·ko-b·ko-c 순서쌍 100%, en-a 94.8%, en-b 98.0%, en-c 96.0%.
- 전송량(K8): Playwright 컨텍스트 요청 이벤트(Web Worker 요청 포함, 응답 본문 압축 전송 크기 + 응답 헤더 크기) 합에서 입력 PDF(`/samples/`, `/extra/`)만 빼고 벤치 페이지 자체 파일까지 모두 센다(보수적). 상한 15 MB = 15,000,000 B.
