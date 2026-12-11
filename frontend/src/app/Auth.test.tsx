// M: 가짜 api로 T25 비밀번호 화면(DEC-155)·401 처리를 확인한다(인수 증거 아님, 인수는 e2e/test_t25_auth_retention.py R).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { menuItem } from "../settings/menuTestUtils";
import { afterEach, beforeEach, expect, test } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { Segment, SessionInfo } from "../api/types";
import { DOC, segmentFixture } from "../fixtures";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = () => {};
});
afterEach(cleanup);

const PW = "correct-horse"; // 가짜 api 안에서만 쓰는 테스트 값(실제 비밀번호 아님)

/** 가짜 서버: 비밀번호가 설정됐는지, 쿠키(=authed)가 있는지. 보호 API는 authed가 아니면 auth_required. */
function fakeServer(opts: { required: boolean; authed?: boolean; sessionFails?: boolean }) {
  const state = { authed: !!opts.authed };
  const calls: string[] = [];
  const guard = () => {
    if (opts.required && !state.authed) throw new ApiError("auth_required");
  };
  const api: Api = {
    uploadDocument: async () => (calls.push("upload"), guard(), DOC),
    requestSegment: async (_id, s, e) => {
      calls.push(`segment ${s}-${e}`);
      guard();
      const seg: Segment = s === 1 ? segmentFixture() : { ...segmentFixture(), startPage: s, endPage: e, blocks: [{ blockId: `d:p${s}:b0`, kind: "paragraph", readingOrder: s, page: s, bbox: [0, 0, 1, 1], text: `본문 ${s}쪽` }], noTextPages: [] };
      return seg;
    },
    getSession: async (): Promise<SessionInfo> => {
      calls.push("session");
      if (opts.sessionFails) throw new ApiError("network");
      return { authRequired: opts.required, authenticated: !opts.required || state.authed };
    },
    login: async (password) => {
      calls.push("login");
      if (password !== PW) throw new ApiError("auth_failed");
      if (opts.required) state.authed = true;
    },
  };
  return { api, calls, state };
}

async function renderApp(api: Api) {
  render(
    <SettingsProvider>
      <AppShell api={api} />
    </SettingsProvider>,
  );
  await act(async () => {}); // GET /api/session 결과 반영
}
const live = () => screen.getByTestId("live-region").textContent;
const pick = async () =>
  act(async () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "sample.pdf", { type: "application/pdf" })] } }));
const typeAndSubmit = async (value: string) => {
  fireEvent.change(screen.getByTestId("auth-password"), { target: { value } });
  await act(async () => fireEvent.click(screen.getByTestId("auth-submit")));
};

test("q_r2_auth_1 mock: password not set -> no password screen, open screen and nav as before", async () => {
  const { api, calls } = fakeServer({ required: false });
  await renderApp(api);
  expect(calls).toEqual(["session"]);
  expect(screen.queryByTestId("screen-auth")).toBeNull();
  expect(screen.getByTestId("screen-open").hidden).toBe(false);
  expect(screen.getByRole("navigation", { name: "화면 이동" })).toBeTruthy();
  expect(screen.getByTestId("open-retention-notice")).toBeTruthy();
});

test("q_r2_auth_1 mock: session check failure keeps today's screens (no password screen)", async () => {
  const { api } = fakeServer({ required: false, sessionFails: true });
  await renderApp(api);
  expect(screen.queryByTestId("screen-auth")).toBeNull();
  expect(screen.getByRole("navigation", { name: "화면 이동" })).toBeTruthy();
});

test("q_r2_auth_1 mock: api without session methods (older fakes) never shows the password screen", async () => {
  const api: Api = { uploadDocument: async () => DOC, requestSegment: async () => segmentFixture() };
  await renderApp(api);
  expect(screen.queryByTestId("screen-auth")).toBeNull();
});

test("q_r2_auth_1 mock: password set -> password screen first with labelled password input, nav hidden, one status region", async () => {
  const { api } = fakeServer({ required: true });
  await renderApp(api);
  const auth = screen.getByTestId("screen-auth");
  expect(auth.querySelector("h2")?.textContent).toBe("비밀번호 입력");
  expect(screen.getByTestId("auth-desc").textContent).toBe("이 FlowReader를 쓰려면 공유 비밀번호를 입력해야 합니다.");
  const input = screen.getByLabelText("비밀번호") as HTMLInputElement;
  expect(input).toBe(screen.getByTestId("auth-password"));
  expect(input.type).toBe("password");
  expect(input.getAttribute("autocomplete")).toBe("current-password");
  expect(screen.getByTestId("auth-submit").textContent).toBe("확인");
  expect(screen.queryByRole("navigation")).toBeNull();
  expect(screen.getByTestId("screen-open").hidden).toBe(true);
  expect(document.querySelectorAll('[role="status"],[aria-live],[role="alert"]').length).toBe(1);
  expect(live()).toBe("이 FlowReader를 쓰려면 공유 비밀번호를 입력해야 합니다.");
});

test("q_r2_auth_1 mock: wrong password shows text (ko/en), right password opens the document screen", async () => {
  const { api, calls } = fakeServer({ required: true });
  await renderApp(api);
  await typeAndSubmit("wrong");
  expect(screen.getByTestId("auth-error").textContent).toBe("비밀번호가 맞지 않습니다. 다시 입력해 주세요.");
  expect(screen.getByTestId("auth-error").dataset.code).toBe("auth_failed");
  expect(live()).toBe("비밀번호가 맞지 않습니다. 다시 입력해 주세요.");
  await act(async () => fireEvent.click(menuItem("English")));
  expect(screen.getByTestId("auth-error").textContent).toBe("The password is incorrect. Please enter it again.");
  expect(screen.getByTestId("screen-auth").querySelector("h2")?.textContent).toBe("Enter password");
  expect(screen.getByLabelText("Password")).toBe(screen.getByTestId("auth-password"));
  await typeAndSubmit(PW);
  expect(screen.queryByTestId("screen-auth")).toBeNull();
  expect(screen.getByTestId("screen-open").hidden).toBe(false);
  expect(screen.getByRole("navigation", { name: "Switch screen" })).toBeTruthy();
  expect(live()).toBe("Open document screen");
  expect(calls.filter((c) => c === "login").length).toBe(2);
  await pick();
  await act(async () => {});
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
});

test("q_r2_auth_1 mock: empty password sends nothing", async () => {
  const { api, calls } = fakeServer({ required: true });
  await renderApp(api);
  await typeAndSubmit("");
  expect(calls).toEqual(["session"]);
  expect(screen.queryByTestId("auth-error")).toBeNull();
});

test("q_r2_auth_1 mock: auth_required on a later request returns to the password screen and keeps the reading state", async () => {
  const { api, state, calls } = fakeServer({ required: true, authed: true });
  await renderApp(api);
  expect(screen.queryByTestId("screen-auth")).toBeNull();
  await pick();
  await act(async () => {});
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  state.authed = false; // 쿠키 삭제·만료
  await act(async () => fireEvent.click(screen.getByTestId("next-segment")));
  expect(screen.getByTestId("screen-auth")).toBeTruthy();
  expect(screen.getByTestId("auth-error").textContent).toBe("비밀번호 확인이 필요합니다. 비밀번호를 입력한 뒤 다시 시도해 주세요.");
  expect(live()).toBe("비밀번호 확인이 필요합니다. 비밀번호를 입력한 뒤 다시 시도해 주세요.");
  expect(screen.queryByTestId("bookmark-selection-bar")).toBeNull();
  await typeAndSubmit(PW);
  expect(screen.queryByTestId("screen-auth")).toBeNull();
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  expect(document.querySelectorAll('[data-block-id="d:p1:b1"]').length).toBe(1); // 읽던 블록 유지(재요청 없음)
  await act(async () => fireEvent.click(screen.getByTestId("segment-retry")));
  expect(document.querySelectorAll('[data-block-id="d:p6:b0"]').length).toBe(1);
  expect(calls.filter((c) => c === "upload").length).toBe(1); // 401은 재업로드 대상이 아니다
});

test("q_r2_auth_1 mock: auth_required during open shows the password screen, then the open error text after login", async () => {
  const { api } = fakeServer({ required: true });
  const slow: Api = { ...api, getSession: () => new Promise<SessionInfo>(() => {}) }; // 확인 전에 파일을 고른 경우
  await renderApp(slow);
  expect(screen.queryByTestId("screen-auth")).toBeNull();
  await pick();
  expect(screen.getByTestId("screen-auth")).toBeTruthy();
  await typeAndSubmit(PW);
  expect(screen.getByTestId("open-error").dataset.code).toBe("auth_required");
});

test("q_r2_auth_1 mock: login network failure shows the network text", async () => {
  const { api } = fakeServer({ required: true });
  const broken: Api = { ...api, login: async () => Promise.reject(new ApiError("network")) };
  await renderApp(broken);
  await typeAndSubmit(PW);
  expect(screen.getByTestId("auth-error").dataset.code).toBe("network");
  expect(screen.getByTestId("screen-auth")).toBeTruthy();
});
