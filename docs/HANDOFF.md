# 인수인계 (세션 이어 하기)

마지막 갱신: 2026-12-25(맥미니), T53 A단계 라운드 3 FAIL(C11 승인 기록 오류만, 코드 FAIL 0). 정본은 `docs/PROGRESS.md`(현재 작업 절·평가 기록). 이 파일은 요약이며 세션을 마칠 때와 작업 상태가 바뀔 때 고친다(HARNESS §7).

- 현재 작업: T53 `in_progress` (브랜치 `feat/t53-warmup`, 라운드 2 FAIL: C8 대기 2.351배 > 1.25, 라운드 3 FAIL: C11 기록만, 누적 FAIL 2)
- 대기: 없음 (T17 `done` 2026-12-14, DEC-257)
- 목표: 3차 재조정 범위([PRD3 §11](product/PRD3.md#rescope)) 구현 — R3-012 미리 깨우기(T53) → R3-013 다음 구간 서버 미리 준비(T54) → R3-003(T40) → R3-004(T42) → R3-007(T44) → DR-08(T55) → G2(T45) → G5(T51), T39는 G1 마감 기록. 기기 내 변환·전송 동의·구간 전송은 보류(T41·T43·T46·T47)

## 마지막으로 한 일
- 2026-12-23(맥미니): PR #46 병합, T53 착수(DEC-383·384·391 승인) → 구현 1 STOPPED_PLANNER(C7 배율 MPS 1.90) → DEC-404(C7은 CPU·스레드 4로 판정, 승인) → 재개(wf_9e237b5a-55a) 구현·통합 확인 완료(전체 e2e 326 통과, Generator 확인) → STOPPED_DEC → 라운드 1(wf_d2607b5f-511) PARTIAL, C8만 남음(C7 1.162배 PASS) → PR #47. DEC-392~403·405~408 확인 대기. 2026-12-24: DEC-385·386·387·389 승인, 디자이너 답변 PR #48 → DR-07(보완 포함, DEC-409)·DR-08(DEC-410) 채택, Planner가 T42·T44 갱신·T55 신규·DEC-411~417(승인).
- 2026-12-23(클라우드 세션): 사용자 결정 — 기기 내 변환 보류·round-03 3차 채택(DEC-376), 미리 준비 기본 켜짐(DEC-377), T38 미수행 수용 `done`(DEC-379), 남은 범위 R3-012·013·003·004·007(DEC-380). PRD3 §11(K42~K47)·SPEC §13.7 추가, Planner가 T39~T51 재정의·T53·T54 신규·DEC-381~389(확인 대기). 코드 변경 0. 구현은 Claude Code task-pipeline으로(사용자).
- 2026-12-18(맥미니): T38 구현 2(wf_8746bf91-208, 북마클릿·회차 절차·집계) → STOPPED_DEC → DEC-370~375 → 라운드 4(wf_297186cb-19e) PARTIAL, FAIL 0.
- 2026-12-18(맥미니): 사용자 결정으로 T38 실측을 iPhone Safari·홈 화면 웹앱(int8·fp32)만으로 줄임 — 15분 회차·여러 날(DEC-362, Railway 깨운 직후 3·준비됨 5), iPhone nomodel·맥·WSL2·웹앱 Railway 미수행(DEC-363·364·365·367), Safari Railway 계측은 북마클릿(DEC-368, 맥 불필요), C7 운영 규칙 DEC-366 승인, 가져오기 DEC-369 승인. Planner가 T38 지시서 갱신 절(G1~G9, C2~C12, 15회차)·PLAN 연결 갱신.
- 2026-12-17(WSL2): T38 라운드 3(평가만, wf_f9cad250-6c4) — C8 PASS, C5 FAIL 원인 해결(집계 몫 PASS, iPhone·맥 전송량 NOT TESTED), 회귀 모두 PASS. workflow CONFLICT는 범위 차이라 PARTIAL로 확정.
- 2026-12-17(WSL2): T38 평가만 재개(wf_e2c15eea-144) → 라운드 2 FAIL: C8 지속 실행 기록 전송량 누락, C5 실패 회차를 K8 충족·미달로 셈. C4는 WSL2 부분 고쳐졌으나 실제 숨김·iPhone·맥 NOT TESTED. 같은 실행에서 재작업 2 → STOPPED_DEC(DEC-359 첫 실전 동작) → DEC-360·361.
- 2026-12-17(WSL2): 하네스 변경 DEC-359 승인 — Generator 응답에 필수 `dec_drafts`, 있으면(또는 응답 무효면) 평가 전 `STOPPED_DEC`, 재개는 `verify_only`·매번 사용자 확인. task-pipeline.js·Generator 정의 2개·HARNESS §6·COMPOUND C-06 수정, 가짜 에이전트 7경로 모의 실행 확인.
- 2026-12-17(WSL2): T38 task-pipeline 구현 1 → 라운드 1 FAIL(C4 지속 실행 5분 미검사, C5 K8 모델 제외, C8 evidencePath 없음, 의사결정 기록) → 메인 세션 DEC-333~348 기록. WSL2 Chrome 기기 경로 일부 실측(int8 first 약 4초). Railway 호출 0. cloudflared `bench/r3/tools/`.
- 2026-12-17(WSL2): `git fetch`로 맥미니 작업(T37·T52 `done`, PR #43·#44) 확인 → 사용자 결정 DEC-331(Railway 계획 승인·깨운 직후 25회 전부)·DEC-332(cloudflared는 WSL2 `bench/r3/tools/`에 직접 받기, 맥 필요 항목 대기) → T38 착수.
- 2026-12-16 밤(맥미니): T52 `done` — 어댑터 캡션 수정 뒤 두 모델 경로 11쪽 76/76·캡션 3/3, T35 캡션 n/n·재현율 99.9~100%, 통과 INT8 1·FP32 2. 남은 미달(영어 순서쌍 93~96%, 그림 좌표 비율 1.0~1.6%, 생성 의심 3)은 엔진·미확정. 라운드 1 FAIL(C9 README 수치, C11 DEC → 324~330) → 재작업 1 → 라운드 2 PASS.
- 2026-12-16 저녁(맥미니): bench/r3 설치(Git 제외), Chrome 하드웨어 WebGPU(apple/metal-3) 확인 → T37 라운드 2 FAIL(C2 비교표 원본 쪽·미지원 누락, 누적 1) → 재작업 1(score.py `_cell_doc_extra`, DEC-319) → 라운드 3 CONFLICT(static 담당 밖 표기) → 전체 PASS → `done`. C5 하드웨어 FP32 17/17 webgpu·약 23초, 모델 경로 품질은 여전히 K1·K2 미달(11쪽 70/76·캡션 0/3). COMPOUND C-20(C-14 정리).
- 2026-12-16(WSL2): T37 승인 뒤 재개 1·2 → 라운드 1 PARTIAL. ORT 1.30.0·pdfjs-dist 6.5.438·Heron 모델(스냅샷 df257987d1fc) 설치. INT8 CPU 11쪽 68/76·캡션 0/3, T35 순서쌍 94~100%(완전 통과 0, 3개 판정 보류), FP32 SwiftShader 11쪽 INT8과 같은 블록(DEC-316). C2·C4·C5 NOT TESTED(맥미니). DEC-297~301·316 승인, 302~315·317·318 확인 대기. 커밋 3c72356.
- 2026-12-16(WSL2): T36 `done` — `bench/r3/`(서버 Docling 기준선·채점·docling.rs-wasm 2.100.1 벤치 페이지). WASM 모델 없는 경로 11쪽 1/76·그림 0/3(제목·그림 없음), 서버 en-a 94.8%. DEC-285·290 승인, DEC-286~289·291~296 확인 대기. RULES §3 동률 규칙 수정(DEC-290).

## 바로 다음 할 일
1. T53 C8 미달 대응(DEC-404, 사용자 결정 2026-12-25): 기준은 그대로 두고 A단계(원인 측정 기능·`.pyc`, 구현 완료 wf_6c0e11e8-39e, 라운드 3에서 제품 코드 FAIL 0, DEC-425~429 명시 승인과 C11 재평가 대기) → 미리보기 `diag-a` 3회 → 판별 뒤 B단계 또는 중단 보고 → C8 재측정. DEC-418~424 승인(호출 상한 16·20·20), 진단 메모 `docs/evidence/T53/diag/`. 라운드 2 실측 10회 완료(깨우기·업로드·변환 각 10/12): 준비가 앱을 연 뒤 중앙값 31.7초에 끝나고, 준비 뒤 첫 변환도 느리다. 합성 쪽 변환만으로는 부족할 것으로 계산됨. 세부는 PROGRESS "T53 · 라운드 2". 측정 후 Railway 사용량도 받는다(측정 전 $0.16). 원자료 `docs/evidence/T53/deployed/`는 맥미니에만 있다.
2. T53 `done` 뒤 T54(task-pipeline, 사용자 실행 동의 필요. DEC-385·386 승인됨, 병합과 같은 갱신에서 CLAUDE.md·HARNESS §10·SPEC 변환 규칙 문장 변경, DEC-377). DR-07·DR-08 승인됨(DEC-409·410), DEC-411~417도 승인됨(T42·T44·T55에 적용). 각 작업 착수 때 QUALITY 문장·ARCHITECTURE 절 갱신은 지시서 "착수 조건" 참고.
3. 새 기기·세션은 먼저 `git fetch`로 원격과 비교한 뒤 이 파일을 믿는다.

## 열린 PR·브랜치
- `feat/t53-warmup`(T53, PR #47 열림, C8 측정용으로 유지, 병합은 C8 PASS와 사용자 승인 뒤). PR #46까지 병합됨(main 6bfc5ac). `docs/t38-prep`은 main에 포함됨.

## 사용자에게 받을 것
- T18분 DEC-258·259·261·262, DEC-235(T33 헤더 값), DEC-226~230, 확인 대기 DEC 목록(DECISION.md 부록 B: T25분 DEC-164~176, T22분 DEC-178~184, T23분 DEC-188~192, T24분 DEC-193~196, T29분 DEC-198~200)

## 이 기기에만 있던 것 (새 기기에서 다시 준비)
- `~/.flowreader_pw`(배포본 확인용 비밀번호 파일, 권한 600, 이 Mac에 2026-12-13 생성): 새 기기에서는 별도 터미널에서 bash `read -s -p "password: " P && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` / zsh `read -s "P?password: " && (umask 077; printf %s "$P" > ~/.flowreader_pw) && unset P` (Claude Code `!` 실행은 입력을 받지 못함)
- 시스템 Google Chrome(e2e·C4용), `backend/.venv`(Docling), `frontend/node_modules`(`npm --prefix frontend ci`)
- `docs/evidence/`(Git 제외 증거, T18 라운드 1은 맥미니, K11은 WSL2에 있음). T15 `before-height.json`은 `docs/tasks/T15.md:115` 기록값으로 복구 가능(C-13)
- WSL2·맥미니 둘 다: `bench/r3/node_modules`·`web/vendor`·`models/`(Git 제외). `docs/evidence/T35~T36`·T37 라운드 1은 WSL2, T37 라운드 2·3·T52·`diag-captions`는 맥미니. 다른 기기는 위 1의 준비 명령으로 다시 만든다.
- Linux·macOS에서 e2e 뒤 vite가 5173에 남을 수 있음 → `ss -ltnp | grep 5173` / `lsof -iTCP:5173 -sTCP:LISTEN`
