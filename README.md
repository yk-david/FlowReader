# FlowReader

**두 단 기술 PDF를 휴대폰 세로 화면에서 한 열로 읽는 웹 앱.** 제목·문단·그림·캡션을 읽는 순서대로 보여 줍니다. 그림 출처를 누르면 원본 PDF의 해당 쪽이 열리고, 돌아오면 보던 그림에서 다시 읽을 수 있습니다.

텍스트층이 있는 **30 MiB 이하(31,457,280바이트)**의 PDF를 대상으로 합니다. 스캔본 OCR, 비밀번호로 잠긴 PDF, 복잡한 표·수식의 한 열 변환은 지원 범위에 포함되지 않습니다.

현재 구현과 검증 상태는 [SPEC](docs/SPEC.md)에서 확인할 수 있습니다. 차수별 요구사항은 [1차 PRD](PRD.md), [2차 PRD](docs/PRD-R2.md), [3차 PRD · 기기 내 변환과 오프라인 읽기](docs/product/PRD3.md)에 정리했습니다. 3차는 구현 중입니다.

## 로컬에서 시작하기

모든 명령은 저장소 루트에서 실행합니다. **Python 3.11**과 **Node.js/npm**이 필요합니다. Node.js는 22.22.2 이상인 22.x를 권장합니다. 브라우저 테스트에는 설치된 Google Chrome을 사용합니다.

### 1. 프로젝트 안에 패키지 설치

새 체크아웃이라면 다음 명령을 실행합니다. Python 패키지는 `backend/.venv`, 프런트엔드 패키지는 `frontend/node_modules`에 설치됩니다.

**macOS**

```bash
python3.11 -m venv backend/.venv
backend/.venv/bin/python -m pip install -r backend/requirements-dev.txt
npm --prefix frontend ci
```

**Linux·WSL2**

시스템 Python이 3.11이 아니면 [uv](https://docs.astral.sh/uv/)로 3.11을 받아 시스템 패키지를 공유하지 않는 독립 venv를 만듭니다. Docling 모델은 첫 변환 때 내려받습니다(아래 2절).

```bash
uv python install 3.11
uv venv --python 3.11 backend/.venv
uv pip install --python backend/.venv/bin/python -r backend/requirements-dev.txt
npm --prefix frontend ci
```

WSL2에서는 WSL 안에 설치한 Linux용 Google Chrome을 사용합니다. WSL 바깥 Windows의 Chrome은 브라우저 테스트에 쓰지 않습니다.

<details>
<summary>Windows PowerShell</summary>

```powershell
py -3.11 -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
npm --prefix frontend ci
```

이후 명령의 `backend/.venv/bin/python`은 `.\backend\.venv\Scripts\python.exe`로 바꿔 실행합니다.

</details>

### 2. Docling 모델 받기

아래 명령은 샘플 PDF의 1–5쪽을 변환합니다. 모델이 없으면 Hugging Face에서 내려받아 사용자 로컬 캐시(기본값 `~/.cache/huggingface/hub`)에 저장합니다. 출력의 `"pass": true`로 텍스트 블록 순서와 그림 개수가 정답표와 일치하는지 확인할 수 있습니다.

```bash
backend/.venv/bin/python scripts/parser_repro.py 1 5
```

모델을 받은 후에는 캐시를 재사용합니다. 네트워크 없이 캐시가 충분한지 확인하려면 macOS에서 위 명령 앞에 `HF_HUB_OFFLINE=1`을 붙입니다. 실행 중 외부 LLM API는 사용하지 않습니다.

### 3. 백엔드와 프런트엔드 실행

각 명령을 **별도 터미널**에서 실행한 뒤 [http://127.0.0.1:5173](http://127.0.0.1:5173)을 엽니다. Vite가 `/api` 요청을 `127.0.0.1:8000`으로 전달합니다.

```bash
backend/.venv/bin/python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

```bash
npm --prefix frontend run dev
```

화면이 열렸는데 파일을 읽지 못하면 [API 상태](http://127.0.0.1:5173/api/health)에서 `status: "ok"`가 나오는지 먼저 확인하세요. 작업을 마치면 두 터미널에서 `Ctrl+C`로 종료합니다.

### 4. 준비 상태 확인 (macOS·Linux·WSL2)

작업을 시작하기 전에 저장소 루트에서 다음 명령으로 준비 상태를 확인할 수 있습니다.

```bash
./init.sh --check
```

환경 종류(macOS·Linux·WSL2), `backend/.venv` Python과 Docling 버전, Node·npm, `frontend/node_modules`, 시스템 Google Chrome, Docling 모델 캐시, 보호 파일 해시와 문서 정합성, 포트 8000·5173·4173·8011~8015의 사용 여부, 현재 작업과 다음 단계를 보여 줍니다. 모델 캐시는 설치 여부만 확인하며 변환 성공을 뜻하지 않습니다. 번들 Chromium과 WSL 바깥 Windows Chrome은 시스템 Chrome으로 인정하지 않습니다.

이 명령은 **읽기 전용**입니다. 파일을 쓰거나 패키지·모델을 설치하지 않고, 네트워크·테스트·서버를 사용하지 않으며, 포트를 열거나 프로세스를 끄지 않습니다. 빠진 것이 있으면 준비 방법을 글로만 안내합니다. 종료 코드는 `0` 문제 없음, `1` 준비가 덜 되었거나 보호 파일·문서 점검 실패(FAIL 1개 이상), `2` 사용법 오류(`--check` 외 인자, 점검하지 않음)입니다. 포트 사용 여부는 정보로만 표시하며 종료 코드에 영향을 주지 않습니다.

## 샘플로 사용해 보기

1. **PDF 파일 선택**에서 [11쪽 검증용 샘플](samples/sample-11p.pdf)을 엽니다. 총 11쪽이 표시되고, 첫 1–5쪽의 제목·문단·그림·캡션이 한 열로 나타납니다.
2. **다음 구간 읽기**를 한 번 누르면 6–10쪽이 추가됩니다. 11쪽은 직접 요청하거나 6–10쪽을 70% 읽었을 때만 변환됩니다. 현재 구간을 70% 읽으면 서버가 바로 다음 한 구간을 미리 변환해 둘 수 있으며(조건은 [SPEC §3.2](docs/SPEC.md)), 화면에는 직접 열어야 추가됩니다. **구간 이동**에서 1–5쪽으로 돌아가면 서버가 변환 결과를 재사용합니다.
3. 4쪽의 **그림 출처 · 원본 4쪽 보기**를 누릅니다. 원본에서 앞뒤 쪽 이동과 확대·축소를 해 본 뒤 **읽기로 돌아가기**를 눌러 같은 그림으로 돌아옵니다.
4. 문단의 글자를 선택해 **북마크 추가**를 누릅니다. **북마크 목록**에서 해당 문단으로 이동하거나 북마크를 해제할 수 있습니다.
5. 상단에서 테마(기기 설정·밝게·어둡게)와 UI 언어(한국어·English)를 바꿉니다. 하단의 **읽기 설정**에서는 글꼴(산세리프·세리프), 글자 크기(16–24px, 기본 18px), 줄 간격(1.4–2.0, 기본 1.6)을 바꿀 수 있습니다. UI 언어를 바꿔도 PDF 본문은 원문 그대로입니다.

같은 브라우저에서 같은 주소로 접속해 같은 PDF를 다시 열면 북마크를 불러옵니다. 북마크와 읽기 설정은 브라우저 `localStorage`에 저장되며, 열린 문서와 읽던 위치는 새로고침 후 복원되지 않습니다.

## 동작 방식과 코드 구조

1. **열기:** FastAPI가 PDF를 서버의 임시 폴더에 저장하고 `pypdfium2`로 쪽수를 확인합니다. 업로드 API 자체는 변환하지 않습니다. 업로드가 성공하면 브라우저가 첫 구간을 요청합니다.
2. **변환:** UI는 최대 5쪽씩 요청합니다. 읽기 화면이 보이고 온라인일 때 현재 구간을 70% 읽으면, 아직 열지 않은 바로 다음 한 구간의 미리 준비도 요청합니다. 백엔드는 요청 범위만 담은 임시 PDF를 만들고 Docling 2.157.0으로 처리합니다. 응답의 블록에는 원본 쪽 번호와 좌표가 남고, 그림은 PNG로 제공됩니다.
3. **재사용:** 백엔드는 `(documentId, parserVersion, startPage, endPage)`별로 변환 결과를 프로세스 메모리에 저장합니다. 같은 구간의 동시 요청은 한 번만 변환하며, 실패한 결과는 저장하지 않습니다.
4. **원본 보기:** 브라우저의 PDF.js가 처음 선택한 파일을 직접 그립니다. 원본 쪽 이동·확대·복귀에는 서버 변환이 필요 없습니다.

| 경로 | 역할 |
| --- | --- |
| [`frontend/src/app/`](frontend/src/app/) · [`frontend/src/reader/`](frontend/src/reader/) | React·TypeScript 화면 전환, 문서 열기, 구간 상태, 한 열 읽기 |
| [`frontend/src/original/`](frontend/src/original/) · [`frontend/src/bookmarks/`](frontend/src/bookmarks/) | PDF.js 원본 렌더링과 복귀 위치, 문단 북마크 |
| [`frontend/src/settings/`](frontend/src/settings/) · [`frontend/src/i18n/`](frontend/src/i18n/) | 읽기 설정과 브라우저 저장, 한국어·영어 UI 문구 |
| [`backend/app/`](backend/app/) | FastAPI 라우트, 업로드 제한, 구간 캐시, Docling 어댑터, 변환 로그 |
| [`backend/tests/`](backend/tests/) · [`e2e/`](e2e/) | 백엔드 테스트와 실제 브라우저 검증. 프런트엔드 테스트는 `frontend/src/`의 `*.test.ts`, `*.test.tsx` |
| [`samples/`](samples/) · [`scripts/`](scripts/) · [`spike/`](spike/) | 검증용 PDF와 독립 정답표, 상태 점검과 파서 재현, 초기 파서 실험 기록 |

서버는 업로드한 원본, 그림 파일, 변환 로그를 OS 임시 폴더의 `flowreader-*` 아래에 둡니다. 정상 종료 시 해당 폴더가 삭제되고 메모리 캐시도 사라집니다. 강제 종료하면 파일이 남을 수 있습니다. 앱에는 로그인이나 사용자별 저장소가 없으며, 같은 서버에서 동일한 파일을 열면 문서 ID와 변환 캐시를 공유합니다.

### API와 변환 로그

| 메서드·경로 | 역할 |
| --- | --- |
| `GET /api/health` | 서버 상태와 파서 버전 확인 |
| `POST /api/documents` | 멀티파트 `file` 업로드, 문서 ID와 총 쪽수 반환 |
| `POST /api/documents/{id}/segments` | `startPage`, `endPage`(1부터, 양 끝 포함)로 구간 요청. `purpose: "prefetch"`는 바로 다음 한 구간 미리 준비, `cachedOnly: true`는 이미 변환된 결과만 확인하고 없으면 변환하지 않음 |
| `GET /api/documents/{id}/assets/{assetId}` | 추출한 그림 PNG 조회 |
| `GET /api/documents/{id}/log` | 문서별 변환 이벤트 조회 |

`documentId`는 업로드 응답에서 확인할 수 있습니다. 로그의 `open`은 파일 열기, `parse.processedPages`는 실제 변환한 쪽, `cache_hit`은 재사용을 나타냅니다. `source`는 사용자 요청(`user`)과 미리 준비(`prefetch`)를 구분합니다. 11쪽 샘플에서 1–5쪽으로 다시 이동했을 때 `cache_hit`은 늘고 `parse`는 늘지 않아야 합니다. 예외는 1–5쪽을 70% 읽었고 6–10쪽이 아직 변환되지 않았을 때 생길 수 있는 미리 준비(`source: "prefetch"`)의 `parse` 한 건입니다. 알려진 결함도 하나 있습니다. 저장 목록에서 다시 열었거나 다른 탭·기기에서 같은 파일을 다시 올린 문서에서, 서버에 PDF는 있고 1–5쪽 결과가 없으며, 문서를 연 뒤 1–5쪽이 화면에 있는 동안 사용자 구간 요청이 "문서 없음" 응답을 받은 적이 없으면, `준비 완료`인 1–5쪽을 누를 때 그 구간이 다시 변환될 수 있습니다(`source: "user"`의 `parse` 최대 한 건, [SPEC §3.2](docs/SPEC.md)). 로그에는 PDF 본문이나 파일 이름을 넣지 않습니다.

## 테스트와 빌드

```bash
# 빠른 백엔드 테스트(Docling 미사용)와 프런트엔드 테스트
backend/.venv/bin/python -m pytest backend -m "not real"
npm --prefix frontend test

# 실제 Docling과 샘플 정답표를 사용하는 백엔드 테스트
backend/.venv/bin/python -m pytest backend -m real

# 실제 서버와 시스템 Chrome을 사용하는 브라우저 테스트
backend/.venv/bin/python -m pytest e2e

# 정적 번들 빌드 및 로컬 미리보기(백엔드는 별도 기동)
npm --prefix frontend run build
npm --prefix frontend run preview
```

브라우저 테스트는 백엔드와 Vite 개발 서버를 자동 기동하므로 **8000·5173 포트는 비워 둡니다**. 기본 뷰포트는 390×844입니다. `playwright install`로 번들 Chromium을 받을 필요는 없습니다. 빌드 결과는 `frontend/dist/`에 생성되고, 미리보기는 [http://127.0.0.1:4173](http://127.0.0.1:4173)을 사용합니다.

macOS에서 브라우저 테스트를 마친 뒤 Vite 프로세스가 5173 포트에 남는 것을 확인했습니다. 다음 실행에서 포트가 사용 중이면 `lsof -nP -iTCP:5173 -sTCP:LISTEN`으로 확인하고, 이전 테스트가 띄운 Vite 프로세스만 종료하세요. 같은 환경의 Chrome 158에서는 [`e2e/test_original.py`](e2e/test_original.py)의 원본 150% 확대 캔버스 검사도 실패가 재현되었습니다.

`backend/.venv/bin/python scripts/init_check.py`는 의존성·모델 캐시와 보호 파일 해시를 점검합니다. 보호 대상인 [PRD 원본 보관본](docs/PRD.pdf)과 [루트 사본](flow_reader.pdf)은 저장소에 포함되어 있어 별도로 복사할 필요가 없습니다. 앱 실행과 샘플 검증에는 저장소의 샘플 PDF를 사용합니다.

## 관련 문서

- [시연 절차](docs/DEMO.md) — 화면별 조작, 로그 확인, 모바일 기기에서 체험하기
- [아키텍처와 API 계약](docs/ARCHITECTURE.md#5-api-계약) — 데이터 모델, 범위 규칙, 응답과 오류 코드
- [검증 기준](docs/QUALITY.md) · [진행 및 평가 기록](docs/PROGRESS.md) — 실제 파서·브라우저 검증과 모의 테스트의 구분
- [의사결정 기록](docs/DECISION.md) — 구현 선택과 확인이 필요한 요구사항
- [디자인 기준과 라운드](docs/design/README.md) — 현재 디자인 토큰·화면 구조, 외부 디자이너 작업 방법
- [작업 지도](docs/taskmap.html) — PLAN·PROGRESS에서 생성한 작업·상태·선행·검증 연결 그림(scripts/build_taskmap.py)
