#!/usr/bin/env bash
# FlowReader 시작 점검 (T18, DEC-259). macOS(bash 3.2)·Linux·WSL2 공통, 읽기 전용.
#   ./init.sh --check
# 파일 쓰기·패키지나 모델 설치·네트워크·테스트·서버 기동을 하지 않는다. 실제 검사는 scripts/start_check.py가 한다.
# 종료 코드: 0 FAIL 없음 · 1 FAIL 있음(또는 Python 없음) · 2 사용법 오류(검사 안 함)

usage() {
  echo "사용법: ./init.sh --check"
  echo ""
  echo "  --check   읽기 전용 시작 점검(환경·도구·시스템 Chrome·Docling 캐시·보호 해시·문서·포트·현재 작업)"
  echo "            파일 쓰기·설치·네트워크·테스트·서버 기동은 하지 않는다."
  echo "종료 코드: 0 FAIL 없음 · 1 FAIL 있음 · 2 사용법 오류(검사 안 함)"
}

if [ "$#" -ne 1 ] || [ "$1" != "--check" ]; then
  usage
  exit 2
fi

ROOT=$(cd "$(dirname "$0")" && pwd) || exit 1

# 숨은 쓰기·네트워크 차단 (바이트코드, git index 갱신, npm 로그·업데이트 확인, Hugging Face 접속)
PYTHONDONTWRITEBYTECODE=1
GIT_OPTIONAL_LOCKS=0
NO_UPDATE_NOTIFIER=1
npm_config_update_notifier=false
npm_config_logs_max=0
HF_HUB_OFFLINE=1
export PYTHONDONTWRITEBYTECODE GIT_OPTIONAL_LOCKS NO_UPDATE_NOTIFIER npm_config_update_notifier npm_config_logs_max HF_HUB_OFFLINE

FR_START_UNAME=$(uname -s 2>/dev/null)
FR_START_CLT=na
if [ "$FR_START_UNAME" = "Darwin" ]; then
  # Xcode Command Line Tools가 없으면 /usr/bin/python3·/usr/bin/git 대리 실행 파일이 설치 창을 띄운다 → 부르지 않는다
  if xcode-select -p >/dev/null 2>&1; then
    FR_START_CLT=ok
  else
    FR_START_CLT=missing
  fi
fi
export FR_START_UNAME FR_START_CLT

PY=""
if [ -x "$ROOT/backend/.venv/bin/python" ]; then
  PY="$ROOT/backend/.venv/bin/python"
else
  CAND=$(command -v python3 2>/dev/null)
  if [ -n "$CAND" ]; then
    if [ "$FR_START_CLT" = "missing" ] && [ "$CAND" = "/usr/bin/python3" ]; then
      CAND=""
    fi
  fi
  PY="$CAND"
  if [ -n "$PY" ]; then
    echo "알림: backend/.venv/bin/python이 없어 $PY 로 문서·보호 검사만 한다 (venv 항목은 FAIL)."
  fi
fi

if [ -z "$PY" ]; then
  echo "FAIL: 실행할 Python이 없다 (backend/.venv/bin/python 없음, PATH의 python3 없음 또는 Xcode Command Line Tools 없음)."
  if [ "$FR_START_UNAME" = "Darwin" ]; then
    echo "준비: README '로컬에서 시작하기' 1절 macOS (python3.11 -m venv backend/.venv ...). /usr/bin/python3를 쓰려면 사용자가 xcode-select --install을 직접 실행한다."
  else
    echo "준비: HARNESS §8(DEC-248) uv python install 3.11 → uv venv --python 3.11 backend/.venv → uv pip install --python backend/.venv/bin/python -r backend/requirements-dev.txt"
  fi
  echo "판정: 준비 덜 됨 (FAIL 있음)"
  exit 1
fi

cd "$ROOT" || exit 1
exec "$PY" -B "$ROOT/scripts/start_check.py" --check
