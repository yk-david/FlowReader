# bench/r3 MEASURE — T38 실측 절차서 (PRD3 K5~K8, §8.2)

T38(G1-C)에서 기기 경로(`nomodel`·`int8-cpu`·`fp32-webgpu`)와 Railway 경로의 시간·지속 실행·전송량을 재는 절차다. 근거: PRD3 §4·§6.2 K5~K8·§8.2, DEC-266·269·271·274·331·332. **목표 미달은 미달로 기록한다(목표 하향 0, DEC-266).** 측정 못 한 조합은 이유와 함께 NOT TESTED(미수행)로 남긴다.

## 0. 공통 규칙

- 실측 환경(DEC-271): iPhone 18 Pro Max Safari(`iphone-safari`)·홈 화면 웹앱(`iphone-webapp`), 데스크톱 Chrome WSL2(`wsl2-chrome`), 맥미니 Safari(`mac-safari`)·Chrome(`mac-chrome`). 맥이 없으면 `mac-*`와 iPhone의 Railway 경로는 NOT TESTED로 대기한다(DEC-332).
- 같은 기기·같은 네트워크·같은 입력으로 경로를 비교한다. 경로마다 같은 문서·구간을 **최소 5회**. 5회 미만이면 집계표가 `표본 부족`으로 적는다(통과로 세지 않음).
- 기기 경로는 **캐시 사용 안 함**(벤치 측정 모드 기본값)으로 잰다. 캐시 적중을 변환 횟수·지속 실행 회수에 넣지 않는다.
- 측정 기기·서빙 기기(WSL2 PC)의 **절전을 끈다**(Windows: 설정 → 시스템 → 전원 → 화면·절전 "안 함", 측정 끝나면 되돌림. 깨운 직후 측정은 10시간 이상 걸린다, DEC-331). iPhone은 자동 잠금 "안 함", 저전력 모드 끔, 비행기 모드 아님.
- 기록 전에 iPhone 화면 밝기·충전 상태(충전 중/아님, 배터리 %)를 적는다(`env.brightness`, `env.battery`).
- 개인 문서·인증 정보는 원자료에 넣지 않는다. 입력은 자체 제작 시험 PDF(`samples/sample-11p.pdf`, `samples/r3/`)와 그 사본뿐이다.
- 외부 LLM 호출 0. 제품 `frontend/`·`backend/`·배포 설정은 바꾸지 않는다.

## 1. 준비 (WSL2, 저장소 루트)

```
# 엔진·모델(새 체크아웃이면, README "실행" 절)
npm --prefix bench/r3 ci --ignore-scripts && npm --prefix bench/r3 run vendor
# 모델 경로를 잴 때: bench/r3/models/ 에 Heron INT8·FP32(README 재현 표의 SHA-256)

# cloudflared(DEC-332): 프로젝트 폴더에만, PATH 등록 없음, 계정·로그인 없음
mkdir -p bench/r3/tools
curl -fsSL -o bench/r3/tools/cloudflared-linux-amd64 \
  https://github.com/cloudflare/cloudflared/releases/download/2026.12.1/cloudflared-linux-amd64
sha256sum bench/r3/tools/cloudflared-linux-amd64
#   기대값(릴리스 본문 "SHA256 Checksums"와 GitHub 자산 digest가 같은 값):
#   0b11d07d65a43a66da5f9a883a8defe8aa5da0d69b4cfcf461601cd32cbf7657
chmod 755 bench/r3/tools/cloudflared-linux-amd64
git check-ignore -v bench/r3/tools/cloudflared-linux-amd64   # .gitignore:bench/r3/tools/ 이어야 함
# 되돌리기: rm -rf bench/r3/tools
```

## 2. 벤치 페이지 서빙과 터널

```
# 결과 수집이 켜진 벤치 서버(127.0.0.1:8020, 루프백만). 모델 경로를 재면 --models
backend/.venv/bin/python bench/r3/serve.py --models
# iPhone용 HTTPS: 다른 터미널에서 quick tunnel(나가는 연결만, 포트 포워딩 불필요)
bench/r3/tools/cloudflared-linux-amd64 tunnel --no-autoupdate --url http://127.0.0.1:8020
#   출력된 https://<임의>.trycloudflare.com 주소를 iPhone Safari로 연다
```

- 터널로 보이는 것은 벤치 페이지(`bench/r3/web/`), 자체 제작 시험 PDF(`/samples/`), `--models`면 승인된 모델(`/models/`), `--extra DIR`면 그 폴더뿐이다. 제품·비밀번호 없음.
- **터널 하나 안에서 끝낸다**: 터널을 다시 열면 주소(출처)가 바뀌어 iPhone 브라우저 저장소(저장 구간·내려받은 자산)와 홈 화면 웹앱이 새 출처로 갈린다. "앱 재실행 후 엔진 초기화"와 "저장 구간 재열기"는 같은 터널 주소에서 최초 다운로드 → 재실행 → 재열기까지 한 번에 잰다. 측정 중 터널이 끊기면 그 회차는 버리고(원자료에 `ok:false`, `error:"tunnel_lost"`) 새 터널에서 그 환경의 재실행·재열기 측정을 처음부터 다시 한다.
- 홈 화면 웹앱(`iphone-webapp`): Safari로 터널 주소를 연 뒤 공유 → 홈 화면에 추가 → 홈 화면 아이콘으로 연다(standalone, `env.displayMode = standalone`). 이 웹앱은 그 터널 주소에 묶이므로 터널을 다시 열면 다시 추가한다.
- 앱 완전 종료: iPhone은 앱 전환기에서 Safari(또는 웹앱)를 위로 밀어 닫는다. 데스크톱은 탭이 아니라 브라우저 창 전체를 닫는다.
- 수집 확인: `docs/evidence/T38/raw/<envId>.jsonl`에 줄이 늘어나는지 본다(Git 제외).

## 3. 측정 시점 정의 (기준 시점, `basis`)

모든 시간은 같은 정의를 쓴다. 정의가 다른 값은 집계표에서 `기준` 열로 나뉘어 섞이지 않는다.

| 시점(`metric`) | 시작 | 끝 | 비고 |
|---|---|---|---|
| `download` 최초 자산 다운로드 | 빈 저장소에서 자산 요청 시작 | 그 경로 자산(엔진·모델) 수신 끝 | 변환 시간과 합치지 않는다. 터널 영향이 있으니 `env.tunnel`로 표시 |
| `init` 재실행 후 엔진 초기화 | 앱 완전 종료·재실행 뒤 초기화 시작 | 엔진 준비 완료 | 다운로드 없음(저장된 자산) |
| `first` 첫 문단 표시(첫 5쪽) | 파일 선택 확정(파일 입력 `change` 이벤트, 고정 문서는 측정 버튼 `click`) | 요청 구간(1–5) 문단 블록이 DOM에 있고 높이 > 0인 첫 애니메이션 프레임 | 실행 초기화 포함, 최초 다운로드 제외 |
| `next` 다음 구간 | '다음 구간' `click` | 6–10쪽 문단 블록이 높이 > 0인 첫 애니메이션 프레임 | 미리 읽기 없음 |
| `reopen` 저장 구간 재열기 | 재실행 뒤 목록에서 문서 선택 `click` | 저장된 본문 첫 문단 표시 | 재변환 0·문서 전송 0(`counts.conversions`, `counts.documentRequests`) |
| `wake` (Railway) | `/api/health` 첫 요청 | 200 응답 | 3초 이상이거나 재시도했으면 '깨움' |

`basis` 값:
- `bench-performance-now`: 벤치 페이지가 `performance.now()`로 위 시작·끝을 잰다(기기 경로, iPhone 포함).
- `playwright-ui`: `railway_measure.py run`이 파이썬 `perf_counter`로 `set_input_files`/`click` 호출 직전부터 `wait_for_function`(rAF 폴링)이 위 끝 조건을 본 순간까지. 자동화 왕복 지연(수 ms)이 더해진다.
- `inspector-console`: 맥 Safari 원격 웹 속성 보기 콘솔 스니펫(아래 §5.3). 시작·끝 정의는 `bench-performance-now`와 같다(`change`/`click` 이벤트 시각 → 문단 높이 > 0 rAF).
- `api-response`: 요청 → 응답 JSON 수신(화면 없음). Railway 캐시 적중 확인·`wake`에만 쓴다.

iPhone에서 `bench-performance-now`(기기 경로)와 `inspector-console`(Railway 경로)은 시작·끝 사건이 같아 비교한다. 다르게 잰 값(예: 스니펫을 파일 선택 뒤에 붙임)은 `ok:false`, `error:"basis_mismatch"`로 남기고 비교하지 않는다.

## 4. 기기 경로 측정 (벤치 측정 모드)

벤치 페이지 측정 모드에서 경로·문서·구간·반복 횟수를 고르고(캐시 사용 안 함 기본) 실행하면 결과가 `POST /api/results`로 자동 수집된다. 환경마다:
1. 기록: 기기·OS·브라우저(버전)·실행 모드·연결(Wi-Fi/유선/셀룰러)·밝기·배터리·절전 끔. 커밋은 `git rev-parse --short HEAD`.
2. 최초 다운로드(`download`) → 첫 문단(`first`) → 다음 구간(`next`)을 경로별 5회 이상.
3. 앱 완전 종료 → 재실행 → 엔진 초기화(`init`)·저장 구간 재열기(`reopen`) 5회 이상(같은 터널 안).
4. 지속 실행(K7): 경로마다 캐시 없이 30회 연속 구간 변환, 강제 탭 종료·새로고침·오저장 건수, 5분 연속 처리 전후 같은 5쪽 중앙값으로 `(이후 ÷ 이전 − 1) × 100`, 최대 메모리·배터리 변화·발열(관측 불가면 `null` = 미측정), 화면 숨김·과부하 때 중단과 복구 → `metric: "sustained-summary"`.
5. 전송량(K8): 앱 본체(`bytes.app`)와 추가 자산(`bytes.extra`)을 따로, 내려받기 전 크기 표시(`transfer.sizeShownBeforeDownload`), 선택 모델 자동 내려받기 수(`transfer.autoModelDownloads`, 0이어야 함) → `metric: "transfer"`.
6. WebGPU(K6, iPhone): 실제 모델 로드·실행·출력 확인까지 → `metric: "webgpu"`(`webgpu.modelLoaded/ran/outputOk`). 안 되면 미지원.

## 5. Railway 경로 측정

### 5.1 호출 수 상한과 사용량 (DEC-269·331)

- 모든 환경 합계 **실제 변환 100 · 업로드 50 · 깨우기 25**. 장부 `docs/evidence/T38/railway/ledger.json`(Git 제외). `railway_measure.py`는 요청 **전에** 예약하고 넘으면 보내지 않고 멈춘다(exit 5). 캐시 적중으로 확인된 변환은 예약을 돌려준다.
- 이 스크립트 밖(iPhone·맥 Safari 수동 측정)은 회차마다 **요청 전에** 손으로 예약한다:
  `backend/.venv/bin/python bench/r3/railway_measure.py ledger --env iphone-safari --note rep1 --add-upload 1 --add-convert 2 [--add-wake 1]` (넘으면 exit 5 → 그 회차를 하지 않는다)
- 측정 시작·끝(과 중간 확인)에 Railway 사용량 화면의 이번 달 금액을 적는다: `... railway_measure.py usage --phase start --usd 0.42`. $5 알림·$10 한도에 닿으면 즉시 멈추고 보고한다(남은 항목 NOT TESTED).
- 계획(환경 5 × 구간 2 × 서버 상태 2 × 5회): 회차 = 업로드 1 + 변환 2(첫 1–5, 다음 6–10). 깨운 직후 25회. C6a는 같은 상한 안에서 센다(§5.4).
- 서버 상태: **깨운 직후**는 요청 0으로 35분(`--idle-wait-min`) 기다려 서비스가 잠든 뒤 `/api/health`로 깨우고 바로 잰다. **준비됨**은 마지막 요청이 10분 안이고 마지막 깨움 뒤 실제 변환이 한 번 이상 있었을 때(변환기 초기화가 끝난 상태)만 잰다. 그래서 순서는 환경마다 "깨운 직후 회차 → 10분 안에 준비됨 회차"다(준비됨 측정이 따로 깨우기를 쓰지 않게).
- 캐시 회피: 회차마다 `samples/sample-11p.pdf` 끝에 PDF 주석 한 줄(실행 토큰·시각)을 붙인 사본을 쓴다(쪽·본문 동일, 바이트만 달라 documentId가 바뀜, T28 방식, samples 변경 0). 응답의 `cacheHit`으로 미적중을 확인해 `cacheHit:false`로 기록한다. `--cache-hit`이면 회차 끝에 같은 문서 1–5를 다시 요청해(업로드·변환 0) `cacheHit:true`, `basis:"api-response"`로 따로 남긴다.

### 5.2 데스크톱 Chrome (Playwright, T28 방식)

비밀번호는 `~/.flowreader_pw`에서만 읽는다(HANDOFF의 명령으로 만든 파일). 배포 주소는 `--base-url` 또는 `FLOWREADER_BASE_URL`(기본값 없음, https만).
```
# 깨운 직후 5회(약 3시간: 회차마다 35분 대기) → 바로 이어서 준비됨 5회
backend/.venv/bin/python bench/r3/railway_measure.py run --env wsl2-chrome --state after-wake --reps 5 \
  --connection wired --power-save-off --base-url https://<배포 주소>
backend/.venv/bin/python bench/r3/railway_measure.py run --env wsl2-chrome --state ready --reps 5 \
  --connection wired --power-save-off --cache-hit --base-url https://<배포 주소>
# 장부 확인
backend/.venv/bin/python bench/r3/railway_measure.py ledger
```
- 회차: 새 브라우저 컨텍스트(새 저장소) → 로그인 → 사본 업로드·첫 문단(`first`) → 몰입형 바 되돌리기 → '다음 구간'·6–10쪽 첫 문단(`next`). 서버 변환 로그로 변환 횟수를 확인한다. 실패하면 `ok:false` 기록을 남기고 예산을 지키려고 멈춘다(exit 7).
- 맥 Chrome은 맥에서 같은 명령에 `--env mac-chrome --device "Mac mini"`.
- 리허설: `--base-url http://127.0.0.1:8000`(로컬 제품 서버)이면 원자료·장부를 `docs/evidence/T38/rehearsal/`에 따로 쓴다(실측과 섞지 않음).
- exit 코드: 0 정상, 2 인자·설정, 5 상한 도달(멈춤), 6 서버 상태가 요청과 다름(깨운 직후인데 깨어 있었음 / 준비됨인데 잠들어 있었음), 7 회차 실패.

### 5.3 iPhone·맥 Safari (원격 웹 속성 보기 콘솔, 맥 필요)

제품 코드를 바꾸지 않고 런타임 콘솔에서만 계측한다. 맥 Safari → 개발자용 → iPhone → 운영 앱 탭. 회차마다:
1. `ledger`로 예약(§5.1). 사본은 `railway_measure.py copies --out docs/evidence/T38/copies --n 10`로 만들고 `serve.py --extra docs/evidence/T38/copies`로 터널에 내보내 iPhone 파일 앱에 받는다(회차마다 다른 사본).
2. 로그인한 운영 앱 첫 화면에서 아래 스니펫을 콘솔에 붙여 넣는다(파일 선택 **전에**).
3. 파일 선택 → 첫 문단 → '다음 구간' → 6–10쪽 첫 문단.
4. 콘솔에서 `copy(JSON.stringify(window.__t38))` → 맥에서 파일로 저장 → `railway_measure.py import --file <파일> --env iphone-safari --state ready --rep 1 --device "iPhone 18 Pro Max" --os-label "iOS 26.x" --connection wifi`.

```js
(() => {
  const R = (window.__t38 = []);
  const shown = (a, b) => [...document.querySelectorAll('[data-testid="reader-body"] [data-block-id][data-kind="paragraph"]')]
    .some((e) => +e.dataset.page >= a && +e.dataset.page <= b && e.getBoundingClientRect().height > 0);
  const wait = (metric, a, b, t0) => { const f = () => shown(a, b)
    ? R.push({ metric, start: a, end: b, ms: Math.round((performance.now() - t0) * 10) / 10 }) && console.log("t38", metric, R.at(-1).ms)
    : requestAnimationFrame(f); requestAnimationFrame(f); };
  document.addEventListener("change", (e) => { if (e.target.matches('[data-testid="file-input"]')) wait("first", 1, 5, performance.now()); }, true);
  document.addEventListener("click", (e) => { if (e.target.closest('[data-testid="next-segment"]')) wait("next", 6, 10, performance.now()); }, true);
  const of = window.fetch;
  window.fetch = async (...a) => { const r = await of(...a);
    if (String(a[0]).endsWith("/segments")) r.clone().json().then((j) => R.push({ kind: "seg", start: j.startPage, end: j.endPage, cacheHit: j.cacheHit })).catch(() => {});
    return r; };
  console.log("t38 timing armed");
})();
```
- 스니펫은 시간·구간·`cacheHit`만 모은다(본문·파일명 없음). `import`가 허용 키만 남기고 검사한다.
- 홈 화면 웹앱(`iphone-webapp`)도 원격 웹 속성 보기에 나타나면 같은 방법, 안 나타나면 그 조합은 NOT TESTED(이유 기록).

### 5.4 C6a 기준선 동일성 (DEC-274)

11쪽 샘플 3구간(1–5·6–10·11)의 Railway 출력 블록 해시를 T36 로컬 서버 기준선(`docs/evidence/T36/server-baseline/manifest-*.json` 최신, 없으면 `bench/r3/out/server-docling/manifest.json`)과 비교한다.
```
# 측정 원자료의 1–5·6–10 해시(사본 documentId를 원본 ID로 바꾼 뒤 계산)를 재사용하고 11만 요청: 업로드 1·변환 1
backend/.venv/bin/python bench/r3/railway_measure.py c6a --measured-raw docs/evidence/T38/raw --base-url https://<배포 주소>
# 또는 세 구간 모두 원본으로 요청(업로드 1·변환 최대 3, 그림 해시까지 비교)
backend/.venv/bin/python bench/r3/railway_measure.py c6a --base-url https://<배포 주소>
```
- 결과 `docs/evidence/T38/railway/c6a-<시각>.json`. 다르면 exit 4: **FAIL이 아니라 멈춤·보고**(DEC-274 재결정).
- 원본 사본 사이의 정규화: `blockId`·`figureBlockId`·`captionBlockId`의 `<documentId>:` 접두사만 원본 ID로 바꾼다(`backend/app/segments.py`의 blockId 형식). 본문 글자는 바꾸지 않는다.

## 6. 집계

```
backend/.venv/bin/python bench/r3/aggregate.py            # docs/evidence/T38/raw → docs/evidence/T38/aggregate/aggregate.{json,md}
```
- 원자료만 읽고(허용 키 재검사, 허용 밖 줄은 `rejectedLines`), 같은 원자료면 바이트가 같은 표를 낸다(시각 없음, 정렬).
- 표: 환경 × 경로 × 문서 × 구간 × 시점 × 서버 상태 × 캐시 적중 × 기준, n·실패·중앙값·최댓값, §4 목표와 판정, 기기/Railway(준비됨·캐시 미적중) 중앙값 비(≤ 1.25). 지속 실행·전송량 표와 환경별 §8.2 기록 항목 누락 수.
- 판정 값: `충족` · `미달` · `표본 부족`(n < 5) · `미기록` · `기록만`(목표 없는 시점) · `비교 불가`. 중앙값은 짝수 개면 가운데 두 값의 평균(Python `statistics.median`).

## 7. PRD3 §8.2 기록 항목 → 원자료 키

| 항목 | 키 |
|---|---|
| 기기 · OS · 브라우저 | `env.device` · `env.os` · `env.browser`(+`env.browserVersion`) |
| 실행 모드 | `env.displayMode`(browser/standalone), `env.servedFrom`, `env.tunnel` |
| 커밋 · 엔진 버전 | `build.commit` · `build.engineVersion`(+`ortVersion`, `modelSha256`, Railway는 `parserVersion`) |
| 연결 상태 | `env.connection` |
| 구간 · 시간 | `doc`, `start`, `end`, `metric`, `ms`, `basis`, `serverState`, `cacheHit` |
| 전송량 | `bytes.app` · `bytes.extra` · `bytes.model` · `bytes.total` |
| 증거 경로 | `evidencePath`(없으면 집계가 원자료 파일 경로를 쓴다) |

## 8. 결과 수집 계약 (`POST /api/results`)

정본은 `bench/r3/serve.py`의 `RESULT_SCHEMA`(아래 표는 그 사본, `GET /api/results/schema`로도 조회). 본문 하나 = 기록 하나(JSON 객체, 16 KB 이하).
- 201 `{"ok": true, "stored": "<envId>.jsonl"}` — `docs/evidence/T38/raw/<envId>.jsonl`에 정규화한 한 줄(키 정렬)로 덧붙인다.
- 400 `{"error": "key_not_allowed" | "value_not_allowed" | "missing_key" | "invalid_json", "key": "<점 경로>"}` — 값은 되돌려 보내지 않고 저장 0.
- 413 `too_large`(16 KB 초과), 429 `too_many_results`(서버 프로세스당 20,000건), 411 길이 없음, 404 다른 경로.
- 허용 밖 키는 어느 깊이에서든 400이다. 문자열은 정해진 짧은 형식만 받는다(기기·OS·브라우저 이름 60자, 문서 ID는 점 없는 소문자·숫자·`-`라 파일명 불가, 해시는 소문자 16진 64자, 오류는 `snake_case` 코드). 어느 키든 `.pdf`로 끝나는 문자열과 `..`이 든 문자열은 거절한다. 블록 텍스트·파일명·PDF 바이트를 담을 자리가 없다.

| 키 | 형식 | 필수 | 허용 값 |
|---|---|---|---|
| `schema` | enum | 필수 | `t38-v1` |
| `runId` | re | 필수 | `^[A-Za-z0-9_-]{1,64}$` |
| `seq` | int | 선택 | `0 ~ 1e+12` |
| `at` | re | 선택 | `^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?(Z\|[+-]\d{2}:\d{2})$` |
| `env` | 객체 | 필수 | 아래 하위 키만 |
| `env.envId` | enum | 필수 | `wsl2-chrome, mac-safari, mac-chrome, iphone-safari, iphone-webapp` |
| `env.device` | re | 필수 | `^[A-Za-z0-9 ._()+/-]{1,60}$` |
| `env.os` | re | 필수 | `^[A-Za-z0-9 ._()+/-]{1,60}$` |
| `env.browser` | re | 필수 | `^[A-Za-z0-9 ._()+/-]{1,60}$` |
| `env.browserVersion` | re | 선택, null 가능 | `^[A-Za-z0-9 ._()+/-]{1,60}$` |
| `env.displayMode` | enum | 필수 | `browser, standalone` |
| `env.servedFrom` | enum | 필수 | `wsl2, macmini, railway` |
| `env.connection` | enum | 필수 | `wifi, wired, cellular, unknown` |
| `env.tunnel` | bool | 선택 | `true/false` |
| `env.crossOriginIsolated` | bool | 선택, null 가능 | `true/false` |
| `env.hardwareConcurrency` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `env.deviceMemoryGb` | num | 선택, null 가능 | `0 ~ 1e+12` |
| `env.battery` | 객체 | 선택, null 가능 | 아래 하위 키만 |
| `env.battery.level` | num | 선택, null 가능 | `0 ~ 1` |
| `env.battery.charging` | bool | 선택, null 가능 | `true/false` |
| `env.brightness` | re | 선택, null 가능 | `^[A-Za-z0-9 ._()+/-]{1,60}$` |
| `env.powerSaveOff` | bool | 선택, null 가능 | `true/false` |
| `build` | 객체 | 필수 | 아래 하위 키만 |
| `build.commit` | re | 필수 | `^[0-9a-f]{7,40}$` |
| `build.engineVersion` | re | 필수 | `^[A-Za-z0-9 ._()+/-]{1,60}$` |
| `build.ortVersion` | re | 선택, null 가능 | `^[A-Za-z0-9 ._()+/-]{1,60}$` |
| `build.modelSha256` | re | 선택, null 가능 | `^[0-9a-f]{64}$` |
| `build.parserVersion` | re | 선택, null 가능 | `^[A-Za-z0-9 ._()+/-]{1,60}$` |
| `path` | enum | 필수 | `nomodel, int8-cpu, fp32-webgpu, railway` |
| `backend` | enum | 선택, null 가능 | `wasm, webgpu, server` |
| `doc` | re | 필수 | `^[a-z0-9][a-z0-9-]{0,39}$` |
| `start` | int | 필수 | `1 ~ 100000` |
| `end` | int | 필수 | `1 ~ 100000` |
| `metric` | enum | 필수 | `download, init, first, next, reopen, wake, sustained, sustained-summary, transfer, webgpu` |
| `rep` | int | 선택 | `0 ~ 1e+12` |
| `ms` | num | 선택, null 가능 | `0 ~ 1e+12` |
| `basis` | enum | 선택, null 가능 | `bench-performance-now, playwright-ui, api-response, inspector-console` |
| `cacheUsed` | bool | 선택, null 가능 | `true/false` |
| `cacheHit` | bool | 선택, null 가능 | `true/false` |
| `serverState` | enum | 선택, null 가능 | `ready, after-wake` |
| `wakeAttempts` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `ok` | bool | 필수 | `true/false` |
| `error` | re | 선택, null 가능 | `^[a-z][a-z0-9_]{0,39}$` |
| `blocksSha256` | re | 선택, null 가능 | `^[0-9a-f]{64}$` |
| `counts` | 객체 | 선택, null 가능 | 아래 하위 키만 |
| `counts.blocks` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `counts.paragraphs` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `counts.figures` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `counts.captions` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `counts.conversions` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `counts.documentRequests` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `counts.segmentRequests` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `counts.uploads` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `bytes` | 객체 | 선택, null 가능 | 아래 하위 키만 |
| `bytes.app` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `bytes.extra` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `bytes.model` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `bytes.total` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `sustained` | 객체 | 선택, null 가능 | 아래 하위 키만 |
| `sustained.runs` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `sustained.crashes` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `sustained.reloads` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `sustained.wrongSaves` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `sustained.beforeMedianMs` | num | 선택, null 가능 | `0 ~ 1e+12` |
| `sustained.afterMedianMs` | num | 선택, null 가능 | `0 ~ 1e+12` |
| `sustained.increasePct` | num | 선택, null 가능 | `-1e+06 ~ 1e+06` |
| `sustained.elapsedS` | num | 선택, null 가능 | `0 ~ 1e+12` |
| `sustained.maxMemoryBytes` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `sustained.batteryDelta` | num | 선택, null 가능 | `-1 ~ 1` |
| `sustained.thermal` | enum | 선택, null 가능 | `nominal, fair, serious, critical, unmeasured` |
| `sustained.hiddenStopped` | bool | 선택, null 가능 | `true/false` |
| `sustained.hiddenRecovered` | bool | 선택, null 가능 | `true/false` |
| `sustained.overloadStopped` | bool | 선택, null 가능 | `true/false` |
| `sustained.overloadRecovered` | bool | 선택, null 가능 | `true/false` |
| `transfer` | 객체 | 선택, null 가능 | 아래 하위 키만 |
| `transfer.sizeShownBeforeDownload` | bool | 선택, null 가능 | `true/false` |
| `transfer.connectionNoticeShown` | bool | 선택, null 가능 | `true/false` |
| `transfer.autoModelDownloads` | int | 선택, null 가능 | `0 ~ 1e+12` |
| `webgpu` | 객체 | 선택, null 가능 | 아래 하위 키만 |
| `webgpu.available` | bool | 선택, null 가능 | `true/false` |
| `webgpu.adapter` | re | 선택, null 가능 | `^[A-Za-z0-9 ._()+/-]{1,60}$` |
| `webgpu.fallback` | bool | 선택, null 가능 | `true/false` |
| `webgpu.modelLoaded` | bool | 선택, null 가능 | `true/false` |
| `webgpu.ran` | bool | 선택, null 가능 | `true/false` |
| `webgpu.outputOk` | bool | 선택, null 가능 | `true/false` |
| `evidencePath` | re | 선택, null 가능 | `^docs/evidence/T38/[A-Za-z0-9._/-]{1,120}$` |
