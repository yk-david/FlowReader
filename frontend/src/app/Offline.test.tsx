// M: 가짜 api·저장소·서비스 워커로 T42의 오프라인 시작(DEC-279·389), 변환 불가 안내(DEC-414·416), 준비 취소(DEC-411)를 확인한다.
// 인수 증거 아님 — 실제 서비스 워커·서버·저장소는 e2e/test_t42_offline.py(R)가 판정한다.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { Block, DocumentInfo, Segment } from "../api/types";
import { createMemoryStore, type Library } from "../library/store";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";
import { FakeContainer } from "./offlineTestUtils";

const A: DocumentInfo = { documentId: "docA000000000001", fileName: "a.pdf", totalPages: 11, parserVersion: "v1" };
const NO_FILE = "오프라인에서는 새 PDF를 변환할 수 없습니다. 연결이 돌아온 뒤 파일을 다시 선택해 주세요.";
const NO_SEGMENT = "오프라인에서는 미준비 구간을 변환할 수 없습니다. 연결이 돌아온 뒤 다시 눌러 주세요.";
const OFFLINE = "오프라인 상태 · 저장한 구간·그림·원본 보기는 계속 읽을 수 있습니다.";

let online = true;
beforeEach(() => {
  online = true;
  localStorage.clear();
  vi.spyOn(navigator, "onLine", "get").mockImplementation(() => online);
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = () => {};
  URL.createObjectURL = vi.fn(() => "blob:test/x");
  URL.revokeObjectURL = vi.fn();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

const mk = (s: number, e: number): Segment => {
  const blocks: Block[] = [];
  for (let p = s; p <= e; p++) blocks.push({ blockId: `${A.documentId}:p${p}:b0`, kind: "paragraph", readingOrder: p, page: p, bbox: [0, 0, 1, 1], text: `본문 ${p}쪽` });
  return { documentId: A.documentId, startPage: s, endPage: e, status: "done", cacheHit: false, noTextPages: [], blocks };
};

function server(o: { required?: boolean; authed?: boolean } = {}) {
  const st = { calls: [] as string[], down: false, authed: !!o.authed, hold: null as Promise<void> | null };
  const reach = async (name: string) => {
    st.calls.push(name);
    if (!online || st.down) throw new ApiError("network");
  };
  const guarded = async (name: string) => {
    await reach(name);
    if (o.required && !st.authed) throw new ApiError("auth_required");
  };
  const api: Api = {
    uploadDocument: async () => {
      await guarded("upload");
      if (st.hold) await st.hold;
      return A;
    },
    requestSegment: async (_id, s, e) => (await guarded(`${s}-${e}`), mk(s, e)),
    getSession: async () => (await reach("session"), { authRequired: !!o.required, authenticated: !o.required || st.authed }),
    login: async () => {
      await reach("login");
      st.authed = true;
    },
    startWarmup: async () => (await reach("warmup"), { state: "ready", elapsedMs: 1 }),
    prefetchSegment: async (_id, s, e) => (await guarded(`prefetch ${s}-${e}`), { documentId: A.documentId, startPage: s, endPage: e, status: "done" }) as never,
  };
  return { api, st, sent: () => st.calls.filter((c) => !["session", "login", "warmup"].includes(c)) };
}

async function library(starts: number[] = [1, 11]): Promise<Library> {
  const { store } = createMemoryStore();
  await store.putDocument({ ...A, lastOpenedAt: "2027-01-01T00:00:00.000Z", pdf: new Blob(["%PDF"]), size: 4 });
  for (const s of starts) {
    const g = mk(s, Math.min(s + 4, 11));
    await store.putSegment({ documentId: A.documentId, parserVersion: "v1", startPage: g.startPage, endPage: g.endPage, blocks: g.blocks, noTextPages: [], savedAt: "2027-01-01T00:00:00.000Z" }, []);
  }
  return { enabled: true, store, fetchBlob: async () => new Blob(["x"]), parserVersion: async () => (online ? "v1" : null), persist: async () => "denied", now: () => "2027-01-01T01:00:00.000Z" };
}

const settle = async () => {
  for (let i = 0; i < 5; i++) await act(async () => {});
};
/** 가짜 서비스 워커의 MessageChannel 답까지 */
const answered = async () => act(async () => void (await new Promise((r) => setTimeout(r, 20))));
async function mount(api: Api, lib: Library, sw?: FakeContainer) {
  render(
    <SettingsProvider>
      <AppShell api={api} library={lib} serviceWorker={sw?.asContainer} />
    </SettingsProvider>,
  );
  await settle();
}
const connect = async (on: boolean) => {
  online = on;
  await act(async () => void window.dispatchEvent(new Event(on ? "online" : "offline")));
  await settle();
};
const click = async (el: Element | null) => {
  await act(async () => void fireEvent.click(el!));
  await settle();
};
const id = (t: string) => screen.getByTestId(t);
const live = () => id("live-region").textContent;
const notices = () => screen.queryAllByTestId("offline-convert-notice");
const pick = async () => {
  await act(async () => void fireEvent.change(id("file-input"), { target: { files: [new File(["%PDF"], "a.pdf", { type: "application/pdf" })] } }));
  await settle();
};

test("q_r3_offline_2 mock: dec_279 starting offline opens saved documents without a password screen, registers nothing and calls no warmup", async () => {
  online = false;
  const s = server({ required: true });
  const sw = new FakeContainer().prepared();
  await mount(s.api, await library(), sw);
  await answered();
  expect(screen.queryByTestId("screen-auth")).toBeNull();
  expect(id("offline-banner")).toBeTruthy();
  expect(live()).toBe(OFFLINE);
  expect(sw.registered).toEqual([]);
  expect(id("offline-readiness").dataset.state).toBe("ready");
  await click(id("library-open"));
  expect(screen.getByTestId("segment-status").textContent).toBe("1–5쪽 준비 완료, 11쪽 준비 완료");
  expect(s.st.calls).toEqual(["session"]);

  await connect(true); // 연결이 돌아온 것은 인증이 아니다: 등록도, 다시 묻기도 하지 않는다
  expect(screen.queryByTestId("offline-banner")).toBeNull();
  expect(s.st.calls).toEqual(["session"]);
  expect(sw.registered).toEqual([]);
  await click(id("next-segment")); // 서버가 401을 주면 비밀번호 화면
  expect(id("screen-auth")).toBeTruthy();
  expect(sw.registered).toEqual([]);
  fireEvent.change(id("auth-password"), { target: { value: "pw" } });
  await click(id("auth-submit"));
  await answered();
  expect(sw.registered).toHaveLength(1);
});

test("q_r3_offline_2 mock: dec_279 a server that stays unreachable is shown as offline, not as signed in", async () => {
  vi.useFakeTimers();
  const s = server();
  s.st.down = true;
  const sw = new FakeContainer();
  render(
    <SettingsProvider>
      <AppShell api={s.api} library={await library()} serviceWorker={sw.asContainer} />
    </SettingsProvider>,
  );
  await act(async () => void (await vi.advanceTimersByTimeAsync(5000)));
  expect(id("library-open")).toBeTruthy(); // 재시도하는 동안에도 목록은 열려 있다
  expect(screen.queryByTestId("offline-banner")).toBeNull();
  await act(async () => void (await vi.advanceTimersByTimeAsync(40_000)));
  expect(id("offline-banner")).toBeTruthy();
  expect(s.st.calls).toEqual(Array(6).fill("session"));
  expect(sw.registered).toEqual([]);
  s.st.down = false;
  await pick(); // 기기는 온라인이라 하므로 보낸다. 서버가 답하면 접근이 확인된 것이다
  await act(async () => void (await vi.advanceTimersByTimeAsync(100)));
  expect(screen.queryByTestId("offline-banner")).toBeNull();
  expect(sw.registered).toHaveLength(1);
  expect(s.st.calls).not.toContain("warmup");
});

test("q_r3_offline_2 mock: dec_414 the file button stays pressable offline, opens no chooser and explains itself; nothing is sent later", async () => {
  const s = server();
  await mount(s.api, await library());
  const chooser = vi.spyOn(HTMLInputElement.prototype, "click").mockImplementation(() => {});
  await connect(false);
  const button = id("choose-file") as HTMLButtonElement;
  expect(button.disabled).toBe(false);
  await click(button);
  expect(chooser).not.toHaveBeenCalled();
  expect(button.nextElementSibling).toBe(notices()[0]);
  expect(notices()[0].textContent).toBe(NO_FILE);
  expect(live()).toBe(NO_FILE);
  await connect(true);
  expect(notices()).toHaveLength(1);
  expect(s.sent()).toEqual([]);
  await click(button);
  expect(chooser).toHaveBeenCalledTimes(1);
  expect(notices()).toHaveLength(0);

  await connect(false); // 선택 창을 연 사이 끊김
  await pick();
  expect(notices()[0].textContent).toBe(NO_FILE);
  expect(s.sent()).toEqual([]);
  await connect(true);
  expect(s.sent()).toEqual([]);
  await pick();
  expect(s.sent()).toEqual(["upload", "1-5"]);
});

test("q_r3_offline_2 mock: dec_416 unready segments: one notice where it was pressed, the sheet stays, no toast, no resend", async () => {
  const s = server();
  await mount(s.api, await library());
  await click(id("library-open"));
  await connect(false);
  expect(id("toast").textContent).toBe(OFFLINE); // 읽는 중 끊긴 순간은 토스트로도
  await click(id("dock-segments"));
  await click(document.querySelector('[data-testid="segment-chip"][data-start="6"]'));
  expect(id("sheet-segments").contains(notices()[0])).toBe(true);
  expect(live()).toBe(NO_SEGMENT);
  expect(screen.queryByTestId("toast")?.textContent).not.toBe(NO_SEGMENT);
  await click(id("sheet-close"));
  expect(notices()).toHaveLength(0);
  await click(id("segment-gap-load"));
  expect(id("segment-gap").contains(notices()[0])).toBe(true);
  await click(id("next-segment"));
  expect(notices()).toHaveLength(1);
  expect(id("segment-panel").contains(notices()[0])).toBe(true);
  await click(id("reader-back"));
  await click(id("library-open"));
  expect(notices()).toHaveLength(0);
  await click(id("next-segment"));
  await connect(true);
  expect(notices()).toHaveLength(1);
  expect(s.sent()).toEqual([]);
  await click(id("next-segment"));
  expect(notices()).toHaveLength(0);
  expect(s.sent()).toEqual(["6-10"]);
});

test("q_r3_offline_2 mock: ready segments move offline without a request; a document with nothing saved is not opened", async () => {
  const s = server();
  await mount(s.api, await library());
  await connect(false);
  await click(id("library-open"));
  await click(id("dock-segments"));
  await click(document.querySelector('[data-testid="segment-chip"][data-start="11"]'));
  expect(notices()).toHaveLength(0);
  expect(screen.queryByTestId("sheet-segments")).toBeNull();
  expect(screen.queryByTestId("segment-more-error")).toBeNull();
  cleanup();
  await mount(s.api, await library([]));
  await click(id("library-open"));
  expect(id("library-item").contains(notices()[0])).toBe(true);
  expect(id("screen-open")).toBeTruthy();
  expect(s.sent()).toEqual([]);
});

test("q_r3_offline_2 mock: dec_411 a cancelled setup is not restarted by signing in again in the same run", async () => {
  const s = server({ required: true, authed: true });
  const sw = new FakeContainer();
  await mount(s.api, await library(), sw);
  await answered();
  expect(id("offline-readiness").dataset.state).toBe("preparing");
  await click(id("offline-cancel"));
  await act(async () => sw.reg!.drop());
  await answered();
  expect(id("offline-readiness").dataset.state).toBe("notReady");
  expect(live()).toBe("오프라인 읽기 준비 · 준비 안 됨");
  s.st.authed = false;
  await pick();
  expect(id("screen-auth")).toBeTruthy();
  fireEvent.change(id("auth-password"), { target: { value: "pw" } });
  await click(id("auth-submit"));
  await answered();
  expect(sw.registered).toHaveLength(1);
  expect(id("offline-readiness").dataset.state).toBe("notReady");
  await click(id("offline-retry"));
  expect(sw.registered).toHaveLength(2);
});

test("q_r3_offline_2 mock: dec_416 apply now waits while a file is uploading; there is no card before access is confirmed", async () => {
  const s = server({ required: true });
  const sw = new FakeContainer().prepared();
  sw.reg!.find();
  sw.reg!.finish();
  await mount(s.api, await library(), sw);
  await answered();
  expect(screen.queryByTestId("offline-readiness")).toBeNull();
  expect(sw.registered).toEqual([]);
  fireEvent.change(id("auth-password"), { target: { value: "pw" } });
  await click(id("auth-submit"));
  await answered();
  expect(id("offline-readiness").dataset.state).toBe("updateWaiting");
  let release = () => {};
  s.st.hold = new Promise((r) => (release = r));
  await pick();
  expect((id("offline-apply") as HTMLButtonElement).disabled).toBe(true);
  release();
  await settle();
});
