# bench/r3 MEASURE — T38 실측 절차서 (PRD3 K5~K8, §8.2)

T38(G1-C)에서 iPhone 18 Pro Max의 기기 경로(`int8-cpu`·`fp32-webgpu`)와 Railway 경로의 시간·지속 실행·전송량·WebGPU를 재는 절차다. 근거: PRD3 §4·§6.2 K5~K8·§8.2, DEC-266·269·271·274·331·332·348·349, 지시서 `docs/tasks/T38.md` `## 갱신 (2026-12-18, Planner)`(G1~G9)과 DEC-362~369. **목표 미달은 미달로 기록한다(목표 하향 0, DEC-266).** 측정하지 않는 조합은 결정 ID와 함께 '미수행'으로 남는다(`aggregate.py`가 원자료 없이도 표시).

사람(PO)이 **15분 이하 회차 단위**로 여러 날에 나눠 잰다(DEC-362). 이 문서는 회차 단위 절차(§2)를 먼저 두고, 시점 정의(§3)·도구 세부(§4·§5)·집계(§6)·기록 키(§7·§8)를 뒤에 둔다.

## 0. 실측 환경과 조합 (G1, DEC-362~367)

| 환경 | `nomodel` | `int8-cpu` | `fp32-webgpu` | Railway 준비됨 | Railway 깨운 직후 |
|---|---|---|---|---|---|
| `iphone-safari` | 미수행(DEC-363) | 측정 | 측정 + WebGPU 확인 | 5회 이상 | 3회(표본 부족, DEC-362) |
| `iphone-webapp`(홈 화면) | 미수행(DEC-363) | 측정 | 측정 + WebGPU 확인 | 미수행(DEC-367) | 미수행(DEC-367) |
| `wsl2-chrome` | 미수행(DEC-365) | 미수행(DEC-365) | 미수행(DEC-349·365) | 미수행(DEC-365) | 미수행(DEC-365) |
| `mac-safari`·`mac-chrome` | 미수행(DEC-364) | 미수행(DEC-364) | 미수행(DEC-364) | 미수행(DEC-364) | 미수행(DEC-364) |

- **측정 기기는 iPhone뿐이다.** WSL2 PC는 측정 환경이 아니라 **서빙 기기**다: 벤치 서버(`serve.py`)·quick tunnel(`cloudflared-linux-amd64`, DEC-332)·장부·원자료 정본·집계·C6a를 맡는다(DEC-365·366). 맥은 T38 실측에 필요 없다(DEC-368, Railway 계측은 iPhone Safari 북마클릿).
- 기존 WSL2 원자료(라운드 1~3)는 참고 값으로만 남고 판정·지원 목록 근거가 아니다(DEC-365). `aggregate.py`가 그 값을 '미수행'으로 적는다(값은 표에 참고로 남음).
- 같은 iPhone·같은 네트워크·같은 입력으로 경로를 비교한다. 경로·시점마다 `ok:true` **최소 5회**. 5회 미만은 집계표가 `표본 부족`으로 적는다(통과로 세지 않음). iPhone Railway 깨운 직후는 3회라 `표본 부족`(비고 DEC-362)이고 판정에 쓰지 않는다. 기기/Railway 중앙값 비(≤ 1.25)는 준비됨 값만 쓴다.
- 홈 화면 웹앱 기기 경로의 기기/Railway 비는 `iphone-safari` Railway 준비됨·캐시 미적중 중앙값과 대조한다(집계표 `비교 기준` 열 'iphone-safari Railway(DEC-367)').
- 기기 경로는 **캐시 사용 안 함**(벤치 측정 모드 기본값)으로 잰다. 캐시 적중을 변환 횟수·지속 실행 회수에 넣지 않는다.
- iPhone: 자동 잠금 "안 함", 저전력 모드 끔, 비행기 모드 아님. 서빙 기기(WSL2 PC)는 회차 동안 절전을 끈다(Windows: 설정 → 시스템 → 전원 → 화면·절전 "안 함", 측정 날이 끝나면 되돌림).
- 개인 문서·인증 정보는 원자료에 넣지 않는다. 입력은 자체 제작 시험 PDF(`samples/sample-11p.pdf`, `samples/r3/`)와 그 사본뿐이다. 외부 LLM 호출 0. 제품 `frontend/`·`backend/`·배포 설정은 바꾸지 않는다. iPhone 설정은 바꾸지 않는다(북마클릿은 북마크 추가·삭제뿐, DEC-368).

## 1. 준비 (WSL2, 저장소 루트, 처음 한 번)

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

# Railway 회차용 사본(회차 15분 밖에서 미리, §5.1): 8개 이상, Git 제외 폴더
backend/.venv/bin/python bench/r3/railway_measure.py copies --out docs/evidence/T38/copies --n 10
```

- 새 설치는 없다(macOS용 cloudflared 포함, DEC-332·368).
- 사본은 터널을 한 번 열어(§2.1, `serve.py --extra docs/evidence/T38/copies`) iPhone Safari로 `/extra/<사본 이름>`을 열어 파일 앱에 받아 둔다. 이 준비는 회차 15분에 넣지 않는다. 받은 뒤 터널을 닫는다.

## 2. 회차 운영 (DEC-362·366, G2~G4)

### 2.1 서빙과 터널: 회차마다 열고 닫기 (DEC-332·348·362)

**터널 열기**(기기 경로 회차를 시작하기 직전, Railway 회차는 결과 붙여넣기 때만):
```
# 터미널 1: 결과 수집이 켜진 벤치 서버(127.0.0.1:8020, 루프백만). 모델 경로를 재면 --models
backend/.venv/bin/python bench/r3/serve.py --models
# 터미널 2: iPhone용 HTTPS quick tunnel(나가는 연결만, 포트 포워딩 불필요)
bench/r3/tools/cloudflared-linux-amd64 tunnel --no-autoupdate --url http://127.0.0.1:8020
#   출력된 https://<임의>.trycloudflare.com 주소를 iPhone Safari로 연다(측정 모드: /measure.html)
```
**터널 닫기**(회차가 끝나면 바로): 터널 터미널에서 `Ctrl+C`, 그다음 `serve.py`도 `Ctrl+C`. 닫혔는지는 `pgrep -af cloudflared-linux-amd64`가 아무것도 출력하지 않는 것으로 확인하고, 연 시각·닫은 시각·닫힘 확인을 회차 기록표(§2.4)에 적는다.

- 터널로 보이는 것은 벤치 페이지(`bench/r3/web/`), 자체 제작 시험 PDF(`/samples/`), `--models`면 승인된 모델(`/models/`), `--extra DIR`면 그 폴더, 결과 수집 엔드포인트(`POST /api/results`, 쓰기)뿐이다. 제품·비밀번호·운영 주소 없음. 수집 엔드포인트가 함께 열리는 것은 DEC-348 범위다(토큰 없음). 회차가 끝난 뒤 원자료의 `env.envId`·`runId`가 그 회차에서 쓴 값과 다른 줄이 있으면 이상 기록으로 보고 집계 전에 따로 적는다.
- **터널 주소(출처)는 회차마다 바뀐다.** iPhone 브라우저 저장소(내려받은 자산·저장 구간)와 홈 화면 웹앱이 출처에 묶이므로, `init`·`reopen`은 같은 회차 안에서 먼저 내려받은 뒤 잰다(회차를 넘겨 잇지 않음). 홈 화면 웹앱(`iphone-webapp`)은 회차마다 Safari로 새 주소를 연 뒤 공유 → 홈 화면에 추가 → 홈 화면 아이콘으로 연다(`env.displayMode = standalone`). 지난 회차의 아이콘은 쓰지 않는다.
- 측정 중 터널이 끊기면 그 반복은 `ok:false`, `error:"tunnel_lost"`로 남기고(측정 모드 '회차 종료', §2.2) 그 회차를 끝낸다. 남은 몫은 다음 같은 종류 회차에서 잰다.
- 앱 완전 종료: 앱 전환기에서 Safari(또는 웹앱)를 위로 밀어 닫는다.
- 수집 확인: `docs/evidence/T38/raw/<envId>.jsonl`에 줄이 늘어나는지 본다(Git 제외, `wc -l`).

### 2.2 15분 규칙 (DEC-362·366, G4)

- 회차 시작 시각은 그 회차의 **첫 측정 조작**(기기 경로: 측정 모드 '시작', Railway: 북마클릿 첫 누르기) 시각이다. 터널 열기·홈 화면 추가·사본 받기·결과 붙여넣기는 15분에 넣지 않는다.
- 시작 뒤 15분이 되면 **새 반복을 시작하지 않는다.** 진행 중인 반복이 끝나지 않으면 그만둔다.
- 끝나지 않은 몫은 원자료에 `ok:false`, `error:"session_timeout"`으로 남긴다(터널이 끊겼으면 `tunnel_lost`). 끝난 측정값은 그대로 유지한다.
  - 기기 경로(①②③): 벤치 측정 모드의 **'회차 종료'**를 누른다. 진행 중인 반복의 끝나지 않은 시점과 남은 계획 반복이 `session_timeout` 기록으로 수집된다(지속 실행은 요약 한 건). 그다음 터널을 닫는다.
  - Railway(R): 북마클릿 결과를 붙여넣을 때 양식의 '회차 종료' 표시를 켠다(예비 `import`는 `--session-timeout`). 그 반복에서 시간 값이 없는 `first`(1–5)·`next`(6–10)가 `session_timeout` 기록이 된다.
- `ok:false`(`session_timeout`·`tunnel_lost` 포함) 기록은 집계 n에 세지 않고 '실패' 열에 센다. 지속 실행 요약이 이 코드로 끝났으면 '실패 회차'(판정 제외)다.
- 남은 몫은 다음 같은 종류 회차에서 잰다(①은 남은 반복만, ②는 새로 내려받은 뒤, ③은 실행 전체를 처음부터).

### 2.3 회차 종류별 체크리스트 (G3)

계획: 기기 경로 2개 × 환경 2개 × 회차 종류 3개 = 12회차 + Railway(`iphone-safari`만) 3회차 = 15회차(재측정 회차 별도). 권장 순서: `iphone-safari` int8 ①②③ → fp32 ①②③ → `iphone-webapp` 같은 순서. Railway 회차는 서버가 잠든 때면 아무 때나 끼워 넣는다.

**모든 회차 시작 전 확인**
- [ ] 회차 기록표(§2.4)에 새 줄: 회차 ID·날짜·환경·경로·회차 종류.
- [ ] iPhone 자동 잠금 안 함·저전력 모드 끔·비행기 모드 아님. 밝기·배터리 %·충전 여부·연결(Wi-Fi/셀룰러)을 적는다(날짜가 달라도 회차마다 새로).
- [ ] 서빙 기기 절전 끔. 커밋 `git rev-parse --short HEAD`.

**① 다운로드·첫·다음** (`download`·`first`·`next`)
- 시작 전: 터널 열기(§2.1), 웹앱이면 홈 화면에 다시 추가, `/measure.html`에서 경로(`int8-cpu`·`fp32-webgpu`)·문서·시나리오 `run`·반복 횟수(처음 5, 이어 재는 회차는 남은 수)·재실행 방법 `manual`·캐시 끔·환경 ID(자동 판별 확인)·기기·서빙 기기 `wsl2`·연결·밝기·절전 끔·커밋을 넣는다.
- 순서: '시작'(회차 시작 시각) → 반복마다 빈 저장소 → 최초 자산 다운로드 → 첫 5쪽 → 다음 5쪽 → 안내가 나오면 앱 완전 종료 → 다시 열기 → 재열기·엔진 초기화 → 다음 반복. 반복 하나하나가 독립이다. 측정 모드는 한 반복에서 `download`·`first`·`next`·`reopen`·`init`·`transfer`(fp32는 `webgpu`도)를 함께 기록한다.
- 15분이 되면 §2.2(남은 반복은 다음 ① 회차에서).
- 끝낸 뒤: 화면의 회차별 전송 결과(실패 0, 실패가 있으면 '다시 보내기'), 원자료 줄 증가, 터널 닫기, 기록표에 끝 시각·runId·끝난/미완 몫.

**② 재실행·재열기·전송량** (`init`·`reopen`·`transfer`, fp32는 `webgpu`)
- 시작 전: ①과 같다. 같은 회차 안에서 먼저 내려받고 구간을 저장한 뒤 재실행해야 하므로 반복마다 빈 저장소에서 시작하는 `run` 시나리오를 그대로 쓴다(다른 회차에서 받은 자산을 잇지 않는다).
- 순서: ①과 같은 조작. 이 회차의 목표는 `init`·`reopen` `ok:true` 5회, 전송량(`transfer`: 앱 본체·엔진·런타임·모델 분리, 다운로드 전 크기 표시, 자동 모델 내려받기 0), `fp32-webgpu`의 WebGPU 실제 로드·실행·출력(`webgpu`)이다.
- ①에서 이미 그 환경·경로의 다섯 시점과 `transfer`(fp32는 `webgpu`)가 모두 `ok:true` 5회 이상이면 ②는 하지 않고 기록표에 '①에서 충족(runId)'이라고 적는다.
- 끝낸 뒤: ①과 같다. 못 끝낸 반복은 다음 ② 회차에서 새로 내려받은 뒤 잰다.

**③ 지속 실행** (K7, `sustained`·`sustained-summary`)
- 시작 전: ①과 같고 시나리오 `sustained`, 과부하 시험 회차(`overload_at`, 예: 10)를 넣는다. 배터리 %를 기록표에 적는다.
- 순서: '시작' → 캐시 없이 연속 구간 변환. 30회 이상이면서 활성(화면이 보이는) 연속 처리 5분 이상이 될 때까지 둔다. 실행 중 한 번 다른 앱으로 나갔다가 돌아와 화면 숨김 중단·복구를 만든다. 강제 종료·새로고침은 하지 않는다(일어나면 그대로 기록된다).
- 한 번의 연속 실행이라 나눌 수 없다. 15분 안에 못 끝내면 '회차 종료'(요약 `session_timeout`) 뒤 다음 ③ 회차에서 실행 전체를 다시 한다.
- 끝낸 뒤: 요약 기록 전송 확인, 끝 배터리 %·발열 체감(관측 불가면 '미측정'), 터널 닫기, 기록표.

**R Railway** (`iphone-safari`만, 깨운 직후 1 + 10분 안 준비됨 1~2, §5)
- 시작 전: (1) **잠든 상태 확인**(§5.1): 마지막 Railway 요청(직전 R 회차 끝·C6a·그 밖 운영 앱 사용) 뒤 35분 이상. (2) iPhone 파일 앱에 이번 회차에 쓰지 않은 사본이 반복 수만큼 있다. (3) 북마클릿이 설치되어 있다(§5.3, 첫 R 회차 전에는 C12 iOS 확인을 먼저). (4) WSL2에서 장부 예약(§5.1, 예: 준비됨 2회면 `--add-upload 3 --add-convert 6 --add-wake 1`).
- 순서(G2a): 운영 앱(로그인 화면)을 새로 연다 → 북마클릿 1회(회차 시작 시각) → 로그인 → 파일 선택(사본) → 1–5쪽 첫 문단 → '다음 구간' → 6–10쪽 첫 문단 → 북마클릿을 두 번째로 누르기 → 결과 복사 → 메모 앱 새 메모에 붙여 두기. 준비됨 반복마다 운영 앱을 새로 고친 뒤 같은 방식(10분 안). 이 회차에 터널은 열지 않는다.
- 끝낸 뒤: 기록표에 끝 시각(다음 R 회차의 35분 기준). 그다음 터널을 열어 벤치 페이지 'Railway 결과 붙여넣기'에 반복마다 붙여넣기(§5.3) → 터널 닫기 → 메모를 지운다. 결과의 구간 `cacheHit`이 `false`가 아니면 그 반복을 기록표 비고에 적는다.

### 2.4 회차 기록표 (`docs/evidence/T38/sessions.md`, Git 제외, DEC-366)

회차 하나에 한 줄. 원자료와 회차는 `runId`로 잇는다(측정 모드 화면·북마클릿 양식에 보이는 runId를 그대로 적는다). 회차 ID는 `S-<환경>-<경로>-<n>`(예: `S-safari-int8-1`, `S-webapp-fp32-3`), Railway는 `R-safari-<n>`, 재측정은 같은 형식의 다음 번호.

```
# T38 회차 기록표

| 회차 ID | 날짜 | 시작–끝 | 환경 | 경로 | 종류 | runId | 터널 열림–닫힘(닫힘 확인) | 끝난 몫 | 미완 몫(session_timeout·tunnel_lost) | Railway 장부 예약 | env(연결·밝기·배터리·충전·절전 끔·커밋) | 비고 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| S-safari-int8-1 | 2026-12-19 | 20:05–20:19 | iphone-safari | int8-cpu | ① | m-xxxx | 20:01–20:21 (pgrep 없음) | 반복 1~4 | 반복 5 | - | wifi·50pct·80%·충전 아님·끔·905bca5 | |
| R-safari-1 | 2026-12-19 | 21:00–21:09 | iphone-safari | railway | R | rw-xxxx | 21:15–21:22 (pgrep 없음) | 깨운 직후 1·준비됨 2 | - | upload 3·convert 6·wake 1 | wifi·50pct·75%·충전 아님·끔·905bca5 | cacheHit 모두 false |

## 옮긴 파일 (정본 위치 밖에서 만든 원자료·장부 줄)

| 파일 | 줄 수 | SHA-256 | 만든 기기 | 옮긴 날짜 |
|---|---|---|---|---|

## 확인 기록

- C12 iOS 북마클릿 동작 확인(첫 R 회차 전): 날짜·결과(걸림 / 다른 사이트에서 무반응 / 결과 창·복사 / 붙여넣기 가져오기)
- 북마크 삭제: 날짜
- Railway 사용량(메인 세션): 시작 $ · 끝 $
- C7 예상 대조(측정 몫 업로드 8·변환 16·깨우기 3, C6a 몫 업로드 1·변환 최대 3): 실제 장부 값, 예상을 넘은 호출마다 회차 ID와 이유
```

### 2.5 정본 위치와 옮기기 (DEC-366)

- 장부와 원자료의 정본은 **서빙 기기(WSL2) 저장소의 `docs/evidence/T38/`** 한 곳이다: `raw/*.jsonl`(원자료), `railway/ledger.json`(장부), `sessions.md`(회차 기록표), `aggregate/`(집계).
- 장부 예약은 WSL2에서만 한다. 예비 `import` 등으로 다른 기기에서 원자료를 만들었으면 그 파일을 정본 폴더로 옮기고(같은 이름이 있으면 줄을 덧붙임), 옮긴 파일 이름·줄 수·SHA-256을 기록표 '옮긴 파일' 표에 적는다: `wc -l <파일>` · `sha256sum <파일>`. 다른 기기에서 장부를 썼다면 같은 수를 WSL2 장부에 `ledger --note moved-<회차 ID> --add-...`로 더하고 그 장부 파일도 같은 방식으로 적는다.

## 3. 측정 시점 정의 (기준 시점, `basis`)

모든 시간은 같은 정의를 쓴다. 정의가 다른 값은 집계표에서 `기준` 열로 나뉘어 섞이지 않는다.

| 시점(`metric`) | 시작 | 끝 | 비고 |
|---|---|---|---|
| `download` 최초 자산 다운로드 | 빈 저장소에서 자산 요청 시작 | 그 경로 자산(엔진·모델) 수신 끝 | 변환 시간과 합치지 않는다. 터널 영향이 있으니 `env.tunnel`로 표시 |
| `init` 재실행 후 엔진 초기화 | 앱 완전 종료·재실행 뒤 초기화 시작 | 엔진 준비 완료 | 다운로드 없음(저장된 자산) |
| `first` 첫 문단 표시(첫 5쪽) | 파일 선택 확정(파일 입력 `change` 이벤트, 고정 문서는 측정 버튼 `click`) | 요청 구간(1–5) 문단 블록이 DOM에 있고 높이 > 0인 첫 애니메이션 프레임 | 실행 초기화 포함, 최초 다운로드 제외 |
| `next` 다음 구간 | '다음 구간' `click` | 6–10쪽 문단 블록이 높이 > 0인 첫 애니메이션 프레임 | 미리 읽기 없음 |
| `reopen` 저장 구간 재열기 | 재실행 뒤 목록에서 문서 선택 `click` | 저장된 본문 첫 문단 표시 | 재변환 0·문서 전송 0(`counts.conversions`, `counts.documentRequests`) |
| `wake` (Railway) | `/api/health` 첫 요청 | 200 응답 | 3초 이상이거나 재시도했으면 '깨움'(데스크톱 리허설 몫) |

`basis` 값:
- `bench-performance-now`: 벤치 페이지가 `performance.now()`로 위 시작·끝을 잰다(기기 경로, iPhone 포함).
- `bookmarklet`: iPhone Safari 북마클릿(§5.3, DEC-368·369). 시작·끝 사건은 `inspector-console`과 같고(`change`/`click` 이벤트 시각 → 문단 높이 > 0 rAF) 출처만 구분한다. iPhone Railway 실측 기준이다.
- `playwright-ui`: `railway_measure.py run`이 파이썬 `perf_counter`로 `set_input_files`/`click` 호출 직전부터 `wait_for_function`(rAF 폴링)이 위 끝 조건을 본 순간까지. 자동화 왕복 지연(수 ms)이 더해진다(데스크톱 리허설·참고, §5.2).
- `inspector-console`: (이력) 맥 Safari 원격 웹 속성 보기 콘솔 스니펫(§5.3 끝). 시작·끝 정의는 `bench-performance-now`와 같다.
- `api-response`: 요청 → 응답 JSON 수신(화면 없음). Railway 캐시 적중 확인·`wake`에만 쓴다.

iPhone에서 `bench-performance-now`(기기 경로)와 `bookmarklet`(Railway 경로)은 시작·끝 사건이 같아 비교한다. 다르게 잰 값(예: 북마클릿을 파일 선택 뒤에 누름)은 `ok:false`, `error:"basis_mismatch"`로 남기고 비교하지 않는다.

## 4. 기기 경로 측정 도구 (벤치 측정 모드)

회차 조작은 §2.3. 측정 모드(`/measure.html`)에서 경로·문서·구간·반복 횟수를 고르고(캐시 사용 안 함 기본) 실행하면 결과가 `POST /api/results`로 자동 수집된다.
1. 기록: 기기·OS·브라우저(버전)·실행 모드·연결·밝기·배터리·절전 끔·커밋(`git rev-parse --short HEAD`)을 양식에 넣는다(회차마다).
2. `run` 시나리오 한 반복 = 빈 저장소 → `download` → `first` → `next` → 재실행 → `reopen` → `init` → `transfer`(+ `fp32-webgpu`는 `webgpu`).
3. 지속 실행(K7, `sustained` 시나리오): 캐시 없이 연속 구간 변환, 강제 탭 종료·새로고침·오저장 건수, 5분 연속 처리 전후 같은 5쪽 중앙값으로 `(이후 ÷ 이전 − 1) × 100`, 최대 메모리·배터리 변화·발열(관측 불가면 `null` = 미측정), 화면 숨김·과부하 때 중단과 복구 → `metric: "sustained-summary"`. 집계는 **30회 이상이면서 활성 연속 처리 5분(`sustained.elapsedS` ≥ 300, 숨김 시간 제외) 이상**일 때만 충족·미달을 판정한다. 5분을 채우지 못하고 끝난 기록은 '조건 미충족'(통과 아님)이므로 다음 ③ 회차에서 다시 잰다.
4. 전송량(K8): 앱 본체(`bytes.app`)와 추가 자산을 따로 잰다. 추가 자산은 엔진·런타임(`bytes.extra`, `/vendor/`)과 모델(`bytes.model`, `/models/`)로 나뉘고, 상한(모델 없음 15 MB · INT8 포함 100 MB · GPU 200 MB)은 **둘의 합(모델 포함)**과 대조한다. 내려받기 전 크기 표시(`transfer.sizeShownBeforeDownload`), 선택 모델 자동 내려받기 수(`transfer.autoModelDownloads`, 0이어야 함) → `metric: "transfer"`.
5. WebGPU(K6): 실제 모델 로드·실행·출력 확인까지 → `metric: "webgpu"`(`webgpu.modelLoaded/ran/outputOk`). 안 되면 미지원으로 기록.

**저장소 조건**
- **iPhone에서 `fp32-webgpu`(모델 약 159 MB)를 반복하면 저장소가 쌓일 수 있다(DEC-358).** 확인 방법: (1) 회차 결과에 `cache_put_quota_exceeded`·`cache_put_failed` 오류 코드가 나오면 저장소 문제다. (2) 회차 사이에 iPhone 설정 → 앱 → Safari → 고급 → 웹사이트 데이터에서 터널 도메인(`*.trycloudflare.com`)의 크기가 늘어나는지 본다. 오류가 나거나 크기가 계속 늘면 그 회차를 멈추고('회차 종료') 그 도메인의 웹사이트 데이터를 지운다. 남은 몫은 다음 같은 종류 회차에서 잰다.
- (리허설·참고) 데스크톱 자동 측정(Playwright)은 디스크에 남는 영속 프로필(`chromium.launch_persistent_context(user_data_dir=<디스크 폴더>, channel="chrome")`)로 연다(DEC-341). 시크릿 컨텍스트·tmpfs 프로필은 지운 Cache Storage 용량이 돌려받아지지 않아(약 68.7 MB/회 누적) `int8-cpu` 5회차에서 `cache.put`이 실패했다. `findmnt -T <프로필 폴더> -o FSTYPE`가 tmpfs가 아니어야 하고, 끝나면 그 폴더를 지운다.

## 5. Railway 경로 측정

### 5.1 호출 수 상한·장부·사용량·잠든 상태 확인 (DEC-269·331·350·356·362·366·367)

- 승인 상한(모든 환경 합계, 그대로): 측정 몫 **실제 변환 100 · 업로드 50 · 깨우기 25**, C6a 몫 변환 3 · 업로드 1(DEC-350, C6a가 서버를 깨우면 그 깨우기는 측정 몫). 장부 `docs/evidence/T38/railway/ledger.json`(Git 제외, 정본은 WSL2, §2.5). 상한을 넘는 예약은 exit 5로 거절되고 그 회차를 하지 않는다.
- 예상 호출(DEC-367): 측정 몫 업로드 8 · 변환 16 · 깨우기 3(`iphone-safari` 3회차 = 깨운 직후 3 + 준비됨 2·2·1), C6a 몫 업로드 1 · 변환 최대 3. 예상을 넘은 호출은 하나하나 장부 note와 기록표에 재측정·실패 회차 이유를 적는다(DEC-366 ③, 이유 없는 초과는 C7 FAIL).
- **Railway 회차 장부 예약**: 회차 시작 전에 WSL2에서 회차 전체 몫을 한 번에 예약한다. 회차 호출 수 = 깨운 직후 1 · 준비됨 n → **업로드 1+n · 변환 2(1+n) · 깨우기 1**(반복 1회 = 업로드 1 + 변환 2).
  ```
  # 준비됨 2회 회차(R-safari-1·2)
  backend/.venv/bin/python bench/r3/railway_measure.py ledger --env iphone-safari --note r-safari-1 --add-upload 3 --add-convert 6 --add-wake 1
  # 준비됨 1회 회차(R-safari-3)
  backend/.venv/bin/python bench/r3/railway_measure.py ledger --env iphone-safari --note r-safari-3 --add-upload 2 --add-convert 4 --add-wake 1
  ```
  예약보다 적게 했으면 장부는 그대로 두고(보수적) 기록표에 실제로 한 반복 수를 적는다. 결과에서 캐시 적중(`cacheHit:true`)이 보이면 그 반복은 변환이 아니었으므로 기록표 비고에 적는다.
- **잠든 상태 확인**: 회차 시작 조건은 마지막 Railway 요청 뒤 35분 이상이다(DEC-362). 기록표의 직전 R 회차 끝 시각, C6a 실행 시각(`docs/evidence/T38/railway/c6a-*.json`의 `at`), 장부 마지막 항목 시각을 보고 가장 늦은 것이 35분 이상 지났는지 확인한다. 그사이 운영 앱을 쓴 사람이 없어야 한다(PO 개인 사용 포함).
  ```
  backend/.venv/bin/python -c "import json;d=json.load(open('docs/evidence/T38/railway/ledger.json'));print([(e['at'],e['env'],e['note']) for e in d['entries'][-3:]])"
  ls -1 docs/evidence/T38/railway/c6a-*.json 2>/dev/null | tail -1
  ```
- 서버 상태: **깨운 직후**는 잠든 상태에서 시작한 회차의 첫 반복, **준비됨**은 같은 회차에서 그 뒤 10분 안의 반복이다(깨운 직후 반복이 변환기를 데운다).
- 캐시 회피: 반복마다 쓰지 않은 사본(§1, `samples/sample-11p.pdf` 끝에 PDF 주석 한 줄을 붙인 바이트만 다른 사본, documentId가 바뀜)을 쓴다. 응답 `cacheHit:false`를 북마클릿 결과로 확인한다.
- 사용량(메인 세션): 측정 시작·끝(과 중간 확인)에 Railway 사용량 화면의 이번 달 금액을 적는다: `backend/.venv/bin/python bench/r3/railway_measure.py usage --phase start --usd 0.42`. $5 알림·$10 한도에 닿으면 즉시 멈추고 보고한다(남은 항목 NOT TESTED).

### 5.2 데스크톱 Chrome (Playwright, T28 방식) — 리허설·참고, 실측 절차 아님

데스크톱 Railway 측정은 미수행이다(DEC-364·365). 아래 명령은 도구 리허설과 이력 참고로만 남긴다. 비밀번호는 `~/.flowreader_pw`에서만 읽는다(HANDOFF의 명령으로 만든 파일). 배포 주소는 `--base-url` 또는 `FLOWREADER_BASE_URL`(기본값 없음, https만).
```
# (참고) 깨운 직후 5회 → 바로 이어서 준비됨 5회
backend/.venv/bin/python bench/r3/railway_measure.py run --env wsl2-chrome --state after-wake --reps 5 \
  --connection wired --power-save-off --base-url https://<배포 주소>
backend/.venv/bin/python bench/r3/railway_measure.py run --env wsl2-chrome --state ready --reps 5 \
  --connection wired --power-save-off --cache-hit --base-url https://<배포 주소>
# 장부 확인
backend/.venv/bin/python bench/r3/railway_measure.py ledger
```
- 회차: 새 브라우저 컨텍스트(새 저장소) → 로그인 → 사본 업로드·첫 문단(`first`) → 몰입형 바 되돌리기 → '다음 구간'·6–10쪽 첫 문단(`next`). 서버 변환 로그로 변환 횟수를 확인한다. 실패하면 `ok:false` 기록을 남기고 예산을 지키려고 멈춘다(exit 7).
- 리허설: `--base-url http://127.0.0.1:8000`(로컬 제품 서버)이면 원자료·장부를 `docs/evidence/T38/rehearsal/`에 따로 쓴다(실측과 섞지 않음). 로컬 서버는 잠들지 않고 리허설 장부는 비어 있으므로 '깨운 직후'·'준비됨' 조건은 **검사만 하고 멈추지 않는다**(`rehearsal: ... (state condition recorded only, continuing)` 출력). 기록의 `serverState`는 요청한 값이 아니라 관측한 값(health가 깨움이면 `after-wake`, 아니면 `ready`)이다. 장부를 손으로 고치지 않는다. 리허설은 운영 비밀번호를 쓰지 않고 임시 비밀번호 파일(`--password-file`)로 한다. 로컬 제품 서버는 빌드된 화면(`npm --prefix frontend run build` → `frontend/dist`)을 함께 내보내야 한다(없으면 `/`가 404라 회차가 `rep_timeouterror`로 실패):
  ```
  PWF=$(mktemp) && (umask 077; python3 -c "import secrets;print(secrets.token_hex(12),end='')" > "$PWF")
  FLOWREADER_STATIC_DIR="$PWD/frontend/dist" FLOWREADER_PASSWORD="$(cat "$PWF")" \
    backend/.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 &
  backend/.venv/bin/python bench/r3/railway_measure.py run --env wsl2-chrome --state ready --reps 1 \
    --connection wired --cache-hit --base-url http://127.0.0.1:8000 --password-file "$PWF"
  backend/.venv/bin/python bench/r3/railway_measure.py run --env wsl2-chrome --state after-wake --reps 1 \
    --idle-wait-min 0 --connection wired --base-url http://127.0.0.1:8000 --password-file "$PWF"
  backend/.venv/bin/python bench/r3/railway_measure.py c6a --base-url http://127.0.0.1:8000 --password-file "$PWF"
  backend/.venv/bin/python bench/r3/railway_measure.py ledger --rehearsal
  # 끝나면 서버를 Ctrl+C(정상 종료)로 끄고 rm -f "$PWF"
  ```
  실측(https 주소)에서는 조건이 어긋나면 그대로 exit 6으로 멈춘다.
- exit 코드: 0 정상, 2 인자·설정, 5 상한 도달(멈춤), 6 서버 상태가 요청과 다름, 7 회차 실패.

### 5.3 iPhone Safari 북마클릿 (DEC-368·369, G2a)

제품 코드를 바꾸지 않고, 운영 앱 페이지 안에서 북마크(`javascript:` 주소)로 계측한다. 맥·원격 웹 속성 보기·iPhone 설정 변경이 필요 없다.

**조건(DEC-368)**: (1) 계측 코드 전체가 `javascript:` 북마크 주소 안에 있고 외부 스크립트·자원을 불러오지 않는다. (2) `location.origin`이 북마클릿에 박힌 운영 앱 출처와 정확히 같을 때만 동작하고, 다르면 리스너·전역 값·DOM 변경·네트워크 요청 없이 끝난다. (3) 시작·끝 사건과 수집 값은 아래 스니펫과 같다(`first`·`next` 시간, `/segments` 응답의 `startPage`·`endPage`·`cacheHit`, 회차 전송량 합계, `basis: bookmarklet`). 본문·파일명·비밀번호·저장소 값을 읽지 않는다. (4) 결과는 화면 표시·복사뿐이다(자동 전송 없음, 벤치 서버 교차 출처 허용 없음). (5) 측정이 끝나면 북마크를 지운다.

**설치(DEC-369)**
1. 터널을 열고(§2.1) iPhone Safari로 벤치 페이지의 'Railway 북마클릿' 화면을 연다.
2. 운영 앱 주소(`https://...`)를 입력 칸에 넣으면 `javascript:` 문자열이 만들어진다. 복사한다. 운영 주소는 저장소·커밋·기록표·원자료에 적지 않는다.
3. Safari에서 아무 쪽이나 책갈피에 추가한 뒤, 책갈피 편집에서 이름을 `t38`로, 주소를 복사한 문자열로 바꾼다. 터널을 닫는다.
4. 첫 R 회차 전에 **C12 iOS 동작 확인**(사람 확인, PO): 운영 앱(로그인 화면·기존 저장 문서)에서 북마클릿이 걸리는지, 다른 사이트에서 눌러도 아무 일이 없는지, 두 번째 누르기로 결과 창·복사가 되는지, 'Railway 결과 붙여넣기'로 가져와지는지 1회 확인해 기록표 '확인 기록'에 적는다. 변환이 필요하면 장부 예약을 먼저 한다. 실패하면 측정하지 말고 보고한다(DEC-368 Impact).

**두 번 누르기(DEC-369)**: 처음 누르면 계측을 건다(측정 중 화면 요소를 남기지 않고 확인 표시는 1초 안에 사라짐). **파일 선택 전에** 누른다. 6–10쪽 첫 문단이 보이면 북마클릿을 **두 번째로 누르**면 회차 전송량(`kind:"bytes"`)까지 계산해 결과 JSON과 복사 버튼이 뜬다. 반복 하나마다 운영 앱을 새로 고친 뒤 다시 건다(페이지가 새로 열리면 계측이 사라지므로 로그인 뒤 새로 고쳐졌다면 다시 누른다).

**회차 순서**: §2.3 'R Railway'. 반복마다 결과를 복사해 메모 앱 새 메모에 붙여 둔다(시간·구간·`cacheHit`·바이트뿐). 붙여넣기는 회차 15분 밖이다.

**결과 가져오기(DEC-369)**: 터널을 열고(§2.1) 벤치 페이지 **'Railway 결과 붙여넣기'** 양식에 반복마다 결과 JSON과 회차 값(서버 상태 `after-wake`/`ready`·반복 번호·runId·기기·OS·브라우저 버전·연결·밝기·배터리·충전·절전 끔·커밋·파서 버전, 15분에 끊긴 반복이면 '회차 종료')을 넣고 보낸다. 페이지가 `railway_measure.py`의 `records_from_import`와 같은 기록(공용 기대 파일 `bench/r3/tests/fixtures/t38-bookmarklet-*.json`)으로 바꿔 기존 `POST /api/results`로 보낸다(서버 허용 키 검사, 새 엔드포인트 없음). 한 건이라도 거부되면 양식이 오류를 보이고 다시 보낸다. 끝나면 터널을 닫고 메모를 지운다.

**예비 경로**: 양식을 쓸 수 없으면 결과 JSON을 PO가 정한 방법으로 WSL2의 파일로 옮겨(내용은 시간·구간·`cacheHit`·바이트뿐) 같은 변환으로 넣는다:
```
backend/.venv/bin/python bench/r3/railway_measure.py import --file <결과.json> --env iphone-safari \
  --state after-wake --rep 1 --run-id <runId> --device "iPhone 18 Pro Max" --os-label "iOS 26.x" \
  --browser-version 26.x --connection wifi --brightness 50pct --battery-level 0.8 --charging no \
  --power-save-off --commit <git rev-parse --short HEAD> [--session-timeout]
```
`--basis`는 기본 `bookmarklet`이다(`inspector-console`은 이력 원자료용). 다른 기기에서 넣었으면 §2.5대로 옮긴다.

**북마크 삭제**: 모든 R 회차와 가져오기가 끝나면 Safari 책갈피 편집에서 `t38` 북마크를 삭제하고 기록표 '확인 기록'에 날짜를 적는다.

**계측 정의(스니펫 원문)**: 북마클릿은 아래와 같은 사건·항목을 모은다. 아래 코드는 (이력) 맥 Safari 원격 웹 속성 보기 콘솔 방식에서 쓰던 스니펫이며, 북마클릿의 사건 정의 대조용으로 남긴다. 원격 웹 속성 보기 방식(맥 Safari → 개발자용 → iPhone → 운영 앱 탭 → 콘솔에 붙여넣기 → `__t38bytes(); copy(JSON.stringify(window.__t38))` → `import --basis inspector-console`)은 T38 실측 절차에서 빠졌다(DEC-368).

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
  const t0 = performance.now();  // 회차 전송량: 계측을 건 뒤 받은 자원의 transferSize 합(없으면 encodedBodySize)
  window.__t38bytes = () => R.push({ kind: "bytes", total: performance.getEntriesByType("resource")
    .filter((e) => e.startTime >= t0).reduce((s, e) => s + (e.transferSize || e.encodedBodySize || 0), 0) });
  console.log("t38 timing armed");
})();
```
- 가져오기(`records_from_import`)는 시간 항목 `{metric,start,end,ms}`, 구간 항목 `{kind:"seg",start,end,cacheHit}`, 회차 전송량 `{kind:"bytes",total}`(마지막 값)만 읽고 그 밖 키는 버린다. 회차 전송량을 그 반복의 모든 기록 `bytes.total`에 붙인다. 전송량 항목이 없으면 `bytes.total`이 null이 되어 집계표 §8.2 전송량 누락으로 잡힌다.

### 5.4 C6a 기준선 동일성 (DEC-274, WSL2에서)

11쪽 샘플 3구간(1–5·6–10·11)의 Railway 출력 블록 해시를 T36 로컬 서버 기준선(`docs/evidence/T36/server-baseline/manifest-*.json` 최신, 없으면 `bench/r3/out/server-docling/manifest.json`)과 비교한다. WSL2에서 실행한다(DEC-365, `~/.flowreader_pw` 필요).
- **실행 시점**: iPhone R 회차 직후(서버가 준비됨, 10분 안)나 모든 R 회차가 끝난 뒤. 다음 R 회차 시작 전 35분 안에 돌리지 않는다(깨운 직후 조건이 깨짐). 실행 시각을 기록표에 적는다.
```
# 세 구간 모두 원본으로 요청(업로드 1·변환 최대 3, 그림 해시까지 비교)
backend/.venv/bin/python bench/r3/railway_measure.py c6a --base-url https://<배포 주소>
```
- 북마클릿 원자료에는 블록 해시(`blocksSha256`)가 없으므로 `--measured-raw`(측정 원자료의 1–5·6–10 해시 재사용)는 iPhone 실측 원자료로는 쓸 수 없다(이력: 데스크톱 `run` 원자료용).
- 결과 `docs/evidence/T38/railway/c6a-<시각>.json`. 다르면 exit 4: **FAIL이 아니라 멈춤·보고**(DEC-274 재결정).
- 원본·사본 사이의 정규화: `blockId`·`figureBlockId`·`captionBlockId`의 `<documentId>:` 접두사만 원본 ID로 바꾼다(`backend/app/segments.py`의 blockId 형식). 본문 글자는 바꾸지 않는다.

## 6. 집계

```
backend/.venv/bin/python bench/r3/aggregate.py            # docs/evidence/T38/raw → docs/evidence/T38/aggregate/aggregate.{json,md}
```
- WSL2(정본 위치)에서 원자료만 읽고(허용 키 재검사, 허용 밖 줄은 `rejectedLines`), 같은 원자료면 바이트가 같은 표를 낸다(시각 없음, 정렬).
- 표: 환경 × 경로 × 문서 × 구간 × 시점 × 서버 상태 × 캐시 적중 × 기준, n·실패·중앙값·최댓값, §4 목표와 판정, `비교 기준`·Railway 중앙값·기기/Railway(준비됨·캐시 미적중) 중앙값 비(≤ 1.25)·비 판정·비고. 지속 실행·전송량 표와 환경별 §8.2 기록 항목 누락 수, '미수행 (판정 제외)' 표.
- 판정 값: `충족` · `미달` · `표본 부족`(n < 5, 지속 실행은 30회 미만. iPhone Railway 깨운 직후는 비고 DEC-362) · `조건 미충족`(지속 실행 활성 처리 5분 미만) · `미수행`(DEC-349·363·364·365·367 조합, 원자료가 있으면 값은 참고로 표에 남기고 없으면 '원자료 없음' 행, Railway는 준비됨·깨운 직후 각 행) · `미기록` · `기록만`(목표 없는 시점) · `비교 불가` · `실패 회차`(전송량 기록이 `ok: false`이거나 `error`가 있음, 지속 실행 요약이 `session_timeout`·`tunnel_lost`, 판정 제외). 판정 순서는 미수행 → 실패 회차 → 그 밖이다. 중앙값은 짝수 개면 가운데 두 값의 평균(Python `statistics.median`).
- `ok:false`이거나 `error`가 있는 시간 기록(`session_timeout`·`tunnel_lost` 포함)은 n·중앙값에 넣지 않고 '실패' 열에 센다.
- 기기/Railway 비의 `비교 기준`: 같은 환경의 Railway, `iphone-webapp`은 `iphone-safari` Railway(DEC-367).
- 전송량 상한은 `bytes.extra + bytes.model`(모델 포함)과 대조한다. 표에 엔진·런타임, 모델, 합계 열이 따로 있다. 상한·자동 내려받기 0·크기 표시 판정은 전송이 끝난 성공 회차(`ok: true`, `error` 없음)만 한다. 실패 회차는 바이트가 부분·중복일 수 있어 값만 참고로 남기고 판정을 `실패 회차`로 적는다(충족·미달로 세지 않음).

## 7. PRD3 §8.2 기록 항목 → 원자료 키

| 항목 | 키 |
|---|---|
| 기기 · OS · 브라우저 | `env.device` · `env.os` · `env.browser`(+`env.browserVersion`) |
| 실행 모드 | `env.displayMode`(browser/standalone), `env.servedFrom`, `env.tunnel` |
| 커밋 · 엔진 버전 | `build.commit` · `build.engineVersion`(+`ortVersion`, `modelSha256`, Railway는 `parserVersion`) |
| 연결 상태 | `env.connection` |
| 구간 · 시간 | `doc`, `start`, `end`, `metric`, `ms`, `basis`, `serverState`, `cacheHit` |
| 전송량 | `bytes.app` · `bytes.extra` · `bytes.model` · `bytes.total` |
| 증거 경로 | `evidencePath` — 수집 서버(`serve.py` `ResultStore`)가 저장하는 **모든** 기록에 실제 저장 파일의 저장소 기준 경로(`docs/evidence/T38/raw/<envId>.jsonl`)를 채운다. 보낸 값은 덮어쓴다. `railway_measure.py`의 `run`·`import`도 같은 저장소를 거친다 |

전송량과 시간 기록의 연결(§8.2 "시간·전송량"): 기기 경로의 시간 기록(`download`·`init`·`first`·`next`·`reopen`·`webgpu`)은 회차 단위로 전송량을 잰다. 그래서 각 시간 기록의 전송량은 자기 `bytes.total`, 없으면 **같은 환경·`runId`·`rep`·경로의 `transfer` 기록(없으면 `download` 기록) `bytes.total`**(회차 연결)이다. 회차 번호가 회차를 뜻하지 않는 기록(지속 실행 `sustained`)은 같은 환경·`runId`·경로의 전송량 기록에 연결한다(실행 연결). Railway 기록은 회차마다 자기 `bytes.total`(그 회차 브라우저가 받은 응답 머리글+본문 합, `wake`는 health 응답 본문)을 가진다. 집계표 §8.2 표의 전송량 칸은 "기록 n · 회차 연결 n · 실행 연결 n (누락 n)"으로 나눠 적고, 연결도 자기 값도 없으면 누락이다.

## 8. 결과 수집 계약 (`POST /api/results`)

정본은 `bench/r3/serve.py`의 `RESULT_SCHEMA`(아래 표는 그 사본, `GET /api/results/schema`로도 조회). 본문 하나 = 기록 하나(JSON 객체, 16 KB 이하).
- 201 `{"ok": true, "stored": "<envId>.jsonl"}` — `docs/evidence/T38/raw/<envId>.jsonl`에 정규화한 한 줄(키 정렬)로 덧붙인다. 덧붙이기 전에 `evidencePath`를 그 파일의 저장소 기준 경로로 채운다. `--results-dir`가 `docs/evidence/T38/` 밖이면 `--evidence-prefix docs/evidence/T38/...`를 함께 줘야 하며, 없으면 서버가 뜨지 않는다(exit 2).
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
| `basis` | enum | 선택, null 가능 | `bench-performance-now, playwright-ui, api-response, inspector-console, bookmarklet` |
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
