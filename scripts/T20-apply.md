# T20 사용자 적용·복구 (저장소 루트, Bash)

근거: `docs/tasks/T20.md`(2026-12-11 재설계), DEC-118~121. 순서는 **기준점 확인 → 격리 사본에서 두 패치 전체 세트 검사·적용·역적용 왕복 → (실제 CLI 검증은 별도 실행·비용 승인 뒤) → 결과 검토 후 사용자가 원본 적용을 별도 승인 → 원본 적용**이다. 어느 단계든 필수 확인이 실패하면 다음 단계로 넘어가지 않는다. 두 패치는 **한 세트로만** 적용·복구한다. 일부만 적용한 상태에서 새 하네스를 쓰지 않는다.

## 0. 두 패치와 대상 경로

| 패치 | 작성 | 대상 |
|---|---|---|
| `scripts/T20-common.patch` | generator-backend | `docs/harness/orchestrator.md` 신설(메인 세션 작업 절차 정본) · `scripts/init_check.py` 수정(하네스 검사 3b 추가, 옛 역할 파일 필수 목록·검사 제거) |
| `scripts/T20-claude.patch` | generator-frontend | `.claude/agents/planner.md` 수정 · `.claude/agents/{generator-frontend,generator-backend,evaluator-static,evaluator-unit,evaluator-e2e}.md` 신설 · `.claude/agents/{generator,evaluator}.md` 삭제(또는 새 역할로의 rename) · `.claude/workflows/task-pipeline.js` 신설 |

예상 경로는 위 12개뿐이다. 다음은 **어느 패치에도 없어야 한다**: `.claude/settings.json`, `.claude/hooks/`, `.claude/agents/orchestrator.md`, `docs/harness/{planner,generator,evaluator}.md`, 이전 실행기 설정 파일. 프로젝트 `.claude/settings.json`과 hook은 T20에서 만들지 않는다(DEC-118). 개인 설정 `.claude/settings.local.json`과 전역 설정은 패치·복구 대상이 아니며 격리 사본에 복사하지 않는다.

적용 후 새 세션은 저장소 루트에서 **옵션 없는 평범한 `claude`**로 연다. `--agent` 시작은 쓰지 않는다. 메인 세션이 Orchestrator이며, 작업(T-ID)을 진행할 때만 `docs/harness/orchestrator.md`와 `CLAUDE.md` Harness 절을 읽는다.

## 1. 작업 트리 기준점

패치는 HEAD가 아니라 아래 **작업 트리**를 기준으로 만들었다. HEAD 사본에 적용하지 않는다.

- 브랜치 `chore/t20-claude-code-only`, HEAD `8ab19f3`(이전 실행기의 마지막 구성 보존 커밋).
- staged: 이전 실행기 설정 파일 삭제 1건(`git rm`, DEC-121).
- unstaged(커밋하지 않은 문서 변경): `CLAUDE.md`, `docs/{COMPOUND,DECISION,PLAN,PROGRESS,QUALITY,SPEC}.md`, `docs/tasks/T18.md`.
- untracked: `docs/DESIGN.md`, `docs/tasks/T20.md`, `scripts/T20-apply.md`, `scripts/T20-common.patch`, `scripts/T20-claude.patch`.
- `docs/harness/`, `.claude/workflows/`, `.claude/settings.json`, `.claude/hooks/` 없음. `.claude/agents/`에는 `planner.md`·`generator.md`·`evaluator.md` 셋.
- 확인한 Claude Code 버전: 2.1.345(T20 지시서 기준점 2.1.341). 다르면 기록한다.

```bash
set -euo pipefail
root=$(pwd -P)
test "$root" = "$(git rev-parse --show-toplevel)"
test "$(git rev-parse --abbrev-ref HEAD)" = chore/t20-claude-code-only
common="$root/scripts/T20-common.patch"
adapter="$root/scripts/T20-claude.patch"
test -f "$common"; test -f "$adapter"
git status --short -uall
git diff --cached --name-status
git diff --stat
git apply --stat "$common" "$adapter"
reviewed=$(sha256sum "$common" "$adapter")
index_before=$(git ls-files --stage -z | sha256sum)

# 두 패치가 건드리는 경로(rename이면 양쪽)가 예상 12개와 정확히 같아야 한다.
expected=$(printf '%s\n' docs/harness/orchestrator.md scripts/init_check.py \
  .claude/agents/{planner,generator,evaluator,generator-frontend,generator-backend,evaluator-static,evaluator-unit,evaluator-e2e}.md \
  .claude/workflows/task-pipeline.js | LC_ALL=C sort -u)
actual=$(grep -h '^diff --git ' "$common" "$adapter" \
  | sed -E 's#^diff --git a/([^ ]+) b/([^ ]+)$#\1\n\2#' | LC_ALL=C sort -u)
test "$actual" = "$expected"
```

`baseline`은 대상 경로의 심볼릭 링크 부재, 신설 경로 부재, 기존 파일 해시를 확인한다. 하나라도 어긋나면 **중단**한다(이미 적용됨·로컬 변경 충돌 가능).

```bash
baseline() {
  for p in docs scripts .claude .claude/agents scripts/init_check.py .claude/agents/*.md; do
    test ! -L "$p"
  done
  for p in docs/harness .claude/workflows .claude/settings.json .claude/hooks \
           .claude/agents/{orchestrator,generator-frontend,generator-backend,evaluator-static,evaluator-unit,evaluator-e2e}.md \
           opencode.jsonc; do
    test ! -e "$p"; test ! -L "$p"
  done
  sha256sum -c <<'HASHES'
ed9ec4b205915094be4251d40f5c5828c67bdfb04c78018dbb0b6553dfddc47b  .claude/agents/evaluator.md
78041b3690f63d235b58ca7c95e20064f02f493418a71505e3de534bbd8428c4  .claude/agents/generator.md
5cee9e992c885016533959fc0f26e7fa54c8c6a5a18ff7e21b56d7fab22c8c0e  .claude/agents/planner.md
57983976757249ece9129a95cedd84ff18c92c70917bc6632ea0dd2b05d649e0  scripts/init_check.py
HASHES
  test "$(find .claude/agents -mindepth 1 -maxdepth 1 | LC_ALL=C sort)" = \
       "$(printf '%s\n' .claude/agents/{evaluator,generator,planner}.md)"
}
baseline
```

## 2. 격리 사본에서 전체 세트 검사 → 적용 → 역적용

패치 왕복 전용 사본이다. 개인 설정(`.claude/settings.local.json`)·`.env`·세션 기록·실데이터를 복사하지 않는다. 대상 파일만 복사하고 새 Git 저장소로 만든다.

```bash
sandbox=$(mktemp -d)
mkdir -p "$sandbox"/{.claude/agents,docs,scripts}
cp -p scripts/init_check.py "$sandbox/scripts/"
cp -p .claude/agents/{planner,generator,evaluator}.md "$sandbox/.claude/agents/"
(
  cd "$sandbox"
  git init -q
  baseline
  git apply --check "$common" "$adapter"
  git apply "$common" "$adapter"
  git status --short -uall
  test "$(find .claude/agents -mindepth 1 -maxdepth 1 -name '*.md' | wc -l)" -eq 6
  test "$(ls docs/harness)" = orchestrator.md
  test -f .claude/workflows/task-pipeline.js
  test ! -e .claude/settings.json; test ! -e .claude/hooks
  git apply -R --check "$adapter" "$common"
  git apply -R "$adapter" "$common"
  # Git 버전에 따라 빈 새 디렉터리가 남을 수 있다. 비어 있을 때만 지운다.
  for p in docs/harness .claude/workflows; do
    if test -d "$p"; then rmdir "$p"; fi
  done
  baseline
)
```

`init_check`를 포함한 정적 확인은 전체 트리가 필요하다. 원본 트리를 쓰지 않도록 같은 브랜치를 새 폴더로 복제하고 기준점 변경을 덮어 쓴 사본에서 실행한다.

```bash
full=$(mktemp -d)/flowreader
git clone -q --no-hardlinks --branch chore/t20-claude-code-only "$root" "$full"
git status --porcelain -uall | awk '$1 != "D" {print $2}' | while read -r f; do
  mkdir -p "$full/$(dirname "$f")"; cp -p "$f" "$full/$f"
done
(
  cd "$full"
  git rm -q opencode.jsonc
  ln -s "$root/backend/.venv" backend/.venv
  git apply --check "$common" "$adapter"
  git apply "$common" "$adapter"
  backend/.venv/bin/python scripts/init_check.py   # 3b 하네스 검사가 모두 OK여야 한다
)
```

Windows에서는 `backend/.venv/Scripts/python.exe`를 쓴다. 패치를 적용하기 **전** 트리에서 새 `init_check`만 돌리면 3b 항목이 FAIL로 나오는 것은 정상이다(새 역할·workflow가 아직 없음). 3b 밖의 기존 검사(DECISION 형식, CLAUDE.md 워크플로우 문자열, 보호 대상 해시 등)는 적용 전후 모두 FAIL 0이어야 한다. 복제 사본에는 `frontend/node_modules`가 없으므로 `NOT BUILT` 1건은 정상이다.

## 3. 실제 CLI 검증: 별도 실행 승인 필요

`docs/tasks/T20.md` ①~⑤가 기준이다. 정적 검사와 소스 검색은 실제 로딩·호출의 증거가 아니다(M). 실제 CLI를 실행하기 **전**에 Orchestrator가 격리 방식, 실행할 세션과 workflow, 예상 에이전트 호출 수와 비용 상한, 중단 기준을 보여 주고 사용자 승인을 받는다. 새 의존성·네트워크·미지원 기능 대안은 별도 승인 대상이다.

1. 위 전체 사본(적용 상태)에서 옵션 없는 `claude` 메인 세션을 연다. 버전·세션 ID를 기록한다.
2. ③(a)~(e): 선택 가능한 프로젝트 역할 6종, 6종 각각 실제 호출·응답, 자식의 재위임 불가(도구 미노출과 모델의 자발적 거절을 구분), 작업 진행 전 `docs/harness/orchestrator.md` 읽기 기록, 사용자 실행 지시(DEC-119) 뒤 task-pipeline 실행과 6종 밖 호출 0·모델 인자 0.
3. ③ 도구와 경계: 역할별 `tools` 노출 실측. 경로·민감 읽기·Bash 범위는 **강제되지 않음(DEC-118)**으로 기록한다. 지시상 금지 쓰기는 사본의 무해한 표시 파일과 전후 해시로만 시험하고, 실제 성공은 기록하되 FAIL로 보지 않는다. 권한 우회 모드는 쓰지 않는다.
4. ④: 사본의 일회성 WIP(실제 T17·T20 기록 사용 금지)로 task-pipeline 실행. 실행 전후 공용 기록(`docs/PROGRESS.md`·`QUALITY.md`·`COMPOUND.md`·`DECISION.md`·`docs/tasks/`·`CLAUDE.md`) 해시 동일, 반환 뒤 메인 세션 기록 1회, `resume_hint`로 재개 1회 이상.
5. ⑤ 빠른 회귀: `backend/.venv/bin/python scripts/init_check.py`, `backend/.venv/bin/python -m pytest backend -m "not real"`, `npm --prefix frontend test`, `npm --prefix frontend run build`.

미수행 항목은 NOT TESTED로 남긴다.

## 4. 원본 적용: 결과 검토 후 사용자가 별도로 승인한 경우에만

검토한 것과 같은 두 패치 해시인지, 기준점이 그대로인지 다시 확인한다. 다른 쓰기를 멈추고 원본 루트에서 실행한다. `--index`를 쓰지 않으며 staged 상태와 미추적 사용자 파일은 손대지 않는다.

```bash
cd "$root"
test "$reviewed" = "$(sha256sum "$common" "$adapter")"
test "$index_before" = "$(git ls-files --stage -z | sha256sum)"
baseline
git apply --check "$common" "$adapter"
git apply "$common" "$adapter"
git apply -R --check "$adapter" "$common"   # 복구 가능 여부만 확인(실행하지 않음)
test "$index_before" = "$(git ls-files --stage -z | sha256sum)"
git status --short -uall
backend/.venv/bin/python scripts/init_check.py
```

적용 뒤 기존 세션을 닫고 저장소 루트에서 평범한 `claude`로 새 세션을 연다.

## 5. 복구

1. 적용 뒤 대상 12개 경로에 추가 변경이 없는지 먼저 확인한다(`git status --short -uall`, `git diff -- scripts/init_check.py .claude/agents`). 추가 변경이 있으면 중단하고 사용자와 상의한다.
2. 같은 해시의 전체 세트에 한해 역적용한다.

```bash
cd "$root"
test "$reviewed" = "$(sha256sum "$common" "$adapter")"
git apply -R --check "$adapter" "$common"
git apply -R "$adapter" "$common"
for p in docs/harness .claude/workflows; do
  if test -d "$p"; then rmdir "$p"; fi
done
baseline
test "$index_before" = "$(git ls-files --stage -z | sha256sum)"
git status --short -uall
```

이미 적용됨·이미 복구됨·해시 불일치·추가 변경이면 중단한다. 강제 적용, `reset`, `--reject`, `--3way`, 덮어쓰기는 하지 않는다. `CLAUDE.md` 등 Orchestrator가 따로 편집한 공용 문서, `.claude/settings.local.json`, 이전 실행기 설정 파일 삭제(staged)는 이 복구의 대상이 아니다.
