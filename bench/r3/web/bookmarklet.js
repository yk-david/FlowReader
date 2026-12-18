// T38 Railway 계측 북마클릿 원본(DEC-368·369, 지시서 G2a). 빌드 없이 읽히는 한 파일이다(벤치 전용, 제품과 무관).
// - 북마클릿 본체는 아래 `t38Bookmarklet` 함수 하나다. 이 함수의 소스 텍스트와 PO가 입력한 운영 출처만으로
//   `javascript:` 주소를 만든다(bookmarkletUrl). 운영 주소는 이 파일·저장소·커밋에 없다(입력 칸으로만 받음, C9).
// - 본체는 바깥 변수·모듈을 쓰지 않고(자기 완결), 외부 스크립트·자원을 불러오지 않으며 스스로 네트워크 요청을 하지
//   않는다. 운영 앱이 부르는 fetch를 감싸 `/segments` 응답의 쪽 범위·cacheHit만 읽는다.
// - 시작·끝 사건과 수집 항목은 MEASURE.md §5.3 스니펫과 같다(Node 테스트 ③이 두 코드를 같은 가짜 화면에서 대조한다):
//   first = 파일 입력 change → 1–5쪽 문단 높이 > 0 rAF, next = '다음 구간' click → 6–10쪽,
//   {kind:"seg", start, end, cacheHit}, 두 번째 누르기에서 {kind:"bytes", total}(계측 뒤 받은 자원 transferSize 합).
// - 두 번 누르기(DEC-369): 처음 = 계측 걸기(확인 표시는 0.8초 뒤 사라짐), 다시 = 전송량 계산 + 결과 JSON·복사 창.
//   결과는 화면 표시·복사뿐이다(자동 전송 없음).

/**
 * 북마클릿 본체. ORIGIN = 운영 앱 출처(예: "https://<운영 주소>", 문자열로 박힌다).
 * 첫 줄에서 출처가 다르면 아무것도 읽거나 바꾸지 않고 끝난다(리스너·전역·DOM·네트워크 0, DEC-368 (2)).
 * 주의: `javascript:` 주소로 옮겨지므로 바깥 이름을 참조하지 않는다. 주소 길이를 줄이려고 본체 안에는 주석을 두지 않는다.
 * 두 번째 누르기 = `__t38bytes()`로 회차 전송량(계측을 건 뒤 받은 자원의 transferSize 합, 없으면 encodedBodySize)을 더하고
 * 결과 창(JSON + 복사·닫기)을 띄움. 처음 누르기 = MEASURE §5.3 스니펫과 같은 사건·항목으로 계측 걸기.
 */
export function t38Bookmarklet(ORIGIN) {
  if (location.origin !== ORIGIN) return;
  var w = window;
  var d = document;
  var BOX = "t38-bookmarklet-box";
  var old = d.getElementById(BOX);
  if (old) old.remove();
  var R = w.__t38;
  if (Array.isArray(R) && typeof w.__t38bytes === "function") {
    w.__t38bytes();
    var text = JSON.stringify(R);
    var box = d.createElement("div");
    box.id = BOX;
    box.setAttribute("role", "dialog");
    box.style.cssText = "position:fixed;left:8px;right:8px;top:8px;z-index:2147483647;background:#fff;color:#000;"
      + "border:2px solid #000;padding:8px;font:16px/1.4 system-ui,sans-serif";
    var ta = d.createElement("textarea");
    ta.readOnly = true;
    ta.value = text;
    ta.style.cssText = "display:block;width:100%;box-sizing:border-box;height:40vh;font:16px/1.3 monospace";
    var copy = d.createElement("button");
    copy.type = "button";
    copy.textContent = "복사";
    copy.style.cssText = "font-size:16px;margin:8px 8px 0 0;padding:8px 16px";
    copy.onclick = function () {
      var done = function () { copy.textContent = "복사됨"; };
      var fallback = function () { ta.focus(); ta.select(); d.execCommand("copy"); done(); };
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(text).then(done, fallback);
      else fallback();
    };
    var close = d.createElement("button");
    close.type = "button";
    close.textContent = "닫기";
    close.style.cssText = copy.style.cssText;
    close.onclick = function () { box.remove(); };
    box.append(ta, copy, close);
    d.body.append(box);
    return;
  }
  R = w.__t38 = [];
  var shown = function (a, b) {
    return [].slice.call(d.querySelectorAll('[data-testid="reader-body"] [data-block-id][data-kind="paragraph"]'))
      .some(function (e) { return +e.dataset.page >= a && +e.dataset.page <= b && e.getBoundingClientRect().height > 0; });
  };
  var wait = function (metric, a, b, t0) {
    var f = function () {
      if (shown(a, b)) R.push({ metric: metric, start: a, end: b, ms: Math.round((performance.now() - t0) * 10) / 10 });
      else requestAnimationFrame(f);
    };
    requestAnimationFrame(f);
  };
  d.addEventListener("change", function (e) {
    if (e.target && e.target.matches && e.target.matches('[data-testid="file-input"]')) wait("first", 1, 5, performance.now());
  }, true);
  d.addEventListener("click", function (e) {
    if (e.target && e.target.closest && e.target.closest('[data-testid="next-segment"]')) wait("next", 6, 10, performance.now());
  }, true);
  var of = w.fetch;
  w.fetch = async function () {
    var a = arguments;
    var r = await of.apply(w, a);
    if (String(a[0]).endsWith("/segments")) {
      r.clone().json().then(function (j) {
        R.push({ kind: "seg", start: j.startPage, end: j.endPage, cacheHit: j.cacheHit });
      }).catch(function () {});
    }
    return r;
  };
  var t0 = performance.now();
  w.__t38bytes = function () {
    R.push({ kind: "bytes", total: performance.getEntriesByType("resource")
      .filter(function (e) { return e.startTime >= t0; })
      .reduce(function (s, e) { return s + (e.transferSize || e.encodedBodySize || 0); }, 0) });
  };
  var note = d.createElement("div");
  note.id = BOX;
  note.textContent = "t38 계측 시작";
  note.style.cssText = "position:fixed;left:8px;top:8px;z-index:2147483647;background:#000;color:#fff;padding:4px 8px;"
    + "font:16px system-ui,sans-serif;pointer-events:none";
  d.body.append(note);
  setTimeout(function () { note.remove(); }, 800);
}

/**
 * 입력한 운영 주소 → 출처(`https://host[:port]`). https만 받는다. 루프백(127.0.0.1·localhost)은 리허설용으로 http도 받는다
 * (railway_measure.py `--base-url` 규칙과 같다). 경로·검색·조각은 버리고 출처만 쓴다. 맞지 않으면 null.
 */
export function normalizeOrigin(input) {
  let u;
  try {
    u = new URL(String(input ?? "").trim());
  } catch {
    return null;
  }
  const loop = ["127.0.0.1", "localhost", "[::1]"].includes(u.hostname);
  if (u.protocol !== "https:" && !(u.protocol === "http:" && loop)) return null;
  if (u.username || u.password) return null;
  return u.origin;
}

/** 북마클릿 코드(접두사 없음): 본체 함수 소스 + 박힌 출처로 바로 실행, 값은 버린다(void, 페이지를 바꾸지 않음). */
export function bookmarkletCode(origin) {
  const o = normalizeOrigin(origin);
  if (!o) throw Object.assign(new Error("origin must be https (or loopback http)"), { code: "bad_origin" });
  // 줄 앞 들여쓰기만 지운다(본체에 여러 줄 문자열·주석이 없으므로 동작은 같다)
  return `void (${t38Bookmarklet.toString().replace(/\n\s+/g, "\n")})(${JSON.stringify(o)})`;
}

/** iPhone Safari 책갈피 주소로 붙여 넣을 `javascript:` 문자열. 줄바꿈·% 등이 주소에서 깨지지 않게 통째로 인코딩한다. */
export function bookmarkletUrl(origin) {
  return `javascript:${encodeURIComponent(bookmarkletCode(origin))}`;
}

/** `javascript:` 문자열 → 실행될 코드(테스트·정적 검토용). */
export function decodeBookmarklet(url) {
  const s = String(url);
  if (!s.startsWith("javascript:")) throw new Error("not a javascript: url");
  return decodeURIComponent(s.slice("javascript:".length));
}
