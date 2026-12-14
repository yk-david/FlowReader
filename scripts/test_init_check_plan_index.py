"""scripts/init_check.py 의 PLAN 목차 검사(plan_index_problems, T34·DEC-255) 테스트.

입력은 임시 폴더의 합성 PLAN·지시서와 실제 PLAN 사본만 쓰고 실제 docs/는 바꾸지 않는다.
실행: backend/.venv/bin/python -m pytest scripts/test_init_check_plan_index.py -q
"""
import contextlib
import importlib.util
import io
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "init_check.py"


def _load():
    spec = importlib.util.spec_from_file_location("init_check_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        spec.loader.exec_module(mod)
    return mod, buf.getvalue()


ic, IMPORT_OUTPUT = _load()

PLAN = """# PLAN

## 1. 선행 조건

### T98 · 이 절은 작업 목차가 아님
- 완료 조건: §2 밖이라 검사하지 않음

## 2. 작업 순서

머리 설명 문단은 작업 항목이 아니다.

### T01 · 샘플
- 요약: 샘플 PDF와 정답표를 둔다.
- 연결: Q-FR001-1
- 지시서: [docs/tasks/T01.md](tasks/T01.md)

### T02 · 열기
- 요약: 열기 API를 만든다.
- 선행: T01
- 연결: Q-FR001-1/3
- 지시서: [docs/tasks/T02.md](tasks/T02.md)

### 조건부 (작업 아님)
- 내용: 조건부 절은 검사하지 않음

## 3. 추적
- 완료 조건: §3도 검사하지 않음
"""
PROGRESS_IDS = ["T00", "T01", "T02"]


@pytest.fixture
def tasks(tmp_path):
    d = tmp_path / "tasks"
    d.mkdir()
    for t in ("T01", "T02"):
        (d / f"{t}.md").write_text(f"# {t}\n", encoding="utf-8")
    return d


def _probs(tasks, plan=PLAN, ids=PROGRESS_IDS):
    return ic.plan_index_problems(plan, ids, tasks)


def _one(probs, *needles):
    assert len(probs) >= 1, probs
    assert any(all(n in p for n in needles) for p in probs), probs


# ---------------------------------------------------------------- import 부작용 없음
def test_t34_import_does_not_run_main():
    assert IMPORT_OUTPUT == ""
    assert all(v == 0 for v in ic.COUNTS.values()), ic.COUNTS
    assert callable(ic.plan_index_problems) and callable(ic.main)


# ---------------------------------------------------------------- 양성
def test_t34_positive_synthetic_ok(tasks):
    assert _probs(tasks) == []


def test_t34_positive_real_plan_copy_ok(tmp_path):
    """실제 PLAN·PROGRESS·지시서 폴더 사본에서 문제 0 (K6·K7 저장소 OK)."""
    plan = (ROOT / "docs/PLAN.md").read_text(encoding="utf-8")
    shutil.copytree(ROOT / "docs/tasks", tmp_path / "tasks")
    prog = (ROOT / "docs/PROGRESS.md").read_text(encoding="utf-8")
    ids = re.findall(r"^\| (T\d{2}[a-z]?) \| [^|]*\| [a-z_]+(?: \([^)]*\))? \|", prog, re.M)
    assert ids
    assert ic.plan_index_problems(plan, ids, tmp_path / "tasks") == []


# ---------------------------------------------------------------- 음성: FAIL 사유마다 최소 1건
@pytest.mark.parametrize("bad_line", ["- 완료 조건: ① 업로드 성공", "- 내용: 열기 API", "- 순서: T01 뒤", "- 결과: 통과",
                                      "- 실패 기준: 없음", "자유 문장 줄"])
def test_t34_negative_marker_outside_allowed(tasks, bad_line):
    plan = PLAN.replace("- 연결: Q-FR001-1/3\n", f"- 연결: Q-FR001-1/3\n{bad_line}\n")
    _one(_probs(tasks, plan), "T02", "허용 표지")


def test_t34_negative_real_plan_copy_with_done_line_fails(tmp_path):
    """실제 PLAN 사본 한 작업에 `- 완료 조건:` 한 줄을 넣으면 문제가 난다(K6 음성)."""
    plan = (ROOT / "docs/PLAN.md").read_text(encoding="utf-8")
    shutil.copytree(ROOT / "docs/tasks", tmp_path / "tasks")
    bad = plan.replace("- 지시서: [docs/tasks/T05.md](tasks/T05.md)\n",
                       "- 지시서: [docs/tasks/T05.md](tasks/T05.md)\n- 완료 조건: ① 캐시 적중\n", 1)
    assert bad != plan
    _one(ic.plan_index_problems(bad, ["T05"], tmp_path / "tasks"), "T05", "허용 표지")


T02_LINES = {"요약": "- 요약: 열기 API를 만든다.\n", "연결": "- 연결: Q-FR001-1/3\n",
             "지시서": "- 지시서: [docs/tasks/T02.md](tasks/T02.md)\n"}


@pytest.mark.parametrize("marker", ["요약", "연결", "지시서"])
def test_t34_negative_required_marker_missing(tasks, marker):
    plan = PLAN.replace(T02_LINES[marker], "")
    assert plan != PLAN
    _one(_probs(tasks, plan), "T02", f"'- {marker}:'", "0개")


@pytest.mark.parametrize("marker, value", [("요약", "두 번째 요약"), ("연결", "Q-FR001-1"), ("지시서", "[docs/tasks/T02.md](tasks/T02.md)")])
def test_t34_negative_required_marker_twice(tasks, marker, value):
    plan = PLAN.replace("- 선행: T01\n", f"- 선행: T01\n- {marker}: {value}\n")
    _one(_probs(tasks, plan), "T02", f"'- {marker}:'", "2개")


def test_t34_negative_two_deps_lines(tasks):
    plan = PLAN.replace("- 선행: T01\n", "- 선행: T01\n- 선행: 없음\n")
    _one(_probs(tasks, plan), "T02", "'- 선행:'", "2개")


def test_t34_positive_no_deps_line_is_ok(tasks):
    assert _probs(tasks, PLAN.replace("- 선행: T01\n", "")) == []


def test_t34_negative_summary_too_long(tasks):
    ok = PLAN.replace("- 요약: 열기 API를 만든다.", "- 요약: " + "가" * 200)
    assert _probs(tasks, ok) == []                                             # 200자는 허용
    bad = PLAN.replace("- 요약: 열기 API를 만든다.", "- 요약: " + "가" * 201)
    _one(_probs(tasks, bad), "T02", "201자")


@pytest.mark.parametrize("summary", ["① 업로드가 성공한다.", "⑳ 마지막.", "완료 조건을 모두 만족한다."])
def test_t34_negative_summary_forbidden(tasks, summary):
    plan = PLAN.replace("- 요약: 열기 API를 만든다.", f"- 요약: {summary}")
    _one(_probs(tasks, plan), "T02", "요약에 완료 조건")


def test_t34_negative_link_id_differs(tasks):
    plan = PLAN.replace("- 지시서: [docs/tasks/T02.md](tasks/T02.md)", "- 지시서: [docs/tasks/T01.md](tasks/T01.md)")
    _one(_probs(tasks, plan), "T02", "링크 ID", "다름")


def test_t34_negative_link_missing(tasks):
    plan = PLAN.replace("- 지시서: [docs/tasks/T02.md](tasks/T02.md)", "- 지시서: docs/tasks/T02.md")
    _one(_probs(tasks, plan), "T02", "링크가 없음")


def test_t34_negative_linked_file_missing(tasks):
    (tasks / "T02.md").unlink()
    probs = _probs(tasks)
    _one(probs, "T02", "링크 파일", "없음")
    _one(probs, "PROGRESS", "T02")


def test_t34_negative_progress_task_without_brief(tasks):
    """PROGRESS에만 있는 작업(T00 제외)에 지시서가 없으면 문제. T00은 지시서가 없어도 된다."""
    _one(_probs(tasks, ids=PROGRESS_IDS + ["T03"]), "PROGRESS", "T03")
    assert not (tasks / "T00.md").exists() and _probs(tasks) == []


def test_t34_negative_no_section_2(tasks):
    _one(_probs(tasks, PLAN.replace("## 2. 작업 순서", "## 2. 다른 제목")), "작업 순서")


def test_t34_negative_no_task_items(tasks):
    plan = "# PLAN\n\n## 2. 작업 순서\n\n설명만 있음\n\n## 3. 추적\n"
    _one(_probs(tasks, plan, ids=["T00"]), "작업 항목이 없음")


def test_t34_outside_section_2_and_conditional_ignored(tasks):
    """§1·§3·`### 조건부`의 옛 표지는 검사 대상이 아니다."""
    assert "- 완료 조건:" in PLAN and "- 내용:" in PLAN
    assert _probs(tasks) == []


def test_t34_does_not_write_files(tasks):
    before = {p.name: p.read_bytes() for p in tasks.iterdir()}
    _probs(tasks)
    _probs(tasks, PLAN.replace("- 선행: T01\n", "- 선행: T01\n- 완료 조건: x\n"))
    assert {p.name: p.read_bytes() for p in tasks.iterdir()} == before
