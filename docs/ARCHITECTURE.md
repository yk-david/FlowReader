# ARCHITECTURE

근거: [PRD.md](../PRD.md) v1.2 §13 기술 환경, FR-001~004, UI-001~005. 상태가 "확정"이 아닌 항목은 `DECISION.md`의 ID로 연결한다.
이 문서는 설계이며 구현은 시작하지 않았다.

## 1. 구성

```
[브라우저: React+TS+Vite]                [백엔드: FastAPI]
 ├ PDF.js: 원본 쪽 렌더(로컬 File)         ├ documents: 업로드·쪽수·식별자
 ├ Reader: 한 열 블록 렌더                 ├ segments: 쪽 범위 → 블록
 ├ SegmentStore: 메모리 상태               ├ SegmentCache: (docId, parserVer, start, end)
 ├ Bookmarks / Settings: localStorage      ├ Parser adapter: Docling → (대안) PyMuPDF
 ├ 홈 화면 웹앱(R2-012, T32): 매니페스트·아이콘
 ├ 서비스 워커(R3-004, T42 구현 중, DEC-279·455): 앱·PDF.js 자산만 기기에 준비. `/api/*`는 가로채지도 저장하지도 않음, 비밀번호가 있으면 로그인 뒤에만 등록
 ├ Library(R2-002, T26): IndexedDB         │
 │   PDF·준비 구간·그림 저장, persist 요청 │
 └ 390px 인수 화면                         └ ConvertLog: JSONL (요청·실제 변환·캐시)
                    └── HTTP/JSON ──┘
검증 하네스(pytest · vitest · Playwright)는 정답표(JSON)와 ConvertLog를 읽는다.
```

원칙 (PRD 제약에서 직접 도출)
- 파서는 **요청 구간만** 받는다. 전체 PDF를 파서에 넘기는 경로를 코드에 두지 않는다.
- 외부 LLM API 호출 없음. 파서 설치·모델 다운로드 네트워크만 예외.
- 원본 쪽 보기는 브라우저가 보유한 `File`을 PDF.js로 그린다. 서버에서 원본을 다시 내려받지 않는다 (D-006).
- **브라우저 저장소(R2-002, T26, DEC-148·158)**: 연 PDF·준비 구간 결과·그림 바이트를 사용자 브라우저 IndexedDB(`flowreader` v1)에 저장해 목록에서 다시 연다. 저장 구간이 하나라도 있으면 첫 구간이 없어도 문서 API 요청 없이 열고, 하나도 없을 때만 업로드 뒤 1–5쪽을 연다. 저장소가 불러온 구간은 칩을 눌러도 서버에 묻지 않는다(T40, DEC-445). 서버는 여전히 문서를 30분만 보관하며, 서버가 잊은 뒤 사용자가 미준비 구간을 요청하면 저장 PDF를 다시 올린다(DEC-156. 미리 준비 요청은 다시 올리지 않는다, DEC-386). 저장 유지는 `navigator.storage.persist()`로 요청만 하고 보장하지 않는다(iOS Safari 7일 규칙). 북마크·설정은 localStorage 그대로.
- 과도한 계층 금지: DB·큐·계정 없음. 캐시는 프로세스 내 dict + 디스크 임시 폴더. **R2 예외(DEC-145·146, T25)**: Railway 서비스 1개 배포(Dockerfile 하나, FastAPI가 프런트 정적 파일과 `/api`를 함께 서빙)와 공유 비밀번호 1개(계정 없음)만 허용한다. 영구 볼륨·서버 여러 개·사용자별 저장은 두지 않는다.

## 2. 구간(Segment) 규칙

- 크기 5쪽 고정 창 `[5k+1, min(5k+5, 총 쪽수)]`, 양 끝 포함, 1-기반: `[1–5]`, `[6–10]`, `[11–11]`. 마지막 창은 총 쪽수에서 자른다.
- 열기: 파일 업로드·총 쪽수 조회만 한다 (**파서 변환 0쪽**) → 곧바로 `[1–5]` 요청.
- **(T27, DEC-150·159)** 어느 창이든 사용자 조작(다음 구간·구간 칩·빈칸 버튼·검색 결과·북마크)으로만 요청한다. 스크롤·화면 진입만으로는 요청하지도, 화면에 구간을 더하지도 않는다. 예외는 바로 아래 미리 준비 하나다.
- **(T54, DEC-377·378·385·386)** 예외는 미리 준비 하나다. 현재 창을 70% 읽었고, 읽기 화면이 보이고 온라인이며, 다음 창이 아직 화면에 없고 현재 창을 이 서버 세션에서 사용자 요청으로 받은 적이 있으면 바로 다음 한 창만 `purpose:"prefetch"`로 서버에 변환해 둔다. 동시에 하나, 사용자 요청이 먼저이며 결과는 화면·브라우저 저장소에 넣지 않는다. 두 창 이상 앞선 준비와 문서 전체 선변환은 없다.
- **(T54, DEC-431)** 읽는 동안 서버 깨워 두기: 읽기 화면이 보이고 온라인이며, 서버에 문서가 있고 아직 열지 않은 창이 있으며 최근 10분 안에 조작이 있으면, 마지막 서버 응답 4분 뒤 `GET /api/warmup`을 한 번 보낸다(5분이 넘었으면 보내지 않음). 문서의 마지막 접근은 갱신하지 않는다.
- "다음 구간 읽기": 읽던 블록이 속한 창 뒤의 첫 미준비 창(DEC-159, DEC-030 ① 대체). 뒤에 미준비 창이 없으면 버튼 대신 "뒤쪽 구간 모두 준비됨". 순서대로만 누르면 이전 규칙(준비된 마지막 쪽 + 1부터 5쪽)과 결과가 같다.
- 화면은 준비된 창을 쪽 순서로 놓고, 사이의 미준비 창은 빈칸(요청 대기, "N–M쪽 준비 안 됨" + "이 구간 변환")으로 표시한다.
- 북마크 이동: 문단이 속한 창이 화면에 준비돼 있지 않을 때만 그 창 하나를 요청하고, 서버 캐시에 있으면 그 결과를 재사용한다. 예외는 이동한 위치가 그 창의 70% 이상일 때의 위 미리 준비.
- **(T27, DEC-149)** 본문 검색: 준비 창은 클라이언트에서 블록 정확 검색(변환 0). 미준비 쪽은 브라우저가 PDF.js 텍스트층을 읽어 미리보기("근사치", 서버 요청·`parse` 0). 결과를 누르면 그 창만 요청해 해당 블록으로 이동한다(예외는 이동 뒤의 위 미리 준비). 검색어는 서버로 보내지 않는다.
- 캐시 키: `(documentId, parserVersion, startPage, endPage)`. 키가 다르면 결과를 섞지 않는다.

## 3. 파서 어댑터

```
ParserAdapter.parse(pdf_path, start, end) -> ParsedSegment
  1) 구간 쪽만 담은 임시 PDF를 만든다 (pypdfium2 `import_pages`, D-007)
  2) 임시 PDF를 파서(Docling)에 넘긴다
  3) 파서 결과의 쪽 번호를 원본 쪽 번호로 환산한다 (임시 n번째 → start+n-1)
  4) 파서가 실제 본 쪽 수를 ConvertLog.processedPages에 기록한다
```
- 이유: 파서가 `page_range` 같은 옵션을 지원하는지와 무관하게, **파서 입력 자체가 요청 구간뿐**임을 구조로 보장한다. 실제 처리 쪽 수는 임시 PDF의 쪽 수와 파서 결과의 쪽 수 두 값으로 교차 확인한다.
- Docling 채택 확정(S1 통과, D-001). 옵션: `do_ocr=False`, `generate_picture_images=True` (D-019·D-020). PyMuPDF 대안은 보류(D-002).
- 파서 출력 변환: 라벨 매핑 D-021, bbox는 좌상단 원점 0~1로 정규화 D-008.

## 4. 데이터 모델

모든 필드 이름은 JSON 기준(camelCase). 쪽 번호는 1-기반.

```ts
Document   { documentId: string        // 파일 바이트 SHA-256 앞 16자 (D-003)
             fileName: string
             totalPages: number
             parserVersion: string }   // 예: "docling-<version>"

Segment    { documentId, startPage, endPage,   // startPage·endPage는 총 쪽수로 자른 실제 범위(DEC-049)
             status: "done" | "failed",       // 동기 API라 "preparing"은 서버가 반환하지 않는다
             cacheHit: boolean,
             noTextPages: number[],           // 구간 안에서 텍스트층이 없는 원본 쪽(DEC-053). 실패 시 []
             blocks: Block[],
             error?: { code: string, message: string } }   // status가 "failed"일 때만

Block      { blockId: string           // `${documentId}:p${page}:b${쪽 안 순번}` (DEC-051 임시안. DEC-004 참고)
             kind: "heading" | "paragraph" | "figure" | "caption"
             readingOrder: number      // 구간 기준 0..n (DEC-051 임시안. 문서 전체 기준이 아님)
             page: number              // 원본 쪽
             bbox: [x0,y0,x1,y1]       // 원본 쪽 좌표, 좌상단 원점, 0~1 정규화 (D-008)
             text?: string             // heading/paragraph/caption
             assetId?: string          // figure. `p{page}f{k}` (DEC-054). 해당 없으면 키를 생략
             captionBlockId?: string   // figure → caption. 해당 없으면 키를 생략
             figureBlockId?: string }  // caption → figure. 해당 없으면 키를 생략

Bookmark   { documentId, page, blockId, textPreview: string, createdAt }   // localStorage

Settings   { theme: "system"|"light"|"dark", lang: "ko"|"en",
             font: "sans"|"serif", fontSizePx: 16|18|20|22|24,
             lineHeight: 1.4|1.6|1.8|2.0 }                                  // 기본: system, ko, sans, 18, 1.6
```
- 설정 5개는 키 5개로 각각 저장한다 (독립 저장). 키 접두사 `flowreader.`.
- 저장 불가(예외) 시 try/catch로 메모리 상태만 사용한다.

ConvertLog (JSONL, 한 줄 한 이벤트, PDF 원문 미포함)
```json
{"ts":"...","event":"open","documentId":"...","totalPages":11}
{"ts":"...","event":"segment_request","documentId":"...","start":1,"end":5,"source":"user"}
{"ts":"...","event":"parse","documentId":"...","start":1,"end":5,"inputPages":5,"processedPages":[1,2,3,4,5],"parserVersion":"...","elapsedMs":9700,"blockCount":39,"skippedItems":0,"source":"user"}
{"ts":"...","event":"cache_hit","documentId":"...","start":1,"end":5,"source":"user"}
{"ts":"...","event":"parse_failed","documentId":"...","start":6,"end":10,"code":"...","source":"prefetch"}
{"ts":"...","event":"prefetch_skipped","documentId":"...","start":6,"end":10,"code":"busy","source":"prefetch"}
```
`open`(열기·쪽수 조회)과 `parse`(실제 변환)는 별도 이벤트다 (PRD 5.2). 이벤트는 `open`·`segment_request`·`parse`·`cache_hit`·`parse_failed`·`prefetch_skipped`(T54) 6종이고 허용 키는 `ts`·`event`·`documentId`·`totalPages`·`start`·`end`·`inputPages`·`processedPages`·`parserVersion`·`elapsedMs`·`blockCount`·`skippedItems`·`code`·`source` 14개뿐이다(블록 텍스트·PDF 원문 없음, DEC-055·385). `source`(`"user"`|`"prefetch"`)는 `open`을 뺀 이벤트에 항상 쓰고, 없는 옛 줄은 `user`로 읽는다. 합쳐진 요청은 변환을 맡은 쪽의 `source`로 `parse`를, 기다린 쪽의 `source`로 `cache_hit`를 남긴다. `prefetch_skipped`의 `code`는 건너뛴 이유다. `segment_request`의 `code:"not_cached"`는 결과만 확인하는 되읽기(`cachedOnly`)에서 결과가 없어 변환 없이 끝났다는 뜻이다(T40, DEC-452). `elapsedMs`에는 직렬화 락 대기 시간이 포함된다.

**서버 준비 기록(T53, DEC-383)**: `<세션 폴더>/server.log.jsonl`(문서 폴더 밖, append 전용). 이벤트 `warm_start`·`warm_ready`·`warm_failed`, 허용 키 `ts`·`event`·`trigger`(`"warmup"`|`"segment"`)·`elapsedMs`·`code`. 문서 ID·파일 이름·경로·예외 문자열은 남기지 않는다. 문서별 ConvertLog와 별개다.

### 4.1 브라우저 저장 구조 (T26, DEC-158)

| 저장소 | 키 | 값 |
|---|---|---|
| `documents` | `documentId` | `fileName`, `totalPages`, `parserVersion`, `lastOpenedAt`(ISO), `pdf`(Blob), `size` |
| `segments` | `[documentId, parserVersion, startPage, endPage]` | `blocks`, `noTextPages`, `savedAt`, `schemaVersion`(T40, DEC-388. 없으면 1로 읽음) |
| `assets` | `[documentId, parserVersion, assetId]` | 그림 Blob(원래 Content-Type) |

앱 시작 때 `/api/health`가 응답으로 알려 준 `parserVersion`과 다른 `segments`·`assets`는 지운다(PDF·북마크 유지). 네트워크 오류·오프라인·401에서는 아무것도 지우지 않는다. `schemaVersion`이 현재 값(`SEGMENT_SCHEMA_VERSION` = 1)과 다른 구간은 지우지 않고 쓰지 않는다. 구간과 그 그림은 한 트랜잭션으로 저장하고 커밋된 뒤에만 저장 목록과 다시 열기에 준비됨으로 나온다. 읽기 화면의 "준비 완료"는 저장 여부와 무관하게 지금 읽을 수 있다는 뜻이다(T40, DEC-449). 삭제는 그 문서의 세 저장소 항목만(북마크 유지).

## 5. API 계약

기본 경로 `/api`. 오류 응답 `{ "error": { "code": string, "message": string } }`.

| 메서드·경로 | 요청 | 성공 응답 | 비고 |
|---|---|---|---|
| `POST /api/documents` | multipart `file` | `201 Document` | 저장·쪽수·식별자만. **파서 호출 금지.** 같은 바이트면 같은 `documentId`(재업로드 허용) |
| `POST /api/documents/{id}/segments` | `{startPage, endPage, purpose?}` | `200 Segment` | 멱등. 캐시 적중 시 `cacheHit:true`, 파서 미호출. 범위가 총 쪽수를 넘으면 잘라서 처리, 시작이 총 쪽수를 넘으면 `400`. `purpose`는 `"user"`(기본)·`"prefetch"`, 다른 값은 `400 range_invalid` |
| 〃 `purpose:"prefetch"` (T54, DEC-385) | `{startPage, endPage, purpose}` | `200 {documentId, startPage, endPage, status: "done", cacheHit}` 또는 `200 {…, status: "skipped", reason}` | 블록을 돌려주지 않는다. 첫 창이 아닌 정확한 5쪽 창만(`400`, 마지막 창은 끝 쪽이 총 쪽수와 같아야 함, DEC-433). `reason`: `disabled`(`FLOWREADER_PREFETCH=0`)·`not_adjacent`(앞 창이 이 서버 세션에서 사용자 요청으로 `done`된 적 없음)·`busy`(서버 어느 문서든 변환 중, 락을 기다리지 않음). 실패는 사용자 경로와 같은 상태·`error`, 캐시하지 않음. 마지막 접근 갱신 |
| 〃 `cachedOnly:true` (T40, DEC-450·451) | `{startPage, endPage, cachedOnly}` | 결과가 있으면 `200 Segment`(`cacheHit:true`), 없으면 `200 {documentId, startPage, endPage, status: "skipped", reason: "not_cached"}` | 화면에 이미 있는 구간의 되읽기용. 변환하지 않고 진행 중인 변환도 기다리지 않는다. 문서가 없으면 `404`. 불리언이 아니거나 `purpose:"prefetch"`와 함께면 `400`. 마지막 접근 갱신 |
| `GET /api/documents/{id}/assets/{assetId}` | – | 이미지 바이너리 | 그림 자산 |
| `GET /api/documents/{id}/log` | – | `{events: [...]}` | 검증 하네스용. 문서별 ConvertLog |
| `GET /api/health` | – | `{status, parser, parserVersion}` | 실행 확인. 인증 없이 공개 |
| `POST /api/warmup` | – | `200 {state: "warming"\|"ready"\|"failed"\|"disabled", elapsedMs}` | 보호 경로(T53, DEC-383). 변환기 생성·초기화를 뒤에서 시작하고 바로 응답. 멱등. PDF 변환 0. `FLOWREADER_WARMUP=0`이면 `disabled` |
| `GET /api/warmup` | – | `200 {state, elapsedMs, converterBuilds, events}` | 보호 경로. 상태 조회만(준비를 시작하지 않음). 준비 전이면 `idle`. `?timings=1`이면 단계별 시간 `timings: {cpuCount, prepare, converts}`를 더한다(측정용, 숫자와 정해진 단계 이름만, 메모리에만 둠, DEC-419) |
| `GET /api/session` | – | `200 {authRequired, authenticated}` | 공개(T25, DEC-146·155) |
| `POST /api/session` | `{password}` | `204` + `flowreader_session` 쿠키(HttpOnly·SameSite=Lax·7일, https면 Secure) | 불일치 1초 뒤 `401 auth_failed`. 비밀번호 미설정이면 `204`·쿠키 없음 |

**정적 파일 MIME(T32)**: `.webmanifest`는 `application/manifest+json`으로 명시 등록한다(이미지의 `/etc/mime.types` 유무와 무관하게). 매니페스트·아이콘은 정적 파일이라 비밀번호 없이 공개.

**정적 파일 캐시(T33, DEC-235)**: 실제로 내보낸 파일 기준으로 정한다. 정적 루트 `assets/` 안의 Vite 해시 자산은 `Cache-Control: public, max-age=31536000, immutable`, 그 밖의 정적 응답(index.html·SPA 폴백·없는 자산의 폴백·매니페스트·아이콘·`sw.js`·`/pdfjs/`의 cMap과 표준 글꼴)은 `no-cache`(매번 재검증). `sw.js`는 로그인 없이도 받을 수 있는 정적 파일이고, 서비스 워커가 기기에 준비하는 캐시는 이 HTTP 캐시와 별개다(DEC-456·457). `/api/*`·그림 자산(`private, max-age=86400`)은 바꾸지 않는다.

**접근 제한(T25)**: 환경 변수 `FLOWREADER_PASSWORD`가 있으면 `/api/health`·`/api/session` 밖의 모든 `/api/*`는 유효한 쿠키 없이 `401 auth_required`. 인증 검사는 업로드 크기 검사보다 먼저 한다. 정적 파일은 공개. 비밀번호·쿠키 값은 로그·응답 본문에 남기지 않는다. 미설정이면 1차와 같다(로컬 개발·e2e).

오류 코드: `unsupported_file`(PDF 아님), `file_too_large`(업로드 크기 상한 초과, DEC-104), `encrypted_pdf`, `corrupt_pdf`, `no_text_layer`(구간 전체에 텍스트층 없음 → 원본 확인 안내), `range_invalid`, `parse_failed`, `document_not_found`(알 수 없거나 형식이 틀린 문서 ID, DEC-039), `internal_error`(저장소 미초기화 방어 분기, DEC-046), `not_found`·`http_<상태>`(라우트 밖 요청, DEC-045).
HTTP 상태(T04 구현, DEC-039): `unsupported_file` 415(PDF 아님·0바이트·`file` 필드 누락) · `file_too_large` 413(업로드가 30 MiB = 31,457,280 B 초과, 크기 → 시그니처 → 쪽수 순으로 검사, DEC-104) · `corrupt_pdf` 422 · `encrypted_pdf` 422 · `document_not_found` 404 · `internal_error` 500. 구간 API(T05, DEC-048): `range_invalid` 400(정수가 아니거나 범위 밖. 끝이 총 쪽수를 넘는 것은 오류가 아니라 잘라서 처리) · `no_text_layer` 422 · `parse_failed` 500 · `asset_not_found` 404. 구간 변환 실패(`parse_failed`·`no_text_layer`)는 오류 본문이 아니라 `status:"failed"`와 `error`를 담은 Segment 본문으로 응답한다. 그 밖의 모든 오류 본문은 `{"error":{"code","message"}}`다.
- FR-003 예외: 실패 시 `status:"failed"`와 `error`를 반환하고 캐시에 저장하지 않는다. 재시도는 같은 요청을 다시 보낸다(실패한 미리 준비는 다시 보내지 않고 사용자 요청에 맡긴다, DEC-386). 클라이언트는 `blockId` 기준으로 중복을 제거한다.
- 동시 같은 구간 요청은 서버에서 하나로 합친다 (중복 변환 방지, 구현 시 락 한 개). 미리 준비 요청은 서버가 변환 중이면 합치지 않고 `busy`로 건너뛴다. `cachedOnly` 요청도 합치지 않는다. 같은 구간이 변환 중이면 `not_cached`로 바로 답한다.

## 6. 프런트엔드 구조

```
frontend/src/
  api/          # fetch 래퍼 (위 API만)
  reader/       # 한 열 렌더, 블록→DOM, 구간 상태, 읽던 블록 앵커
  original/     # PDF.js 원본 쪽 보기, 왕복(복귀 블록 ID 유지)
  bookmarks/    # 추가·해제·목록·이동 (localStorage)
  settings/     # 5개 설정 + 즉시 적용(CSS 변수/data 속성) + 저장
  i18n/         # ko, en 사전 (UI 문구·상태·오류·aria-label)
  app/          # 화면 전환: 문서 열기 / 한 열 읽기 / 원본 보기
```
- 화면 3개(PRD §8): 문서 열기, 한 열 읽기, 원본 보기. **R2 예외(T25, DEC-155·160)**: 비밀번호가 설정된 배포본에서만 앞에 비밀번호 화면 1개를 둔다. 구간 요청이 `document_not_found`면 들고 있는 파일로 1회 재업로드 후 같은 구간을 1회 재시도한다.
- 테마·글꼴·크기·줄 간격은 `<html>` 속성/CSS 변수로 적용한다. 한 열 본문·캡션에만 적용하고 원본 지면·앱 메뉴 크기는 유지.
- 캡션 크기 = 본문 크기에 비례(D-009), 줄 높이 = 각자 글자 크기 × 배수.
- 원본 왕복: 이동 전 `{blockId, page}` 저장 → 복귀 시 해당 블록으로 스크롤. 구간 상태는 메모리에 유지.
- 읽던 블록 앵커: 설정 변경 시 현재 뷰포트 상단 블록 ID를 기억했다가 재배치 후 같은 블록으로 스크롤.

## 7. 백엔드 구조

```
backend/
  app/main.py        # FastAPI 앱, 라우트 등록(§5 표)
  app/warmup.py      # 변환기 미리 준비, 상태, 서버 준비 기록 (T53)
  app/documents.py   # 저장, 쪽수, 식별자
  app/segments.py    # 구간 규칙, 캐시, 동시 요청 합치기
  app/parser/base.py # ParserAdapter 인터페이스
  app/parser/docling_adapter.py
  app/parser/pymupdf_adapter.py   # 대안(S1 실패 시에만 구현)
  app/convert_log.py # JSONL 기록
  tests/
```
- **변환기 준비(T53, DEC-050·383)**: 서버 기동 때 미리 데우지 않는다. 인증된 클라이언트의 `POST /api/warmup`이나 첫 구간 요청이 변환기를 만들며, 두 경로는 같은 인스턴스와 락을 쓴다.
- 저장 위치: OS 임시 폴더 아래 세션 폴더. **R2(T25, DEC-147·156)**: 문서별 마지막 접근 후 `FLOWREADER_RETENTION_SECONDS`(기본 1800초=30분) 동안 쓰지 않으면 원본·그림·로그·캐시를 지운다(`FLOWREADER_SWEEP_SECONDS` 간격 청소, 변환 중인 문서는 지우지 않음). 서버가 잠들거나 종료될 때도 지운다. 지운 문서 ID의 API는 `404 document_not_found`. 업로드 상한은 30 MiB(DEC-104) 그대로. 기기 사본 7일은 R2-002(브라우저 저장, T26)에서 다룬다.

## 8. 개발·실행 환경 (확인된 값)

- Python 3.11.9, Node v26.14.0, npm 11.21.3 (이 PC 확인). Docling 2.157.0은 `backend/.venv`에 설치됨(T02). PyMuPDF는 쓰지 않음(D-002 보류). Playwright 브라우저 바이너리와 프런트엔드 의존성은 **미구축**(T03). 현재 상태는 `scripts/init_check.py`로 재점검한다.
- 실행 명령은 `docs/HARNESS.md` §8에 둔다(DEC-255).
