// M: 가짜 api + 가짜 타이머로 T53 서버 미리 준비의 호출 시점·재시도·조회·상태 속성을 확인한다(DEC-384·390).
// 인수 증거 아님 — 실제 서버·브라우저는 e2e/test_t53_warmup.py(R)가 판정한다.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { StrictMode } from "react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { ServerWarmState, SessionInfo } from "../api/types";
import { DOC, segmentFixture } from "../fixtures";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";

const PW = "correct-horse"; // 가짜 api 안에서만 쓰는 테스트 값
let online = true;
let visibility: DocumentVisibilityState = "visible";
const liveTexts: string[] = [];

beforeEach(() => {
  vi.useFakeTimers();
  localStorage.clear();
  online = true;
  visibility = "visible";
  liveTexts.length = 0;
  vi.spyOn(navigator, "onLine", "get").mockImplementation(() => online);
  vi.spyOn(document, "visibilityState", "get").mockImplementation(() => visibility);
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = () => {};
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.useRealTimers();
});

type Step = string | SessionInfo | ServerWarmState;
const OPEN: SessionInfo = { authRequired: false, authenticated: true };
const LOCKED: SessionInfo = { authRequired: true, authenticated: false };

/** 응답 목록을 앞에서부터 하나씩 쓴다(마지막 값은 반복). "!코드"는 그 코드의 ApiError. */
function fakeApi(o: { session?: Step[]; post?: Step[]; get?: Step[] } = {}) {
  const calls: string[] = [];
  const at: Record<string, number[]> = { session: [], post: [], get: [] };
  const take = (list: Step[]) => {
    const v = list.length > 1 ? list.shift()! : list[0];
    if (typeof v === "string" && v.startsWith("!")) throw new ApiError(v.slice(1));
    return v;
  };
  const q = { session: [...(o.session ?? [OPEN])], post: [...(o.post ?? ["ready"])], get: [...(o.get ?? ["ready"])] };
  const hit = (k: "session" | "post" | "get") => {
    calls.push(k);
    at[k].push(Date.now());
    return take(q[k]);
  };
  const api: Api = {
    uploadDocument: async () => (calls.push("upload"), DOC),
    requestSegment: async () => (calls.push("segment"), segmentFixture()),
    getSession: async () => hit("session") as SessionInfo,
    login: async (p) => {
      calls.push("login");
      if (p !== PW) throw new ApiError("auth_failed");
    },
    startWarmup: async () => ({ state: hit("post") as ServerWarmState, elapsedMs: null }),
    getWarmup: async () => ({ state: hit("get") as ServerWarmState, elapsedMs: null }),
  };
  return { api, calls, at, count: (k: string) => calls.filter((c) => c === k).length, gaps: (k: string) => at[k].slice(1).map((t, i) => t - at[k][i]) };
}

async function renderApp(api: Api, strict = false) {
  const app = (
    <SettingsProvider>
      <AppShell api={api} />
    </SettingsProvider>
  );
  render(strict ? <StrictMode>{app}</StrictMode> : app);
  new MutationObserver(() => liveTexts.push(live())).observe(screen.getByTestId("live-region"), { childList: true, characterData: true, subtree: true });
  await tick(0);
}
const tick = (ms: number) => act(async () => void (await vi.advanceTimersByTimeAsync(ms)));
const live = () => screen.getByTestId("live-region").textContent ?? "";
const warm = () => screen.getByTestId("app-root").dataset.warmState;
const errors = () => document.querySelectorAll('[data-testid$="-error"], [role="alert"]').length;
const pick = async () => {
  await act(async () => void fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "sample.pdf", { type: "application/pdf" })] } }));
  await tick(0);
};
const submit = async (value: string) => {
  fireEvent.change(screen.getByTestId("auth-password"), { target: { value } });
  await act(async () => void fireEvent.click(screen.getByTestId("auth-submit")));
  await tick(0);
};
const show = async (v: DocumentVisibilityState) => {
  visibility = v;
  await act(async () => void document.dispatchEvent(new Event("visibilitychange")));
};

test("q_r3_warm_1 mock: no password -> exactly one POST right after the session check, before any document request", async () => {
  const f = fakeApi();
  await renderApp(f.api);
  expect(f.calls).toEqual(["session", "post"]);
  expect(warm()).toBe("ready");
});

test("q_r3_warm_1 mock: StrictMode double effects still send one POST", async () => {
  const f = fakeApi();
  await renderApp(f.api, true);
  expect(f.count("post")).toBe(1);
});

test("q_r3_warm_1 mock: password -> no POST before login or after a wrong password, one right after a successful login", async () => {
  const f = fakeApi({ session: [LOCKED] });
  await renderApp(f.api);
  await submit("wrong");
  await tick(60_000);
  expect(f.count("post")).toBe(0);
  expect(warm()).toBe("idle");
  await submit(PW);
  await tick(60_000);
  expect(f.count("post")).toBe(1);
  expect(warm()).toBe("ready");
});

test("q_r3_warm_1 mock: coming back to the screen, going online and opening a document never call again", async () => {
  const f = fakeApi();
  await renderApp(f.api);
  await show("hidden");
  await show("visible");
  await act(async () => {
    for (const n of ["online", "focus", "pageshow"]) window.dispatchEvent(new Event(n));
  });
  await pick();
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  await tick(120_000);
  expect(f.count("post")).toBe(1);
  expect(f.count("get")).toBe(0);
});

test("q_r3_warm_1 mock: offline -> no attempt, state offline, and no call when the connection comes back", async () => {
  online = false;
  const f = fakeApi({ session: ["!network", OPEN] });
  await renderApp(f.api);
  expect(warm()).toBe("offline");
  online = true;
  await act(async () => void window.dispatchEvent(new Event("online")));
  await tick(120_000);
  expect(f.calls).toEqual(["session"]); // 세션 확인도 다시 시도하지 않는다
  expect(errors()).toBe(0);
});

test("q_r3_warm_1 mock: offline while the session still answers (local server) -> no POST", async () => {
  online = false;
  const f = fakeApi();
  await renderApp(f.api);
  expect(f.calls).toEqual(["session"]);
  expect(warm()).toBe("offline");
});

test.each([1, 2, 3, 4, 5])("q_r3_warm_1 mock: %i transient failures on both calls are retried at 1/2/4/8/16 s without any error text", async (n) => {
  const codes = ["!http_502", "!http_503", "!http_504", "!network", "!http_502"].slice(0, n);
  const f = fakeApi({ session: [...codes, OPEN], post: [...codes, "ready"] });
  await renderApp(f.api);
  await tick(62_000);
  const want = [1000, 2000, 4000, 8000, 16000].slice(0, n);
  expect(f.gaps("session")).toEqual(want);
  expect(f.gaps("post")).toEqual(want);
  expect(warm()).toBe("ready");
  expect(errors()).toBe(0);
  expect(liveTexts).toEqual([]);
});

test("q_r3_warm_1 mock: session check that keeps failing stops after 5 retries, sends no POST, and opening a file still works", async () => {
  const f = fakeApi({ session: ["!http_502"] });
  await renderApp(f.api);
  await tick(300_000);
  expect(f.calls).toEqual(Array(6).fill("session"));
  expect(warm()).toBe("idle");
  expect(errors()).toBe(0);
  expect(liveTexts).toEqual([]);
  expect(screen.queryByTestId("screen-auth")).toBeNull();
  await pick();
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  expect(errors()).toBe(0);
});

test("q_r3_warm_1 mock: warmup that keeps failing ends as failed with no error shown; opening a file does not wait for it", async () => {
  const f = fakeApi({ post: ["!http_503"] });
  await renderApp(f.api);
  await pick(); // 재시도하는 동안 파일을 고른다
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  expect(f.count("post")).toBe(1);
  await tick(300_000);
  expect(f.count("post")).toBe(6);
  expect(warm()).toBe("failed");
  expect(errors()).toBe(0);
});

test.each(["!http_500", "!http_404", "!not_found"])("q_r3_warm_1 mock: %s is not transient -> no retry, no error shown", async (code) => {
  const f = fakeApi({ post: [code] });
  await renderApp(f.api);
  await tick(60_000);
  expect(f.count("post")).toBe(1);
  expect(warm()).toBe("failed");
  expect(errors()).toBe(0);
});

test("q_r3_warm_1 mock: warming -> GET every 2 s until ready, one failed poll does not stop it", async () => {
  const f = fakeApi({ post: ["warming"], get: ["warming", "!http_502", "warming", "ready"] });
  await renderApp(f.api);
  expect(warm()).toBe("warming");
  await tick(60_000);
  expect(f.gaps("get")).toEqual([2000, 2000, 2000]);
  expect(f.at.get[0] - f.at.post[0]).toBe(2000);
  expect(warm()).toBe("ready");
  expect(f.count("post")).toBe(1);
  expect(liveTexts).toEqual([]);
});

test("q_r3_warm_1 mock: polling stops at failed and never goes past 90 s", async () => {
  const f = fakeApi({ post: ["warming"], get: ["failed"] });
  await renderApp(f.api);
  await tick(60_000);
  expect(f.count("get")).toBe(1);
  expect(warm()).toBe("failed");
  expect(errors()).toBe(0);
  cleanup();
  const g = fakeApi({ post: ["warming"], get: ["warming"] });
  await renderApp(g.api);
  await tick(300_000);
  expect(g.count("get")).toBe(45);
  expect(g.at.get[44] - g.at.post[0]).toBe(90_000);
});

test("q_r3_warm_1 mock: hiding the screen stops polling and coming back does not restart it", async () => {
  const f = fakeApi({ post: ["warming"], get: ["warming"] });
  await renderApp(f.api);
  await tick(4000);
  expect(f.count("get")).toBe(2);
  await show("hidden");
  await show("visible"); // 다음 조회 전에 돌아와도 멈춘 채다
  await tick(60_000);
  expect(f.count("get")).toBe(2);
  expect(f.count("post")).toBe(1);
});

test("q_r3_warm_1 mock: 401 from warmup shows the password screen with auth.required, not an error; login calls once more", async () => {
  const f = fakeApi({ post: ["!auth_required", "ready"] });
  await renderApp(f.api);
  await tick(60_000);
  expect(f.count("post")).toBe(1); // 401은 다시 시도하지 않는다
  expect(screen.getByTestId("screen-auth")).toBeTruthy();
  expect(errors()).toBe(0);
  expect(liveTexts).toEqual(["이 FlowReader를 쓰려면 공유 비밀번호를 입력해야 합니다."]);
  await submit(PW);
  expect(f.count("post")).toBe(2);
  expect(warm()).toBe("ready");
});

test("q_r3_warm_1 mock: disabled -> no more calls in this page, even after a later login", async () => {
  const f = fakeApi({ post: ["disabled"] });
  await renderApp(f.api);
  expect(warm()).toBe("disabled");
  f.api.requestSegment = async () => Promise.reject(new ApiError("auth_required")); // 쿠키 만료 뒤 다시 로그인
  await pick();
  await submit(PW);
  await tick(60_000);
  expect(f.count("login")).toBe(1);
  expect(f.count("post")).toBe(1);
  expect(f.count("get")).toBe(0);
});

test("q_r3_warm_1 mock: a 401 during session retries keeps the password screen, and login drops the leftover session check", async () => {
  const f = fakeApi({ session: ["!http_502"] });
  f.api.requestSegment = async () => Promise.reject(new ApiError("auth_required"));
  await renderApp(f.api);
  await pick();
  expect(screen.getByTestId("screen-auth")).toBeTruthy();
  await tick(60_000); // 세션 재시도가 모두 실패해도 비밀번호 화면은 그대로
  expect(screen.getByTestId("screen-auth")).toBeTruthy();
  cleanup();

  const g = fakeApi({ session: ["!http_502", LOCKED] });
  g.api.requestSegment = async () => Promise.reject(new ApiError("auth_required"));
  await renderApp(g.api);
  await pick();
  await submit(PW); // 첫 재시도(1초) 전에 로그인
  await tick(60_000);
  expect(g.count("session")).toBe(1);
  expect(g.count("post")).toBe(1);
  expect(screen.queryByTestId("screen-auth")).toBeNull();
});
