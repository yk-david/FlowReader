# bench/r3 — R3 G1 벤치 하네스 (T36·T37)

PRD3 G1 비교(T36~T39)에 쓰는 벤치 하네스다. 제품 코드(`frontend/`, `backend/`)와 분리되어 있고 배포하지 않는다. 서버 Docling 기준선은 제품 어댑터를 **import만** 한다(코드 변경 0). Railway·외부 주소 호출 0, 외부 LLM 호출 0.

## 구성

| 파일 | 담당 | 내용 |
|---|---|---|
| `web/` | generator-frontend | 정적 벤치 페이지(엔진 초기화 → 구간 변환(Web Worker) → 제품 Block 형식 어댑터 → 첫 문단 표시, 단계별 시각 JSON) |
| `serve.py` | generator-backend | 표준 라이브러리 정적 서버. `127.0.0.1:8020`, COOP/COEP(cross-origin isolation), gzip 전송, `no-store` |
| `run_quality.py` | generator-backend | Playwright + 시스템 Chrome으로 벤치 페이지를 열어 문서·구간 변환, 구간 순서(K3), 오류 입력(K3), 전송량(K8) 기록. T37: `--path nomodel|int8-cpu|fp32-webgpu`, 버튼 전 모델 요청(C6), 규칙/모델 단계(C8), 모델 파일 SHA-256(C7) |
| `server_baseline.py` | generator-backend | 서버 Docling 2.157.0 기준선(DEC-274, 로컬 동일 버전·설정) |
| `score.py` | generator-backend | 정답 대조(`samples/r3/RULES.md`, DEC-275·282·283·290). 정답·규칙은 읽기만 |
| `diagnose.py` | generator-backend (T52) | 읽기 전용 진단: 엔진 원본(`--save-raw`) ↔ 결과 연결 전수(C2), 이전 결과와 블록 시퀀스 대조(C4), 남은 미달(순서쌍·그림 비율·생성 의심) 원인 분류표(C6, DEC-322), 저장 결과 재채점 불변 확인(C7). 채점은 `score.py` 함수 그대로 |
| `tests/` | generator-backend | `score.py`·`serve.py`·`run_quality.py`·`server_baseline.py`·`diagnose.py` 단위 테스트(M) + 실제 Docling 기준선 1개(R) |
| `out/` | (Git 제외) | 결과 원문 JSON·그림 PNG, `--save-raw`면 `out/<label>/raw/<결과 파일 이름>`에 엔진 원본 DoclingDocument(T52). 증거 폴더에는 해시·건수만 |
| `models/` | (Git 제외, T37) | 승인 뒤 받은 Heron INT8·FP32 모델 원본. `run_quality.py`가 같은 출처 `/models/`로 낸다(`serve.py` 단독 실행에는 없음). 커밋 금지 |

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
backend/.venv/bin/python bench/r3/run_quality.py --label wasm-nomodel --evidence-task T36
backend/.venv/bin/python bench/r3/run_quality.py --label wasm-nomodel --evidence-task T36 --check-against bench/r3/out/wasm-nomodel/manifest.json
backend/.venv/bin/python bench/r3/score.py --results bench/r3/out/wasm-nomodel --out docs/evidence/T36/score/wasm-nomodel

# T37 선택 모델 경로(모델은 승인 뒤 bench/r3/models/에 둔다. 자동 내려받기 0, 페이지의 downloadModel이 버튼과 같은 동작)
# 결과 폴더 기본 이름: heron-int8-cpu / heron-fp32-webgpu, 증거 docs/evidence/T37/<label>/
backend/.venv/bin/python bench/r3/run_quality.py --path int8-cpu
backend/.venv/bin/python bench/r3/run_quality.py --path int8-cpu --check-against bench/r3/out/heron-int8-cpu/manifest.json
backend/.venv/bin/python bench/r3/score.py --results bench/r3/out/heron-int8-cpu --out docs/evidence/T37/score/heron-int8-cpu
# WebGPU: --enable-unsafe-webgpu가 기본으로 붙는다. 헤드리스에서 안 되면 --headed, 그래도 안 되면 pathStatus=unsupported(exit 3)
# 어댑터가 대체(isFallbackAdapter=true, WSL2 SwiftShader)면 DEC-316대로 11쪽 샘플 3구간만, 구간당 900초, 구간 순서·K3 생략(manifest runScope)
backend/.venv/bin/python bench/r3/run_quality.py --path fp32-webgpu
# 대체 어댑터 실행(DEC-316)은 11쪽 샘플만 채점한다(T35 문서는 미실행이므로 '실패'가 아니라 비교표 '결과 없음')
backend/.venv/bin/python bench/r3/score.py --results bench/r3/out/heron-fp32-webgpu --docs sample-11p --out docs/evidence/T37/score/heron-fp32-webgpu
# 경로 나란히(C2): 열 이름은 score.json의 상위 폴더 이름
backend/.venv/bin/python bench/r3/score.py --compare docs/evidence/T36/score/server-docling/score.json \
  docs/evidence/T36/score/wasm-nomodel/score.json docs/evidence/T37/score/heron-int8-cpu/score.json \
  docs/evidence/T37/score/heron-fp32-webgpu/score.json --out docs/evidence/T37/score/compare

# 벤치 페이지만 손으로 볼 때
backend/.venv/bin/python bench/r3/serve.py            # http://127.0.0.1:8020/

# 테스트
backend/.venv/bin/python -m pytest bench/r3/tests -q -p no:cacheprovider -m "not real"   # 약 1초
backend/.venv/bin/python -m pytest bench/r3/tests -q -p no:cacheprovider -m real         # 약 15초
```

- `run_quality.py`는 `serve.py`를 같은 프로세스 스레드로 띄우고 끝나면 끈다. K3 경계 파일(31,457,280 B / +1 B)은 `samples/r3/tools/make_boundary.py`로 임시 폴더에 만들어 `/extra/`로 내보내고 끝나면 지운다.
- 벤치 페이지 자동화 계약(`window.flowBench`): `convert({url, start, end, docId})` 필수, `init()`·`checkFile({url})`·`stats()`·`downloadInfo()` 선택. 선택 항목이 없으면 그 측정은 `not_available`로 남는다(통과로 세지 않음).
- 증거: `docs/evidence/T36/server-baseline/manifest-*.json`, `docs/evidence/T36/<label>/manifest-*.json`, `docs/evidence/T36/score/<label>/score.{json,md}`.

## T52 캡션 수정·재채점·미달 진단

벤치 어댑터가 그림 자식으로 들어 있는 캡션을 내지 않던 결함(DEC-321)을 고친 뒤 맥미니(하드웨어 WebGPU)에서 세 기기 경로를 새 이름(`t52-*`)으로 다시 돌리고(DEC-323), 남은 미달을 진단한다(DEC-322). T36·T37 결과(`out/{server-docling,wasm-nomodel,heron-int8-cpu,heron-fp32-webgpu}/`)와 증거는 읽기만 한다.

### 실행 (저장소 루트, 맥미니, 포트 8020이 비어 있어야 함)

```
# 새 체크아웃이면 위 "실행"의 npm ci·vendor와 모델 파일(bench/r3/models/, SHA-256은 아래 재현 표)을 먼저 준비한다
# 1) 세 경로 × 2회(두 번째는 -r2 이름으로 남겨 원본 해시도 비교). --save-raw: out/<label>/raw/에 엔진 원본
for p in nomodel int8-cpu fp32-webgpu; do
  case $p in nomodel) l=t52-wasm-nomodel;; int8-cpu) l=t52-heron-int8-cpu;; fp32-webgpu) l=t52-heron-fp32-webgpu;; esac
  backend/.venv/bin/python bench/r3/run_quality.py --path $p --label $l --evidence-task T52 --save-raw
  backend/.venv/bin/python bench/r3/run_quality.py --path $p --label $l-r2 --evidence-task T52 --save-raw \
    --check-against bench/r3/out/$l/manifest.json      # reproducible: True, exit 0 / "raw hashes same"은 기록만
done
# 2) 채점: T52 세 경로 + 서버 열(T36 결과 재사용, 서버 어댑터 변경 0) + 수정 전 T37 두 모델 경로
for l in t52-wasm-nomodel t52-heron-int8-cpu t52-heron-fp32-webgpu server-docling heron-int8-cpu heron-fp32-webgpu; do
  backend/.venv/bin/python bench/r3/score.py --results bench/r3/out/$l --out docs/evidence/T52/score/$l
done
# 3) 4경로 비교표와 수정 전후 대조표(열 이름 = score.json 상위 폴더 이름)
S=docs/evidence/T52/score
backend/.venv/bin/python bench/r3/score.py --compare $S/server-docling/score.json $S/t52-wasm-nomodel/score.json \
  $S/t52-heron-int8-cpu/score.json $S/t52-heron-fp32-webgpu/score.json --out $S/compare-4paths
backend/.venv/bin/python bench/r3/score.py --compare $S/heron-int8-cpu/score.json $S/t52-heron-int8-cpu/score.json \
  $S/heron-fp32-webgpu/score.json $S/t52-heron-fp32-webgpu/score.json --out $S/compare-before-after
# 4) 진단(C2 원본 연결 전수 + C4 변경 영향 + C6 미달 진단표). FP32는 dump_raw.py 원본과 해시 대조
backend/.venv/bin/python bench/r3/diagnose.py --results bench/r3/out/t52-heron-fp32-webgpu \
  --before bench/r3/out/heron-fp32-webgpu --server bench/r3/out/server-docling \
  --raw-reference docs/evidence/diag-captions --out docs/evidence/T52/diagnose/t52-heron-fp32-webgpu
backend/.venv/bin/python bench/r3/diagnose.py --results bench/r3/out/t52-heron-int8-cpu \
  --before bench/r3/out/heron-int8-cpu --server bench/r3/out/server-docling --out docs/evidence/T52/diagnose/t52-heron-int8-cpu
backend/.venv/bin/python bench/r3/diagnose.py --results bench/r3/out/t52-wasm-nomodel \
  --before bench/r3/out/wasm-nomodel --server bench/r3/out/server-docling --out docs/evidence/T52/diagnose/t52-wasm-nomodel
# 사람이 분류를 확정한 행은 --classify <JSON {행 키: {class, action?, note?, evidence?}}>로 덮는다(classSource=manual)
# 5) C7 채점 불변: 저장 결과를 지금 score.py로 다시 채점해 저장된 score.json과 판정·수치 필드 대조(같으면 exit 0)
backend/.venv/bin/python bench/r3/diagnose.py --rescore-check bench/r3/out/heron-int8-cpu \
  docs/evidence/T37/e2e/round3/score/heron-int8-cpu/score.json --out docs/evidence/T52/rescore/heron-int8-cpu
```

- `--save-raw`(C2): 품질 변환에만 페이지 `convert({..., includeRaw: true})`를 보내 결과의 `rawDocument`(엔진이 낸 DoclingDocument JSON 문자열, 어댑터·쪽 번호 환산 전)를 UTF-8 바이트 그대로 `out/<label>/raw/<결과 파일 이름>`에 쓴다. `docs/evidence/diag-captions/dump_raw.py`(JSON.parse 가로채기)와 같은 문자열을 받으므로 같은 해시여야 한다(C2, `diagnose.py --raw-reference`로 대조). 결과 JSON에서는 `rawDocument`를 떼어 결과 파일·블록 해시는 `--save-raw` 없는 실행과 같다. manifest `rawFiles`에는 SHA-256·바이트·항목 수·쪽만 둔다. 캐시 적중·엔진 오류면 `rawDocument`는 null(`present: false`).
- `diagnose.py` C2: 어댑터를 import하지 않고 DEC-321 규칙(그룹은 자식만, body 층만, 그림 안으로 내려가지 않음, 내보낸 그림 바로 뒤에 그림 직속 자식 중 caption만)을 따로 적어 원본에서 "내야 할 블록"을 다시 만든 뒤 결과와 kind·text·page·bbox를 하나씩 맞추고, 그림 `captions` 참조 ↔ `captionBlockId`(첫 그림만 연결)를 전수 대조한다. 블록 + `skippedItems` = 순회 항목 + 내지 않은 그림 자식 수도 본다.
- `diagnose.py` C6 자동 분류 규칙은 `classify_order`·`classify_aspect`·`classify_suspect` 문서 문자열에 있다. 자동 분류는 제안이며, 근거(서버 출력 대조·재실행)로 확정한 분류는 `--classify`로 남긴다. 생성 의심은 원본 PDF 텍스트층(pypdfium2) 자동 대조까지만 하고 상태는 판정 보류(RULES §9 사람 대조는 T39).
- 사람 분류(`--classify`): 통합 실행에서 쓴 파일은 `docs/evidence/T52/diagnose/classify.json`(Git 제외)이고 내용은 아래 "진단 분류표"의 manual 행과 같다. 새 체크아웃에서 이 파일 없이 돌리면 자동 분류만 나온다(4)의 두 모델 경로 명령 끝에 `--classify docs/evidence/T52/diagnose/classify.json`을 붙인 것이 통합 실행).
- 벤치 Node 테스트: `node --test bench/r3/web/tests/*.test.mjs`(36개, 약 8초). `npm --prefix bench/r3 test`(`node --test web/tests/`)는 Node 26에서 폴더 인자를 모듈로 읽어 실패한다(package.json은 이 작업 범위 밖이라 그대로).

### 결과 요약 (2026-12-16 맥미니 통합 실행)

서버 열은 `bench/r3/out/server-docling`(맥미니, 2026-12-16 20:30 생성, T37 라운드 3 채점과 같은 결과)이다. 이 결과는 지금 `score.py`와 T36 시점 `score.py`(4e802a3) 모두 순서쌍 6문서 100%로 채점된다. DEC-290 Reason·위 "결과 해석"의 참고값(서버 en-a 94.8%, en-c 96.0%)은 T36 WSL2 서버 실행 값이며 **현재 비교 기준선이 아니다**(서버 재실행 0, 원인은 환경 차이로 추정, 확인 안 함).

4경로(같은 정답·같은 산식, `docs/evidence/T52/score/compare-4paths/compare.md`):

| 항목 | server-docling | t52-wasm-nomodel | t52-heron-int8-cpu | t52-heron-fp32-webgpu |
|---|---|---|---|---|
| 11쪽 네 항목 / 그림–캡션 | 76/76 · 3/3 | 1/76 · 0/3 | 76/76 · 3/3 | 76/76 · 3/3 |
| ko-a | 통과 | 미달 | 미달(비율) | 통과 |
| ko-b | 통과 | 판정 보류(생성 의심 1) | 판정 보류(생성 의심 1, 비율) | 판정 보류(생성 의심 1, 비율) |
| ko-c | 통과 | 미달 | 통과 | 통과 |
| en-a | 미달(비율) | 미달 | 미달(순서쌍 93.1%) | 미달(순서쌍 94.8%, 비율) |
| en-b | 통과 | 미달 | 판정 보류(순서쌍 94.1%, 비율, 생성 의심 1) | 판정 보류(순서쌍 94.1%, 비율, 생성 의심 1) |
| en-c | 통과 | 미달 | 판정 보류(순서쌍 96.0%, 비율, 생성 의심 1) | 판정 보류(순서쌍 96.0%, 생성 의심 1) |

수정 전후(T37 → T52, `docs/evidence/T52/score/compare-before-after/compare.md`): 두 모델 경로 모두 11쪽 그림–캡션 0/3 → 3/3, 전수 일치 False → True(네 항목 70/76 → 76/76). T35 그림–캡션은 수정 전 INT8 ko-a 1/3·ko-b 1/2·ko-c 1/2·en-a 0/3·en-b 0/2·en-c 0/2, FP32 ko-a 1/3·ko-b 1/2·ko-c 0/2·en-a 0/3·en-b 0/2·en-c 0/2 → 수정 뒤 두 경로 6문서 모두 n/n(3/3·2/2·2/2·3/3·2/2·2/2). 재현율 99.24~99.78% → 99.88~100%, en-c 순서쌍 94.0% → 96.0%(캡션 블록 대응, 나머지 문서 순서쌍은 같음). 통과 문서: INT8 0 → 1(ko-c), FP32 0 → 2(ko-a·ko-c). 모델 없는 경로는 블록 해시 17/17 동일(캡션이 그림 자식인 원본이 없음).

변경 영향(C4, `docs/evidence/T52/diagnose/<label>/diagnose.md`): 추론 출력 해시는 T37과 17/17 같고, 블록 차이는 그림 자식 캡션 추가(+번호 재배정)뿐(INT8 12구간, FP32 13구간, 나머지 동일). 원본 연결(C2): `captions` 참조 그림 INT8 14·FP32 15 전부 연결 맞음, 누락·오연결 0, 블록+건너뜀 = 순회 항목 수. FP32 원본 17개가 `dump_raw.py` 원본과 SHA-256 같음. 재현: 세 경로 모두 2회 실행 `reproducible: True`, 원본 해시도 같음(`raw hashes same: True`).

### 진단 분류표 (C6, DEC-322, 두 모델 경로)

| 유형 | 항목 | INT8 | FP32 | 분류 | 근거·시도한 것 |
|---|---|---|---|---|---|
| 순서쌍 | ko-b p7 b037>b038, en-b p3 b014>b015, en-c p8 b043>b044 (회전 쪽) | 틀림 | 틀림 | 엔진 규칙 단계(manual) | 자동 분류는 래스터 방향 후보였다. 같은 쌍이 모델 없는 경로(래스터 없음)에서도 틀리고, 회전 쪽을 엔진 쪽 크기와 같은 무회전 틀로 다시 그린 재실행에서도 틀림. 서버는 맞음 |
| 순서쌍 | en-b p3 b013>b014 (회전 쪽) | 틀림 | 틀림 | 미확정(manual) | 무회전 틀 재실행에서도 틀림, 모델 없는 경로·서버는 맞음 → 모델 영역과 엔진 후처리 중 어느 쪽인지 원본만으로 못 가름 |
| 순서쌍 | en-c p2 b008>b009, en-a p11 b063>p12 b064 | 틀림(둘 다) | en-c만 | 엔진 규칙 단계(auto) | 다른 출력 블록으로 대응됐는데 순서가 반대(읽기 순서 단계) |
| 순서쌍 | en-a p6 b032>b033·b033>b034·b036>p7 b037, en-b p6 b033>b034 | 틀림 | 틀림 | 미확정(auto) | 정답 글 여러 개가 출력 블록 하나로 합쳐짐(영역 병합). 서버(같은 가중치)는 나눔 → 가중치 탓으로 단정 못 함 |
| 그림 비율(좌표) | INT8: fig-1(11쪽)·ko-a-fig3·ko-b-fig1·en-b-fig1·en-c-fig1 / FP32: ko-b-fig1·ko-b-fig2·en-a-fig1·en-b-fig1 | 오차 1.0~1.3% | 오차 1.1~1.6% | 미확정(auto) | 엔진 쪽 크기 = 정답 `displaySizePt`(±0.5pt)·회전 0, 원본 bbox(pt) 비율 = 결과 좌표 비율 → 어댑터·정규화 원인 아님. 그림 영역 경계(모델 영역 + 엔진 후처리)를 원본만으로 못 가름. 픽셀 비율은 모두 1% 안 |
| 생성 의심 | ko-b 6–10 p7, en-c 6–10 p8 (회전 쪽) | 각 1 | 각 1 | 미확정(manual) | 텍스트층 덮임률 1.0(원본에 있는 글, 정답 4블록 병합). 무회전 틀 재실행에서는 이 의심이 사라지지만 같은 규칙으로 270° 쪽(ko-c p4·en-b p3)이 새로 틀려(ko-c 순서쌍 100→94%, en-b 94.1→92.2%, 재현율 하락) 일반 규칙 개선이 아님 → 벤치 코드 변경 0 |
| 생성 의심 | en-b 6–10 p6 | 1 | 1 | 미확정(auto) | 텍스트층 덮임률 1.0, 정답 4블록 병합. 서버는 나눠 냄 |

- 어댑터·벤치로 확정된 원인: 없음(캡션 결함 DEC-321은 이 작업에서 고침). 채점 구현 의심: 없음. 생성 의심 상태는 모두 판정 보류 그대로(RULES §9 사람 대조는 T39).
- 회전 쪽 래스터 틀 실험(벤치 코드 변경 없이 Playwright 경로 가로채기로 `raster.js`만 바꿔 회전 쪽 4구간 재실행): `docs/evidence/T52/generator-backend/integration/raster-rotation-exp/`. 관측: 지금 벤치는 회전 쪽을 보이는 방향(가로)으로 그려 엔진 쪽 크기(무회전, 세로)와 가로·세로가 바뀐 채 넣는다(`sizeMismatches`). 90° 쪽과 270° 쪽의 반응이 반대라 엔진이 기대하는 틀을 정하지 못했다(후속 후보).
- 서버 어댑터 후속 후보: 그림 비율 미달은 정규화 원인이 아니므로 서버 어댑터(`backend/app/segments.py`)에 같은 결함 후보 없음. 서버 en-a 비율 미달은 서버 자체 출력 값.
- 증거(Git 제외): 실행 manifest `docs/evidence/T52/<label>/`, 실행 로그·실험 `docs/evidence/T52/generator-backend/integration/`, 채점 `docs/evidence/T52/score/<label>/`, 비교표 `docs/evidence/T52/score/compare-{4paths,before-after}/`, 진단 `docs/evidence/T52/diagnose/<label>/`, 채점 불변 `docs/evidence/T52/rescore/<label>/`.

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
| 실행 환경(T52 맥미니) | Mac mini(Mac16,11, Apple M4 Pro, 14 논리 코어, 메모리 64 GB, macOS 27.3), 시스템 Google Chrome 159.0.8154.60 헤드리스, `crossOriginIsolated=true`, 추가 전송 5,525,476 B, 2회 블록·원본 해시 동일(2026-12-16) |

### 기기 경로: 선택 모델 (T37)

승인(DEC-297~299, 사용자 2026-12-16)으로 정해진 값은 아래에 적었다. "(실행 뒤)" 칸은 통합 실행 manifest(`modelFiles`·`pathSetup`·`pathChecks`·`webgpu`·`network`)와 페이지 결과 JSON에서 옮긴다.

| 항목 | Heron INT8 + ONNX Runtime Web (CPU/WASM) | Heron FP32 + WebGPU |
|---|---|---|
| 런타임 이름·버전 | npm `onnxruntime-web@1.30.0`(MIT, `--save-exact --ignore-scripts`, integrity sha512-q0y+JrrtukXSzsBWEMccVfqX25LRmosXHF+CaRJmg8pZClzcV7svNc4rKY3jL02Vb7QmRMDs1SigqR4CXAfKYQ==), `ort.wasm.min.mjs`(DEC-297) | 같은 패키지 `ort.webgpu.min.mjs`(native WebGPU EP, JSEP 안 씀, DEC-297) |
| 런타임 파일 SHA-256 | `ort.wasm.min.mjs` 50,126 B `219e6a1fc8a9938268d18efca3c91d310bd2f4a59bbd13744df5b2b7fc6cee3b`, `ort-wasm-simd-threaded.mjs` 24,381 B `e13f7f94fc51b4ca72b12faeb1ee95f4ace6dfbc8939bc718aabdc0a27c4299b`, `ort-wasm-simd-threaded.wasm` 14,239,897 B `3398c10d07d229bd91b364548e130e0e51a8e5704b88c7c083ebbeb78842dee2`(`web/vendor/onnxruntime-web/vendor.json`과 같음) | `ort.webgpu.min.mjs` 66,349 B `3dffff71811bc13a3a3d9591c57ca5ee5735b8f5f3eaf789510b02bb040ae3a0`, `ort-wasm-simd-threaded.asyncify.mjs` 53,057 B `3d1c85995364bb643302fc6fd877a0c3ba5ae72401815e0f24828a53d9191e28`, `ort-wasm-simd-threaded.asyncify.wasm` 26,781,914 B `39f9f0894d478800487ed9f7dbe92618498db320cf55c8e3d89adff8dce658da` |
| 쪽 래스터화 | npm `pdfjs-dist@6.5.438`(Apache-2.0, `--omit=optional`, 메인 스레드 canvas, scale 2.0, 요청 구간 쪽만, DEC-299) | 같음 |
| 모델 파일·크기·SHA-256 | `layout_heron_int8.onnx` 68,695,321 B `c6d2a3a6db5ce6b2b7565195bceab58ef0b53389413323588e4038dcd90c70be`(DEC-298). 실행기가 직접 잰 값은 manifest `modelFiles` | `layout_heron.onnx` 172,208,540 B `2150792a080e2f63894cc6f0d4208a6d531c191d4804b8f35a694ca455874680` |
| 모델 출처 | docling.rs GitHub 릴리스 스냅샷 `models-v1-df257987d1fc`(바이트 고정), 상류 원본 `docling-project/docling-layout-heron@8f39ad3c`(서버 기준선과 같은 가중치), 고지 `SHA256SUMS`·`MODELS_NOTICE.md`·`LICENSE-Apache-2.0.txt` | 같음 |
| 라이선스·재배포 조건 | Apache-2.0(재배포 가능, 라이선스 사본·NOTICE 고지 유지·변경 표시). 받은 `MODELS_NOTICE.md`(10,763 B `219208f5…`) 대조: "RT-DETR layout model `layout_heron.onnx`; `layout_heron_int8.onnx`, a post-training static INT8 quantization of it", 출처 `docling-project/docling-layout-heron@8f39ad3c…`, Apache-2.0, "All the upstream licenses permit redistribution with attribution". 제품 반영 여부는 T39 | 같음 |
| 받는 방식 | 개발자가 한 번 받아 SHA-256 검증 뒤 `bench/r3/models/`(Git 제외), 같은 출처 `/models/`로 서빙. 페이지는 버튼(`downloadModel`)을 눌러야 받음 | 같음 |
| 실행 설정 | 통합 실행(2026-12-16, 실제 정적 서버 127.0.0.1:8020, COOP/COEP): `crossOriginIsolated=true`(페이지·모델 Worker 모두), `numThreads=8`(16 논리 코어 → min(16, 8)), SIMD 항상(ORT 1.30은 SIMD 빌드만), proxy 끔, `graphOptimizationLevel=all`, 실행 제공자 `["wasm"]`, 세션 생성 954 ms(manifest `runtime`·`pathSetup.downloadModel`) | 실행 제공자 `["webgpu"]`, 어댑터 google/swiftshader `isFallbackAdapter=true`(하드웨어 GPU 아님), Chrome 인자 `--enable-unsafe-webgpu`, 헤드리스, `numThreads=8` 기록, 세션 생성 1,813 ms |
| 지원 연산·폴백 | 단일 실행 제공자 wasm, 실행 제공자 폴백 없음. 세션 로그는 미사용 초기값 제거 경고 1줄(`onnx::Einsum_1919`)뿐. `pathChecks.backendOk=true`(17결과) | WebGPU 세션 성공, wasm 폴백 0(`webgpuFallbackToWasm=false`, `backendMismatch` 0). ORT 경고: "Some nodes were not assigned to the preferred execution providers … ORT explicitly assigns shape related ops to CPU"(shape 연산 일부 CPU 배정, 노드 목록은 최소 빌드라 미확인) |
| 규칙/모델 단계(C8) | 결과 `stages[].kind` = rule·model, manifest `pathChecks.stagesOk`, 채점표 `run` 줄 | 같음 |
| 추론 출력 해시(C5) | 결과 `inference.outputSha256`(DEC-311, 증거 manifest `results[].inference`). 예: 11쪽 1–5 `503ba65f…`(5회) | 11쪽 1–5 `4698e4c6…`, 6–10 `69f53278…`, 11 `3fbe9761…`. INT8과 추론 해시는 다르지만 11쪽 세 구간의 블록 해시는 INT8과 같음 |
| 버튼 전 모델 요청(C6) | `network.beforeDownload`: 모델 GET 0, HEAD 0, `autoModelDownload=false`(구간 순서·새 컨텍스트 포함 `autoModelDownloadAnyContext=false`) | 같음(GET 0, HEAD 0) |
| 전송량(K8) | 실측 68,496,579 B ≤ 100,000,000 B(모델 55,803,654 B gzip 전송 포함, 입력 PDF 제외, 외부 요청 0) | 실측 171,693,436 B ≤ 200,000,000 B(모델 158,986,944 B gzip 전송 포함, 외부 요청 0). 상한 안 |
| 재현 | 2회 실행 `--check-against` 블록·그림 해시 + 모델 파일 SHA-256 + 추론 출력 해시 모두 같음(`reproducible: True`, exit 0, 2026-12-16) | 2회 실행(DEC-316 11쪽 3구간, 구간당 약 5분, 1회 약 11분) `--check-against` 블록·그림 해시 + 모델 파일 SHA-256 + 추론 출력 해시 모두 같음(`reproducible: True`, exit 0, 2026-12-16 통합 확인, 두 번째 결과 `--label heron-fp32-webgpu-r2`) |
| 실행 환경 | WSL2(Linux 6.18, 16 논리 코어, 메모리 7 GB), 시스템 Chrome 159(헤드리스) | WSL2: 하드웨어 WebGPU 미지원, SwiftShader(`isFallbackAdapter=true`) 실행은 연산 결과·품질 증거로만(GPU 성능 주장 0, DEC-300). 11쪽 샘플 3구간만, 구간당 상한 900초(DEC-316, manifest `runScope`): 추론 1–5 293 s, 6–10 286 s, 11 56 s. 하드웨어 GPU와 T35 6문서는 맥미니에서 따로 |
| 실행 환경(T52 맥미니, 2026-12-16) | Mac mini(Mac16,11, Apple M4 Pro, 14 논리 코어 `hardwareConcurrency=14`, 메모리 64 GB, macOS 27.3), 시스템 Google Chrome 159.0.8154.60 헤드리스, `numThreads=8`, 실행 제공자 `["wasm"]`, 모델 `layout_heron_int8.onnx` SHA-256 `c6d2a3a6db5ce6b2b7565195bceab58ef0b53389413323588e4038dcd90c70be`, 추가 전송 68,497,457 B, 2회 블록·그림·모델·추론·원본 해시 동일 | 같은 기기·브라우저, WebGPU 어댑터 vendor `apple`·architecture `metal-3`·`isFallbackAdapter=false`(하드웨어), 실행 제공자 `["webgpu"]`, wasm 폴백 0, `numThreads=8` 기록, 모델 `layout_heron.onnx` SHA-256 `2150792a080e2f63894cc6f0d4208a6d531c191d4804b8f35a694ca455874680`, 추가 전송 174,619,432 B, T35 6문서 포함 전 구간(DEC-316 범위 제한 없음), 2회 해시 동일 |

## 결과 해석

- 채점 규칙은 `samples/r3/RULES.md`가 정본이다. 결과는 기록이며 미달이어도 결과를 바꾸거나 목표를 낮추지 않는다.
- 11쪽 샘플(K1): 정답 76블록마다 출력 블록 하나를 대응시켜(글: 같은 구간 출력 글 블록 중 LCS 최대 단일 블록, 그림: 같은 쪽 그림 순서) 종류·텍스트(공백 제거 완전 일치)·순서(대응 위치가 앞 정답 블록보다 엄격히 뒤)·원본 쪽을 각각 센다. 대응표(`rows[].mappedTo`)가 정답 ID ↔ 출력 blockId다. 그림 비율의 원본 값은 원본 PDF 그림 객체 경계(pypdfium2, 파서 아님)로 잰다.
- T35 세트(K2·K4): 문서별 재현율·순서쌍 정확도(각 98%), 그림–캡션·원본 쪽(100%), 비율 ±1%, bbox 0~1, 생성 의심(`cov<0.9`, 1개라도 있으면 사람 대조 전까지 판정 보류), 실패 문서, 미지원 요소 처리(생략·원문 글자·부분)를 적는다.
- 그림 비율은 좌표(bbox × 보이는 쪽 크기)와 그림 픽셀(assets 폭·높이)이 둘 다 있으면 **둘 다** ±1% 안이어야 통과로 센다.
- RULES §3 동률 규칙은 DEC-290(2026-12-16 사용자 결정)으로 "이어 붙인 수가 적은 것 → 시작 출력 블록 번호가 작은 것"이다. 후보 엔진을 실행하기 전 서버 기준선에서 발견한 측정 결함 수정이며 임계·정답은 그대로다. 수정 뒤 서버 기준선: ko-a·ko-b·ko-c 순서쌍 100%, en-a 94.8%, en-b 98.0%, en-c 96.0%.
- 경로 상태(T37): `pathStatus`는 ready·not_available(페이지에 `downloadModel` 없음)·unsupported(`webgpu_unavailable` 등)·failed. ready가 아니면 변환·재현 비교를 하지 않고 exit 3. API 존재만으로 ready가 되지 않는다(`downloadModel`이 `ok: true`를 돌려줘야 함, PRD3 K6).
- 규칙/모델 단계(C8): 결과 JSON `stages: [{name, kind: "rule"|"model", ms?}]`. 모델 없는 경로는 모델 단계 0, 모델 경로는 1개 이상이어야 맞음. `stages`가 없으면 "표기 없음"(통과로 세지 않음).
- 전송량(K8): Playwright 컨텍스트 요청 이벤트(Web Worker 요청 포함, 응답 본문 압축 전송 크기 + 응답 헤더 크기) 합에서 입력 PDF(`/samples/`, `/extra/`)만 빼고 벤치 페이지 자체 파일까지 모두 센다(보수적). 상한 15 MB = 15,000,000 B.
