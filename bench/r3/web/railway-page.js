// T38 Railway 북마클릿 만들기·결과 붙여넣기 화면(벤치 전용, DEC-368·369). railway.html이 불러온다.
// - 운영 주소는 입력 칸에서만 읽어 `javascript:` 문자열을 만든다. 저장소(localStorage 등)·요청·기록에 넣지 않는다.
// - 붙여넣은 북마클릿 결과는 railway-import.js(railway_measure.records_from_import와 같은 변환)로 기록을 만들고,
//   서버 허용 표(`GET /api/results/schema`)로 모두 검사한 뒤 같은 출처 `POST /api/results`로 하나씩 보낸다.
//   하나라도 허용 밖이면 아무것도 보내지 않는다. 보내다 실패하면 남은 기록만 다시 보낼 수 있다(이미 보낸 것은 다시 안 보냄).

import { bookmarkletUrl, normalizeOrigin } from "./bookmarklet.js";
import * as M from "./measure.js";
import { formFromFields, parseSnippet, recordsFromImport } from "./railway-import.js";

const $ = (id) => document.getElementById(id);
let unsent = []; // 보내다 실패한 뒤 남은 기록(메모리에만)

function say(id, text) {
  const el = $(id);
  if (el) el.textContent = text;
}

// ---------------------------------------------------------------- 북마클릿 만들기
function wireBookmarklet() {
  const f = $("bookmarklet-form");
  f.addEventListener("submit", (ev) => {
    ev.preventDefault();
    const origin = normalizeOrigin(f.elements.origin.value);
    if (!origin) {
      $("bookmarklet-url").value = "";
      say("bookmarklet-status", "주소가 맞지 않습니다: https 주소를 넣으세요(리허설만 http://127.0.0.1 허용).");
      return;
    }
    const url = bookmarkletUrl(origin);
    $("bookmarklet-url").value = url;
    say("bookmarklet-status", `만들었습니다: 출처 ${origin}에서만 동작, ${url.length}자. 복사해 책갈피 주소로 넣으세요.`);
  });
  $("bookmarklet-copy").addEventListener("click", async () => {
    const ta = $("bookmarklet-url");
    if (!ta.value) return;
    try {
      await navigator.clipboard.writeText(ta.value);
    } catch {
      ta.focus();
      ta.select();
      document.execCommand("copy");
    }
    say("bookmarklet-status", "복사했습니다.");
  });
}

// ---------------------------------------------------------------- 결과 붙여넣기
async function serverSpec() {
  const r = await fetch(M.SCHEMA_ENDPOINT, { cache: "no-store" });
  if (!r.ok) throw Object.assign(new Error("schema"), { code: `schema_http_${r.status}` });
  const j = await r.json();
  if (j.schema !== M.SCHEMA_VERSION || !j.fields) throw Object.assign(new Error("schema"), { code: "schema_mismatch" });
  return j.fields;
}

/** 기록을 차례로 보낸다. 실패하면 거기서 멈추고 남은 기록을 돌려준다. */
async function sendRecords(records) {
  for (let i = 0; i < records.length; i++) {
    let resp = null;
    try {
      resp = await fetch(M.RESULTS_ENDPOINT, { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify(records[i]), cache: "no-store" });
    } catch {
      resp = null;
    }
    if (!resp || resp.status !== 201) {
      let code = resp ? `send_http_${resp.status}` : "send_failed";
      try {
        const j = resp ? await resp.json() : null;
        if (j && j.error) code = `${j.error}${j.key ? `:${j.key}` : ""}`;
      } catch { /* 본문 없음 */ }
      return { sent: i, left: records.slice(i), code };
    }
  }
  return { sent: records.length, left: [], code: null };
}

function fieldValues(f) {
  const v = (n) => (f.elements[n] ? f.elements[n].value : "");
  return { env_id: v("env_id"), state: v("state"), rep: v("rep"), run_id: v("run_id"), device: v("device"), os: v("os"),
    browser_version: v("browser_version"), connection: v("connection"), brightness: v("brightness"),
    battery_pct: v("battery_pct"), charging: v("charging"), power_save_off: v("power_save_off"), commit: v("commit"),
    parser_version: v("parser_version"), session_timeout: !!(f.elements.session_timeout && f.elements.session_timeout.checked) };
}

function showResend() {
  const b = $("import-resend");
  b.hidden = unsent.length === 0;
  b.textContent = `남은 기록 다시 보내기(${unsent.length})`;
}

async function submitImport(f) {
  if (unsent.length) {
    say("import-status", `보내지 못한 기록 ${unsent.length}건이 남아 있습니다. 먼저 '남은 기록 다시 보내기'를 누르세요.`);
    return;
  }
  const p = parseSnippet(f.elements.snippet.value);
  if (p.error) {
    say("import-status", `결과 JSON을 읽지 못했습니다(${p.error}). 북마클릿 결과 창의 내용을 그대로 붙여 넣으세요.`);
    return;
  }
  const { form, errors } = formFromFields(fieldValues(f));
  if (errors.length) {
    say("import-status", `회차 값을 확인하세요: ${errors.join(", ")}`);
    return;
  }
  const records = recordsFromImport(p.entries, form);
  if (!records.length) {
    say("import-status", "보낼 기록이 없습니다(first·next 항목 0). 결과 JSON을 확인하세요.");
    return;
  }
  let spec;
  try {
    spec = await serverSpec();
  } catch (e) {
    say("import-status", `수집 서버 허용 표를 받지 못했습니다(${e.code}). 서버·터널을 확인하세요.`);
    return;
  }
  const problems = records.flatMap((r) => M.validateRecord(r, spec).map((x) => `seq ${r.seq}: ${x}`));
  if (problems.length) {
    say("import-status", `허용 밖 값이 있어 보내지 않았습니다(0건 저장): ${problems.slice(0, 3).join("; ")}`);
    return;
  }
  const btn = $("import-send");
  btn.disabled = true;
  try {
    const out = await sendRecords(records);
    unsent = out.left;
    showResend();
    if (out.left.length) {
      say("import-status", `오류: ${out.sent}/${records.length}건 보냄, ${out.left.length}건 남음(${out.code}). `
        + "'남은 기록 다시 보내기'를 누르세요.");
      return;
    }
    const metrics = records.map((r) => `${r.metric}${r.ok ? "" : `(${r.error || "실패"})`}`).join(", ");
    say("import-status", `보냄 ${records.length}건: ${form.state} · rep ${form.rep} · ${form.runId} · ${metrics}`);
    f.elements.snippet.value = "";
    f.elements.session_timeout.checked = false;
    f.elements.rep.value = String(form.rep + 1);
  } finally {
    btn.disabled = false;
  }
}

function wireImport() {
  const f = $("import-form");
  const ua = navigator.userAgent;
  const { os, browser } = M.parseUserAgent(ua);
  const ver = (String(browser).match(/^Safari (\d+(?:\.\d+)?)$/) || [])[1] || "";
  if (!f.elements.run_id.value) {
    f.elements.run_id.value = `rw-${M.randomHex(8, () => crypto.getRandomValues(new Uint32Array(1))[0] / 2 ** 32)}`;
  }
  if (!f.elements.device.value) f.elements.device.value = M.defaultDevice(ua);
  if (!f.elements.os.value && os !== "unknown") f.elements.os.value = os;
  if (!f.elements.browser_version.value) f.elements.browser_version.value = ver;
  f.addEventListener("submit", (ev) => {
    ev.preventDefault();
    submitImport(f).catch((e) => say("import-status", `오류: ${e.message}`));
  });
  $("import-resend").addEventListener("click", async () => {
    const out = await sendRecords(unsent);
    unsent = out.left;
    showResend();
    say("import-status", out.left.length
      ? `다시 보내기: ${out.sent}건 보냄, ${out.left.length}건 남음(${out.code})`
      : `다시 보내기: ${out.sent}건 보냄, 남은 기록 없음`);
  });
}

wireBookmarklet();
wireImport();
