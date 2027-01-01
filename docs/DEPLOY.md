# Railway 배포 안내 (Docker를 몰라도 됩니다)

작업 T25 · R2-003 · 결정 DEC-145~147·154~157·161. 이 문서는 FlowReader를 Railway에 올려 PC가 꺼져 있어도 휴대폰에서 쓸 수 있게 하는 방법을 적는다.

- **Docker를 설치하거나 실행할 필요가 없다.** 저장소 루트의 `Dockerfile`은 Railway가 클라우드에서 읽어 이미지를 만든다. 사용자는 Railway 웹 화면에서 아래 단계만 한다.
- **로컬 실행은 바뀌지 않는다.** `CLAUDE.md`·`docs/HARNESS.md`의 백엔드·프런트 실행 명령, `pytest backend`, `pytest e2e`는 환경 변수 없이 지금과 똑같이 동작한다(비밀번호 꺼짐, 정적 서빙 꺼짐, 보관 30분 청소만 같은 기본값으로 동작).
- 메뉴 이름은 아래 "공식 문서 출처"의 Railway 문서(2026-12-11 확인)에서 옮겼다. 문서에 없던 것은 **확인 필요**로 표시했다. 화면 문구가 문서와 다르면 문서 쪽 이름을 기준으로 찾고, 다른 점을 알려 주면 이 문서를 고친다.

## 1. 무엇이 배포되나

| 항목 | 내용 |
|---|---|
| 서비스 | Railway 서비스 1개(계정·DB·볼륨·서버 여러 개 없음) |
| 이미지 | `Dockerfile` 2단계: ① Node 26으로 화면(`frontend/`) 빌드 ② Python 3.11에 백엔드 + Docling 2.157.0 + CPU 전용 torch + Docling 모델(레이아웃·표 구조)을 넣는다 |
| 파서 | 검증된 설정 그대로: `do_ocr=False`, `generate_picture_images=True`, 요청 구간만 담은 임시 PDF 입력 |
| 모델 | 빌드 때 내려받아 이미지에 넣는다. 실행 중에는 `HF_HUB_OFFLINE=1`이라 내려받지 않는다 |
| 화면 | FastAPI가 `/api`와 화면 파일을 함께 낸다(`FLOWREADER_STATIC_DIR=/app/static`, 이미지에 이미 설정됨) |
| 접근 제한 | 공유 비밀번호 1개(`FLOWREADER_PASSWORD`). 화면 파일과 `/api/health`·`/api/session`만 공개 |
| 보관 | 문서별 마지막 사용 후 30분이 지나면 서버에서 원본·그림·로그·캐시를 지운다. 서버가 종료 신호를 받고 꺼질 때도 지운다 |
| 실행 사용자 | 관리자 권한 없는 `flowreader` 사용자 |

빌드 입력에서 빠지는 것(`.dockerignore`): `samples`·`spike`·`docs`·`e2e`·`e2e_deployed`·`scripts`·`backend/tests`·`backend/.venv`·`frontend/node_modules`·`frontend/dist`·`.git`·`.env` 등. 허용 목록 방식이라 필요한 파일만 들어간다.

## 2. 환경 변수 (값은 여기·채팅·커밋·로그에 쓰지 않는다)

| 이름 | 누가 넣나 | 의미 |
|---|---|---|
| `FLOWREADER_PASSWORD` | **사용자**(Railway 서비스 변수) | 공유 비밀번호. 비어 있으면 접근 제한이 꺼진다(누구나 업로드 가능) → 배포본에서는 반드시 넣는다 |
| `PORT` | Railway가 자동으로 | 앱이 열 포트. 넣지 않는다 |
| `FLOWREADER_STATIC_DIR` | 이미지에 설정됨 | 화면 파일 폴더. 넣지 않는다 |
| `FLOWREADER_RETENTION_SECONDS` | 선택 | 보관 시간(초). 기본 1800(30분). 보관 안내 문구(DEC-156)가 30분이므로 배포본에서는 바꾸지 않는다 |
| `FLOWREADER_SWEEP_SECONDS` | 선택 | 청소 간격(초). 기본 60 |
| `FLOWREADER_WARMUP` | 선택 | 앱을 열면(로그인 직후) 서버가 변환기를 미리 올린다(T53). 끄려면 `0`을 넣고 배포한다. 정확히 `0`일 때만 꺼지고(앞뒤 공백 무시) `false`·`off`·빈 값은 켜진 상태다. 꺼도 첫 구간 요청은 동작하며 그때 변환기를 올리느라 느려진다 |
| `FLOWREADER_PREFETCH` | 선택 | 현재 구간을 70% 읽으면 서버가 바로 다음 한 구간을 미리 변환한다(T54). 끄려면 `0`을 넣고 배포한다. 정확히 `0`일 때만 꺼진다(앞뒤 공백 무시). 꺼도 사용자가 누른 구간 요청은 그대로 동작한다 |

비밀번호 변수는 **봉인(Seal)하지 않는다.** Railway 문서상 봉인된 변수는 PR 미리보기 환경에 복사되지 않는다.

**안전장치(DEC 초안 170)**: Railway가 모든 배포에 넣는 변수(`RAILWAY_ENVIRONMENT_ID`·`RAILWAY_PROJECT_ID`·`RAILWAY_SERVICE_ID` 중 하나)가 있는데 `FLOWREADER_PASSWORD`가 비어 있으면 서버가 **시작하지 않는다.** 배포 로그에 `FLOWREADER_PASSWORD is empty while running on Railway; refusing to start without access control.`가 찍히고 배포가 실패한다(비밀번호 없이 공개되는 일을 막는다). 로컬·e2e에는 이 Railway 변수가 없으므로 지금처럼 비밀번호 없이 동작한다.

## 3. 사용자 단계 (순서대로)

### 단계 1 — 계정·플랜·프로젝트·GitHub 연결
1. Railway에 로그인한다. 플랜이 **Hobby**인지 확인한다(월 $5, 사용량 $5 포함). 플랜 화면: https://railway.com/workspace/plans
   - Free 플랜은 서비스당 메모리 0.5 GB, 체험(Trial)은 1 GB다. Docling+torch는 이보다 많이 쓸 수 있어 Hobby가 필요하다(Hobby 상한 48 GB). 리전 선택도 Hobby부터다.
2. 대시보드에서 **New Project** → **GitHub repo**를 고른다. GitHub 계정 연결을 요구하면 연결하고, 이 저장소를 검색해 고른다.
3. **Deploy Now**가 아니라 **Add Variables**를 고른다(비밀번호를 넣기 전에 공개 상태로 배포되지 않게). 다음 단계에서 변수를 넣은 뒤 캔버스 위쪽의 **Deploy** 버튼으로 첫 배포를 시작한다.
4. 서비스 **Settings**에서 자동 배포 브랜치(trigger branch)를 `main`으로 둔다. 빌드 로그에 `Using detected Dockerfile!`이 보이면 루트 `Dockerfile`을 쓰고 있는 것이다.

### 단계 2 — 비밀번호 변수
1. 서비스의 **Variables** 탭 → **New Variable** → 이름 `FLOWREADER_PASSWORD`, 값은 직접 정한 비밀번호.
2. 변수를 바꾸면 "staged changes"(대기 중 변경)가 생긴다. 내용을 확인하고 **Deploy**해야 적용된다.
3. 봉인(Seal)은 하지 않는다(위 2절).

### 단계 3 — 주소·리전·재우기·PR 미리보기·헬스체크
1. **주소**: 서비스 **Settings → Networking → Public Networking → Generate Domain**. `https://<이름>.up.railway.app` 주소가 생긴다. PR 미리보기 환경에 주소가 자동으로 붙으려면 이 기본(Railway 제공) 도메인이 있어야 한다.
2. **리전**: 서비스 **Settings**의 리전 선택에서 **Southeast Asia Metal (Singapore, `asia-southeast1-eqsg3a`)** 을 고른다(문서의 4개 리전 중 한국과 가장 가까움, DEC-154 (5)).
3. **재우기(Serverless)**: 서비스 **Settings → Deploy → Serverless**에서 **Enable Serverless**를 켠다. 켠 뒤에는 한 번 다시 배포해야 적용된다(문서: 실행 중인 컨테이너에는 바로 적용되지 않음).
   - 서비스가 5분 이상 밖으로 나가는 통신이 없으면 잠든다(실제로는 5~10분). 이 앱은 실행 중 바깥으로 요청을 보내지 않는다(모델 내려받기 꺼짐, 외부 API 없음). 읽는 동안에는 잠들지 않도록 앱이 마지막 응답 4분 뒤 상태를 한 번 조회한다. 읽기 화면이 보이고 온라인이며, 서버에 문서가 있고 아직 열지 않은 구간이 있을 때만이고, 조작 없이 10분이 지나거나 화면이 꺼지면 멈춘다(T54, DEC-431). T54 C7(2026-12-31)에서 한 구간에 11분 52초 머문 뒤에도 서버에 문서가 남아 있었다.
   - 잠든 뒤 첫 요청은 깨우느라 느리고 **502가 한 번 날 수 있다**. 새로고침하면 된다. 첫 구간 변환은 모델을 처음 메모리에 올리므로 더 느리다.
4. **PR 미리보기**: 프로젝트 **Settings → Environments** 탭에서 PR Environments를 켠다. PR을 열면 임시 환경이 생기고, PR을 병합하거나 닫으면 지워진다.
5. **헬스체크(권장)**: 서비스 **Settings**의 healthcheck path에 `/api/health`를 넣는다. 새 배포가 이 주소에서 200을 낼 때만 트래픽이 넘어간다(기본 대기 300초). 이 주소는 Docling을 불러오지 않아 기동 직후 바로 응답한다.
6. **재시작 정책**: 기본값 `On Failure`(최대 10회)를 그대로 둔다(문서상 Hobby에서 바꿀 수 있음).

### 단계 4 — 사용량 알림·하드 한도 (DEC-157: 알림 $5, 한도 $10)
1. Workspace Usage 화면(https://railway.com/workspace/usage)에서 **Set Usage Limits**를 누른다.
2. **Compute Usage**에 **Custom email alert** `$5`, **Hard limit** `$10`을 넣는다(문서상 하드 한도 최솟값이 $10).
3. 하드 한도에 닿으면 Railway가 **모든 서비스를 내린다**(시연 중이면 멈춘다). 75%·90%·100%에서 메일이 온다. 다시 켜려면 한도를 올리거나 없앤다.
4. 설정 화면을 캡처해 금액만 보이게 저장한다(K9 (d) 증거, 계정 정보는 가림).

### 단계 5 — 배포본 확인용 비밀번호 전달
배포본 확인 러너(`e2e_deployed/`)를 돌릴 사람의 터미널에서만 환경 변수로 넣는다. 파일·채팅·커밋에 쓰지 않는다.

```bash
# macOS·Linux (저장소 루트). read -s는 입력이 화면에 보이지 않는다
export FLOWREADER_BASE_URL=https://<이름>.up.railway.app
read -s FLOWREADER_PASSWORD && export FLOWREADER_PASSWORD
backend/.venv/bin/python -m pytest e2e_deployed -rA
```

```powershell
# Windows PowerShell
$env:FLOWREADER_BASE_URL = "https://<이름>.up.railway.app"
$env:FLOWREADER_PASSWORD = Read-Host -MaskInput "password"
backend/.venv/Scripts/python.exe -m pytest e2e_deployed -rA
```

두 변수가 모두 없으면 러너는 전부 건너뛴다(skip). 하나만 있으면 설정 오류로 멈춘다. 러너가 하는 일: health(깨우기 대기 최대 600초) → 화면 공개 확인 → 비밀번호 없으면 401·틀리면 401(1초 지연)·맞으면 쿠키 → 샘플 업로드(`open`만) → 1–5쪽 정답표 정확 대조(텍스트 37 + 그림 2)·로그 `processedPages` 1..5·사용자가 6–10쪽을 열기 전 11쪽 변환 0 → 같은 구간 재요청 `cache_hit` → 그림 응답 캐시 헤더 → 30 MiB+1 바이트 전송 413 → 시스템 Chrome 390px에서 비밀번호 → 샘플 열기 → 첫 구간 39블록 표시. 끝에 `T25 deployed results`로 깨우기·첫 구간 시간을 출력한다. 샘플은 서버에 30분 남았다가 지워진다.

### 단계 6 — 휴대폰 확인(선택)
휴대폰 브라우저로 주소를 열고 비밀번호 화면 → 문서 열기 → 첫 구간을 본다. 하지 않았으면 "미수행"으로 기록한다.

## 4. 배포·롤백·비밀번호 변경·확인 방법

| 하고 싶은 것 | 방법 |
|---|---|
| 새 버전 배포 | `main`에 병합하면 자동 배포된다. 서비스 **Deployments** 탭에 새 커밋이 생기는지 본다. 수동으로는 명령 팔레트(`Ctrl/Cmd + K`) → **Deploy Latest Commit** |
| PR 미리보기 | PR을 열면 임시 환경과 주소가 생긴다(Railway 봇이 PR에 댓글로 알림). 주소를 열어 **비밀번호 화면이 나오는지** 확인한다. `GET <주소>/api/session`이 `{"authRequired":true,...}`이면 잠겨 있다. **PR 환경 배포가 실패하면** 배포 로그에서 `FLOWREADER_PASSWORD is empty while running on Railway`를 찾고, 비밀번호 변수가 봉인됐거나(봉인 변수는 PR 환경에 복사되지 않음) 빠졌는지 확인한다. 봉인을 풀 수는 없으므로 봉인하지 않은 새 변수로 다시 넣거나 그 PR 환경의 Variables에 직접 넣는다 |
| 롤백 | 서비스 **Deployments** 탭 → 이전 배포 줄 끝의 점 세 개(⋯) → **Rollback**. 이미지와 변수가 그때 것으로 돌아간다. Hobby는 지워진 배포의 이미지를 72시간 보관한다(그 뒤에는 Redeploy로 다시 빌드) |
| 비밀번호 변경 | **Variables**에서 값을 바꾸고 staged changes를 **Deploy**. 이전 비밀번호로 받은 쿠키는 자동으로 무효가 되어 모두 다시 입력해야 한다 |
| 잠들었는지 | 5~10분 쓰지 않은 뒤 **Metrics**·배포 상태를 보거나, 주소를 열어 첫 응답이 늦는지 본다. 잠든 뒤 깨어난 서버에서는 이전에 올린 문서가 `document_not_found`(문서 ID를 모름)여야 한다 — 화면은 들고 있는 파일로 한 번 다시 올려 이어 읽는다 |
| 사용량 | Workspace Usage 화면에서 이번 달 사용량·알림·한도를 본다 |
| 빌드 확인 | 서비스 **Deployments** → 해당 배포 → Build Logs. `docling 2.157.0 torch 2.15.0+cpu`, `docling models cached`, `docling models load offline` 줄이 보여야 한다. 이미지 크기·빌드 시간을 이 화면에서 기록한다 |

### 서비스 워커 해제 (오프라인 준비에 문제가 생겼을 때, T42·DEC-458)

배포를 되돌리거나 `sw.js`를 지우는 것으로는 이미 설치된 기기가 풀리지 않는다. 옛 화면이 계속 보이거나 앱이 열리지 않으면 이렇게 한다.

1. `frontend/vite.config.ts`의 `const SERVICE_WORKER = true;`를 `false`로 바꿔 커밋하고 배포한다.
2. `<배포 주소>/sw.js`를 열어 `const BUILD = {…"off":true…}`인지 확인한다.
3. 사용자가 온라인에서 앱을 열거나 새로고침하면 기기가 스스로 앱 캐시를 지우고 등록을 푼 뒤 화면을 새로 불러온다. 저장한 PDF·구간·북마크·설정은 그대로다.
4. 해제 중에는 오프라인으로 앱을 열 수 없고 준비 카드도 보이지 않는다. 오래 열지 않은 기기를 위해 해제 배포를 충분히 유지한다.
5. 원인을 고친 뒤 `true`로 되돌려 배포하면 다음에 접속할 때 다시 준비한다.

해제 배포 중에는 `e2e_deployed/test_deployed_offline.py`가 실패하는 것이 정상이다.

## 5. 비용 주의

- Hobby는 월 $5이고 그 안에 사용량 $5가 포함된다. 넘으면 초과분이 청구된다. 빌드는 무료다.
- 단가(문서 기준): 메모리 GB당 월 $10, vCPU당 월 $20, 나가는 트래픽 GB당 $0.05. Docling+torch는 GB 단위 메모리를 쓰므로 **잠들지 않고 계속 켜져 있으면 $5를 넘을 수 있다.** Serverless를 꼭 켠다.
- PR 미리보기 환경도 사용량을 쓴다. PR을 오래 열어 두지 않는다.
- 하드 한도 $10에 닿으면 서비스가 멈춘다(단계 4).

## 6. 확인 필요 (공식 문서에서 찾지 못했거나 실제 관찰이 필요한 것)

1. **잠들 때 파일이 지워지는가**: 문서는 잠든 서비스를 "멈춘다(stop)"고만 하고, 컨테이너 디스크가 지워지는지·종료 신호(SIGTERM)를 보내는지는 적지 않았다. 앱은 다시 시작하면 새 임시 폴더를 쓰므로 이전 문서 ID는 어차피 `document_not_found`가 된다. 다만 파일 자체가 지워지는지는 K9 (c)에서 관찰로 확인한다. 지워지지 않는다면 보관 안내 문구(DEC-156 "서버가 쉬는 상태가 되면 삭제")를 고쳐야 하므로 멈추고 알린다.
2. **`.dockerignore` 적용**: Docker 표준 동작이지만 Railway 문서에서 따로 확인하지 못했다. 빌드 로그의 컨텍스트 크기(수 MB 수준이어야 함)로 확인한다.
3. **설정 파일(`railway.json`·`railway.toml`)을 쓰지 않은 이유**: Railway 문서상 Config as Code는 더 이상 권장되지 않고(deprecated) 새 서비스는 사용할 수 없으며 2027-01-01에 읽기를 멈춘다. 대체 수단(Infrastructure as Code)은 Railway CLI와 새 npm 패키지가 필요해 범위 밖이다. 그래서 헬스체크·재시작·Serverless는 단계 3에서 화면으로 설정한다.
4. **메뉴 이름**: 아래 문서의 이름을 옮겼다. 실제 화면에서 이름이 다르면 알려 준다.
5. **깨우는 데 걸리는 시간**: 문서는 "작은 지연"이라고만 한다. 러너가 `wake_seconds`·`first_segment_seconds`로 기록한다(Q-NF-PERF-1, 합격 기준 아님).
6. **메모리 사용량**: 측정 전이다. 첫 변환 뒤 **Metrics**의 메모리 값을 기록한다.

## 7. 공식 문서 출처 (모두 2026-12-11 확인)

- Quick start(GitHub 저장소로 배포, New Project·Deploy Now·Add Variables): https://docs.railway.com/quick-start
- Dockerfiles(루트 `Dockerfile` 자동 사용, `Using detected Dockerfile!`): https://docs.railway.com/builds/dockerfiles
- Config as Code(deprecated, 새 서비스 불가, 2027-01-01 종료): https://docs.railway.com/config-as-code/reference · https://docs.railway.com/infrastructure-as-code
- Variables(Variables 탭·New Variable·staged changes·Sealed 변수는 PR 환경에 복사 안 됨·봉인 해제 불가): https://docs.railway.com/variables
- Railway 제공 변수(모든 빌드·배포에 `RAILWAY_PROJECT_ID`·`RAILWAY_ENVIRONMENT_ID`·`RAILWAY_SERVICE_ID` 등 주입): https://docs.railway.com/variables/reference#railway-provided-variables
- Domains(Settings → Networking → Public Networking → Generate Domain): https://docs.railway.com/networking/domains/working-with-domains
- Regions(Southeast Asia Metal, Singapore, `asia-southeast1-eqsg3a`): https://docs.railway.com/deployments/regions
- Serverless(5분 무통신 후 잠듦, 첫 요청 502 가능, 켠 뒤 재배포 필요): https://docs.railway.com/deployments/serverless
- Cost control(Settings → Deploy → Serverless, Set Usage Limits, Custom email alert·Hard limit, 최소 $10): https://docs.railway.com/pricing/cost-control
- Plans(Hobby $5·사용량 $5 포함·자원 상한·단가·이미지 보관 72시간): https://docs.railway.com/pricing/plans
- Free plan·Trial(메모리 0.5 GB·1 GB, 리전 선택은 Hobby): https://docs.railway.com/pricing/free-plan
- Environments(Project Settings → Environments, PR Environments): https://docs.railway.com/environments
- GitHub autodeploys(trigger branch, Deploy Latest Commit): https://docs.railway.com/deployments/github-autodeploys
- Healthchecks(healthcheck path, 기본 300초, PORT 사용): https://docs.railway.com/deployments/healthchecks
- Restart policy(기본 On Failure 10회): https://docs.railway.com/deployments/restart-policy
- Deployment actions(Rollback·Redeploy): https://docs.railway.com/deployments/deployment-actions
- Deployment teardown(이전 배포에 SIGTERM 뒤 SIGKILL): https://docs.railway.com/deployments/deployment-teardown
- Public networking specs & limits(요청 최대 15분·5분 무전송 시 종료·본문 5분 안에 업로드·`X-Forwarded-Proto: https`): https://docs.railway.com/networking/public-networking/specs-and-limits
- Docling 모델 미리 받기·오프라인 사용(첫 사용 때 자동 다운로드, 미리 받기 방법): https://docling-project.github.io/docling/usage/advanced_options/
- Docling 공식 Dockerfile(v2.157.0, python:3.11-slim-bookworm·CPU torch·libgl1·libglib2.0-0): https://github.com/docling-project/docling/blob/v2.157.0/Dockerfile

## 8. T28 배포본 인수 운영 메모 (DEC-161, 근거 `docs/tasks/T28.md` K2~K7)

- **전체 인수 실행**: 단계 5와 같은 환경 변수로 `backend/.venv/bin/python -m pytest e2e_deployed -rA`(약 2분, 깨어 있는 상태 기준). T28 파일: `test_t28_api_acceptance.py`(K1·K2·K7), `test_t28_browser_must.py`(K3, 390·360), `test_t28_r2_features.py`(K4), `test_t28_k5_timing.py`(K5). 증거는 `docs/evidence/T28/deployed/`(Git 제외)에 쓴다.
- **테스트 문서**: 첫 변환을 보려는 시나리오는 샘플 끝에 주석 한 줄을 붙인 사본(실행마다 새 문서 ID)을 올린다. 서버에 문서 삭제 API가 없으므로 사본은 30분 보관 청소(또는 잠들 때)로 지워진다. 한 번 실행에 사본 5개(API 1·브라우저 2·T27 1·K5 1)가 30분 동안 남는다.
- **`test_deployed_webapp.py` 주의**: 이 T32 파일은 CDP 결과를 `docs/evidence/T32/deployed/cdp-deployed.json`에 고정으로 덮어쓴다. 실행 전에 그 파일을 다른 곳에 복사해 두고, 실행 뒤 필요하면 되돌린다.
- **30분 삭제 관찰(K6)**: `backend/.venv/bin/python e2e_deployed/t28_retention_watch.py start`로 사본 하나를 올리고 마지막 접근 시각을 기록한다. 기한(마지막 접근 + 1800초 + 청소 60초 + 여유 60초) 전에는 그 문서에 어떤 요청도 보내지 않는다(로그 읽기도 마지막 접근을 갱신한다). 기한 뒤 `... t28_retention_watch.py check`(기다리려면 `--wait`) → `404 document_not_found`이면 관찰 성공. `--keepalive`를 주면 기다리는 동안 `/api/health`만 60초마다 보내 잠들지 않게 하므로 "30분 청소" 경로를, 주지 않으면 "잠들 때 삭제" 경로(또는 청소)를 본다. 결과는 `docs/evidence/T28/deployed/k6-result.json`.
- **깨운 직후 시간(K5)**: 30분 넘게 아무 요청이 없던 뒤 `test_t28_k5_timing.py`를 가장 먼저 실행하면 깨우기 시간과 그 직후 첫 변환 시간이 함께 기록된다(라벨 `after-wake`, 깨우기 3초 이상일 때). 사용량 화면의 누적 비용은 사용자가 Workspace Usage에서 읽어 알려 준다.
