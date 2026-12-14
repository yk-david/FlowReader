"""scripts/build_taskmap.py 테스트 (T21 C-2). 입력은 임시 폴더의 사본·합성 문서만 쓰고 실제 docs/는 바꾸지 않는다.

실행: backend/.venv/bin/python -m pytest scripts/test_build_taskmap.py -q
"""
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "build_taskmap.py"
_spec = importlib.util.spec_from_file_location("build_taskmap_under_test", SCRIPT)
btm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(btm)

PROGRESS = """# PROGRESS

## 현재 작업 (WIP)
T03

## 작업 상태

| ID | 작업 | 상태 | 연결 검증 | 비고 |
|---|---|---|---|---|
| T00 | 계획 문서 | done | – | 문서만 |
| T01 | 샘플 | done | Q-FR001-1, Q-FR002-1 | 범위 없음 |
| T02 | 열기 | done | Q-FR001-1/3, Q-FR003-2 | 목록 |
| T02a | 후속 | done | – | 토큰 없음 |
| T03 | 구간 | in_progress | Q-FR003-1~4 | 범위 |
| T04 | 설정 | todo | Q-UI003~005 | 숫자 붙은 범위 |

| T05 | 대기 | blocked (사람 확인) | Q-UI-SELBM-1 (+Q-FR004-1~3, Q-NF-A11Y-1 회귀) | 빈 줄 뒤 행 |
| T06 | 회귀 | todo | Q-NF-A11Y-1, Q-UI-CACHE-1, Q-FR003-1~4(회귀) | 괄호 붙음 |
| T07 | 운영 | todo | 작업 지시서의 역할·위임 검증 | 문장 |
| T08 | 통합 | todo | 전체 | 전체 |

## Must 요구사항 상태

| T99 | 표 밖 행은 무시 | done | Q-XX-1 | |
"""

PLAN = """# PLAN

## 1. 선행 조건

### T98 · 이 절의 작업은 무시

## 2. 작업 순서

### T01 · 샘플 — 완료
- 요약: 샘플을 만든다 </script><!-- 주석
- 연결: Q-FR001-1
- 지시서: [docs/tasks/T01.md](tasks/T01.md)

### T02 · 열기
- 요약: 열기 API
- 연결: Q-FR001-1/3
- 지시서: [docs/tasks/T02.md](tasks/T02.md)

### T02a · 후속
- 요약: 후속

### T03 · 구간
- 요약: 구간 변환
- 선행: T01, T02

### T04 · 설정
- 선행: 없음 (독립)

### T05 · 대기

### T06 · 회귀
- 선행: T03

### T07 · 운영

### T08 · 통합
- 선행: T05 T07

### 조건부 (작업 아님)
- 요약: 무시

## 3. 추적
### T97 · 무시
"""


def _data_of(html):
    m = re.search(r'<script type="application/json" id="taskmap-data">(.*?)</script>', html, re.S)
    assert m, "taskmap-data 블록 없음"
    return json.loads(m.group(1))


def _run(tmp, *extra, plan=PLAN, progress=PROGRESS):
    (tmp / "PLAN.md").write_text(plan, encoding="utf-8")
    (tmp / "PROGRESS.md").write_text(progress, encoding="utf-8")
    cmd = [sys.executable, str(SCRIPT), "--plan", str(tmp / "PLAN.md"), "--progress", str(tmp / "PROGRESS.md"),
           "--out", str(tmp / "taskmap.html"), *extra]
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")


@pytest.fixture
def data():
    return btm.build_data(PLAN, PROGRESS)


def _task(data, tid):
    return next(t for t in data["tasks"] if t["id"] == tid)


# ---------------------------------------------------------------- 검증 ID 추출 (연결 검증 칸 형태 전부)
@pytest.mark.parametrize("cell, expected", [
    ("Q-FR001-1, Q-FR002-1", ["Q-FR001-1", "Q-FR002-1"]),                         # 목록
    ("Q-FR001-1/3, Q-FR003-2", ["Q-FR001-1", "Q-FR001-3", "Q-FR003-2"]),         # / 목록 꼬리
    ("Q-FR003-1~4", ["Q-FR003-1", "Q-FR003-2", "Q-FR003-3", "Q-FR003-4"]),       # ~ 범위 꼬리
    ("Q-UI003~005", ["Q-UI003", "Q-UI004", "Q-UI005"]),                           # 숫자 붙은 범위(자릿수 유지)
    ("Q-UI001, Q-UI002", ["Q-UI001", "Q-UI002"]),                                 # 숫자 꼬리 없음
    ("Q-FR001, Q-FR002-2/3", ["Q-FR001", "Q-FR002-2", "Q-FR002-3"]),
    ("Q-UI-SELBM-1 (+Q-FR004-1~3, Q-NF-A11Y-1 회귀)",                             # (+…) 회귀 묶음
     ["Q-FR004-1", "Q-FR004-2", "Q-FR004-3", "Q-NF-A11Y-1", "Q-UI-SELBM-1"]),
    ("Q-NF-A11Y-1, Q-UI-CACHE-1, Q-FR003-1~4(회귀)",                              # (회귀) 붙음
     ["Q-FR003-1", "Q-FR003-2", "Q-FR003-3", "Q-FR003-4", "Q-NF-A11Y-1", "Q-UI-CACHE-1"]),
    ("Q-FR001-2/3/5", ["Q-FR001-2", "Q-FR001-3", "Q-FR001-5"]),
    ("지시서 전용 검사(A·B·C) + Q-NF-HANDOFF-1, Q-NF-HUMAN-WAIT-1 회귀", ["Q-NF-HANDOFF-1", "Q-NF-HUMAN-WAIT-1"]),
    ("전체", []), ("–", []), ("작업 지시서의 역할·위임·workflow·기록 검증", []),       # 토큰 없음
    ("Q-FR003-1~4, Q-FR003-2", ["Q-FR003-1", "Q-FR003-2", "Q-FR003-3", "Q-FR003-4"]),  # 중복 제거
])
def test_c2_expand_verify_ids_all_cell_forms(cell, expected):
    assert btm.expand_verify_ids(cell) == expected


def test_c2_expand_reversed_range_is_error():
    with pytest.raises(btm.TaskmapError):
        btm.expand_verify_ids("Q-FR003-4~1")


def test_c2_real_progress_cells_all_parse():
    """실제 PROGRESS의 모든 연결 검증 칸이 해석되고, 원문의 Q- 접두 토큰이 하나도 버려지지 않는다."""
    rows = btm.parse_progress((ROOT / "docs/PROGRESS.md").read_text(encoding="utf-8"))
    assert rows
    for r in rows:
        ids = btm.expand_verify_ids(r["verify_raw"])
        for base in re.findall(r"Q-[A-Z0-9]+(?:-[A-Z]+[A-Z0-9]*)*", r["verify_raw"]):
            assert any(i.startswith(base) for i in ids), (r["id"], base, ids)


# ---------------------------------------------------------------- 작업·상태·선행
def test_c2_tasks_order_status_and_rows_after_blank_line(data):
    assert [t["id"] for t in data["tasks"]] == ["T00", "T01", "T02", "T02a", "T03", "T04", "T05", "T06", "T07", "T08"]
    st = {t["id"]: t["status"] for t in data["tasks"]}
    assert st["T05"] == "blocked" and st["T03"] == "in_progress" and st["T04"] == "todo"
    assert "T99" not in st and "T98" not in st and "T97" not in st
    t05 = _task(data, "T05")
    assert t05["verify_raw"] == "Q-UI-SELBM-1 (+Q-FR004-1~3, Q-NF-A11Y-1 회귀)" and t05["note"] == "빈 줄 뒤 행"


def test_c2_t00_has_no_plan_section_and_no_deps(data):
    t00 = _task(data, "T00")
    assert t00["deps"] == [] and all(v == "" for v in t00["plan"].values())


def test_c2_plan_fields(data):
    t02 = _task(data, "T02")
    assert t02["plan"] == {"summary": "열기 API", "links": "Q-FR001-1/3", "deps_raw": "",
                           "brief": "[docs/tasks/T02.md](tasks/T02.md)"}
    assert _task(data, "T04")["plan"]["deps_raw"] == "없음 (독립)"


def test_c2_deps_explicit_none_and_order_fallback(data):
    deps = {t["id"]: t["deps"] for t in data["tasks"]}
    assert deps["T01"] == []                                                        # 첫 작업
    assert deps["T02"] == [{"id": "T01", "source": "순서"}]                         # 순서 대체
    assert deps["T02a"] == [{"id": "T02", "source": "순서"}]
    assert deps["T03"] == [{"id": "T01", "source": "명시"}, {"id": "T02", "source": "명시"}]
    assert deps["T04"] == []                                                        # 없음
    assert deps["T05"] == [{"id": "T04", "source": "순서"}]
    assert deps["T06"] == [{"id": "T03", "source": "명시"}]
    assert deps["T08"] == [{"id": "T05", "source": "명시"}, {"id": "T07", "source": "명시"}]


def test_c2_edges_and_verify_ids(data):
    dep_edges = [e for e in data["edges"] if e["kind"] == "선행"]
    ver_edges = [e for e in data["edges"] if e["kind"] == "검증"]
    assert sum(len(t["deps"]) for t in data["tasks"]) == len(dep_edges)
    assert {"from": "T01", "to": "T03", "kind": "선행", "source": "명시"} in dep_edges
    assert all("source" not in e for e in ver_edges)
    assert sum(len(t["verify_ids"]) for t in data["tasks"]) == len(ver_edges)
    assert data["verify_ids"] == sorted({e["to"] for e in ver_edges})
    assert _task(data, "T07")["verify_ids"] == [] and _task(data, "T08")["verify_ids"] == []
    assert _task(data, "T07")["verify_raw"] == "작업 지시서의 역할·위임 검증"
    assert len(data["edges"]) == len(dep_edges) + len(ver_edges)


def test_c2_task_keys_match_contract(data):
    t = data["tasks"][1]
    assert list(t) == ["id", "title", "status", "verify_raw", "verify_ids", "note", "plan", "deps"]
    assert list(t["plan"]) == ["summary", "links", "deps_raw", "brief"]
    assert list(data) == ["tasks", "verify_ids", "edges"]


# ---------------------------------------------------------------- 해석 오류 → 종료 코드 2
def test_c2_unknown_status_exits_2(tmp_path):
    r = _run(tmp_path, progress=PROGRESS.replace("| T04 | 설정 | todo |", "| T04 | 설정 | doing |"))
    assert r.returncode == 2 and "T04" in r.stderr and not (tmp_path / "taskmap.html").exists()


def test_c2_plan_only_task_exits_2(tmp_path):
    r = _run(tmp_path, plan=PLAN.replace("### 조건부", "### T09 · PLAN에만\n\n### 조건부"))
    assert r.returncode == 2 and "T09" in r.stderr


def test_c2_progress_only_task_exits_2(tmp_path):
    r = _run(tmp_path, progress=PROGRESS.replace("| T08 | 통합 |", "| T10 | PROGRESS에만 | todo | – | |\n| T08 | 통합 |"))
    assert r.returncode == 2 and "T10" in r.stderr


def test_c2_unknown_dep_id_exits_2(tmp_path):
    r = _run(tmp_path, plan=PLAN.replace("- 선행: T03", "- 선행: T77"))
    assert r.returncode == 2 and "T77" in r.stderr


def test_c2_unparsable_dep_line_and_cycle_exit_2(tmp_path):
    assert _run(tmp_path, plan=PLAN.replace("- 선행: T03", "- 선행: 앞 작업")).returncode == 2
    cyc = PLAN.replace("### T01 · 샘플 — 완료\n", "### T01 · 샘플 — 완료\n- 선행: T03\n")
    r = _run(tmp_path, plan=cyc)
    assert r.returncode == 2 and "순환" in r.stderr


# ---------------------------------------------------------------- 출력: 결정성·--check·이스케이프·외부 참조
def test_c2_deterministic_output(tmp_path):
    assert _run(tmp_path).returncode == 0
    first = (tmp_path / "taskmap.html").read_bytes()
    assert _run(tmp_path).returncode == 0
    assert (tmp_path / "taskmap.html").read_bytes() == first
    assert btm.build_html(PLAN, PROGRESS).encode("utf-8") == first
    assert b"\r\n" not in first


def test_c2_check_0_when_same_1_when_stale_or_missing(tmp_path):
    r = _run(tmp_path, "--check")
    assert r.returncode == 1 and not (tmp_path / "taskmap.html").exists()           # 없음 → 1, 쓰지 않음
    assert _run(tmp_path).returncode == 0
    assert _run(tmp_path, "--check").returncode == 0                                # 같음 → 0
    before = (tmp_path / "taskmap.html").read_bytes()
    stale = PROGRESS.replace("| T04 | 설정 | todo |", "| T04 | 설정 | done |")
    assert _run(tmp_path, "--check", progress=stale).returncode == 1                # 상태 한 칸 변경 → 1
    assert (tmp_path / "taskmap.html").read_bytes() == before                        # --check는 쓰지 않음
    assert _run(tmp_path, "--check", progress=PROGRESS.replace("| T04 | 설정 | todo |", "| T04 | 설정 | bad |")).returncode == 2


def test_c2_json_escaping(data):
    html = btm.build_html(PLAN, PROGRESS)
    m = re.search(r'<script type="application/json" id="taskmap-data">(.*?)</script>', html, re.S)
    raw = m.group(1)
    assert "</" not in raw and "<!--" not in raw and "<\\/script>" in raw
    assert _data_of(html) == data
    assert _task(_data_of(html), "T01")["plan"]["summary"] == "샘플을 만든다 </script><!-- 주석"


EXTERNAL = [r"https?://", r"""(?:src|href)\s*=\s*["']?//""", r"<link\b", r"@import", r"url\((?!\s*['\"]?data:)", r"fetch\(",
            r"XMLHttpRequest", r"\bimport\(", r"WebSocket", r"EventSource", r"innerHTML", r"outerHTML", r"insertAdjacentHTML",
            r"document\.write"]


@pytest.mark.parametrize("pat", EXTERNAL)
def test_c2_no_external_references(pat):
    html = btm.build_html(PLAN, PROGRESS)
    assert not re.search(pat, html), pat


def test_c2_stdlib_only_imports():
    src = SCRIPT.read_text(encoding="utf-8")
    mods = set(re.findall(r"^(?:import|from) ([A-Za-z_][A-Za-z0-9_]*)", src, re.M))
    mods |= {m for line in re.findall(r"^import (.+)$", src, re.M) for m in re.findall(r"[A-Za-z_]\w*", line)}
    assert mods <= set(sys.stdlib_module_names), mods - set(sys.stdlib_module_names)


def test_c2_real_inputs_build_on_copies(tmp_path):
    """실제 PLAN·PROGRESS 사본으로 생성되고, 작업 집합이 두 문서의 합집합과 같다."""
    shutil.copy(ROOT / "docs/PLAN.md", tmp_path / "PLAN.md")
    shutil.copy(ROOT / "docs/PROGRESS.md", tmp_path / "PROGRESS.md")
    d = btm.build_data((tmp_path / "PLAN.md").read_text(encoding="utf-8"), (tmp_path / "PROGRESS.md").read_text(encoding="utf-8"))
    plan_ids = re.findall(r"^### (T\d{2}[a-z]?) ·", (tmp_path / "PLAN.md").read_text(encoding="utf-8"), re.M)
    assert {t["id"] for t in d["tasks"]} == set(plan_ids) | {"T00"}
    assert d["tasks"][0]["id"] == "T00"


# ---------------------------------------------------------------- T34 (DEC-255): PLAN 목차 표지
def test_t34_old_markers_are_ignored():
    """옛 표지(`- 완료 조건:` `- 내용:` `- 순서:`)가 작업 항목에 남아 있어도 plan 필드·선행·작업 집합에 영향이 없다."""
    old = PLAN.replace("- 연결: Q-FR001-1/3\n", "- 연결: Q-FR001-1/3\n- 내용: 옛 내용\n- 순서: T01 뒤\n- 완료 조건: ① 업로드 성공\n")
    assert old != PLAN
    a, b = btm.build_data(PLAN, PROGRESS), btm.build_data(old, PROGRESS)
    assert a == b
    t02 = _task(b, "T02")
    assert list(t02["plan"]) == ["summary", "links", "deps_raw", "brief"]
    assert "① 업로드 성공" not in json.dumps(b, ensure_ascii=False) and "옛 내용" not in json.dumps(b, ensure_ascii=False)


def test_t34_real_plan_every_task_has_brief(tmp_path):
    """실제 PLAN 사본에서 모든 작업의 plan.brief가 비어 있지 않고 같은 ID의 지시서 경로를 가리킨다(T00 제외)."""
    shutil.copy(ROOT / "docs/PLAN.md", tmp_path / "PLAN.md")
    shutil.copy(ROOT / "docs/PROGRESS.md", tmp_path / "PROGRESS.md")
    d = btm.build_data((tmp_path / "PLAN.md").read_text(encoding="utf-8"), (tmp_path / "PROGRESS.md").read_text(encoding="utf-8"))
    tasks = [t for t in d["tasks"] if t["id"] != "T00"]
    assert tasks
    for t in tasks:
        assert t["plan"]["brief"], t["id"]
        assert f"docs/tasks/{t['id']}.md" in t["plan"]["brief"], (t["id"], t["plan"]["brief"])


def test_t34_detail_panel_rows():
    """상세 패널: 지시서 행이 있고 '순서'·'완료 조건' 행은 없다. 지시서는 글자로만(textContent) 넣는다."""
    html = btm.build_html(PLAN, PROGRESS)
    for label in ("PLAN 요약", "연결(PLAN 원문)", "연결 검증(PROGRESS 원문)", "선행", "선행 줄 원문", "지시서"):
        assert f'row(dl, "{label}"' in html, label
    assert 'row(dl, "순서"' not in html and 'row(dl, "완료 조건"' not in html
    assert "plan.done_when" not in html and "plan.order" not in html and "plan.content" not in html
