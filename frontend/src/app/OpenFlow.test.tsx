// M: 가짜 api로 열기 흐름·상태 문구·오류 표시를 확인한다(인수 증거 아님, 인수는 e2e R).
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { menuItem } from "../settings/menuTestUtils";
import { afterEach, beforeEach, expect, test } from "vitest";
import { ApiError, type Api } from "../api/client";
import type { DocumentInfo, Segment } from "../api/types";
import { DOC, segmentFixture } from "../fixtures";
import { SettingsProvider } from "../settings/SettingsContext";
import { AppShell } from "./AppShell";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(cleanup);

function deferred<T>() {
  let resolve!: (v: T) => void;
  let reject!: (e: unknown) => void;
  const promise = new Promise<T>((a, b) => ((resolve = a), (reject = b)));
  return { promise, resolve, reject };
}

function setup() {
  const up = deferred<DocumentInfo>();
  const seg = deferred<Segment>();
  const calls: string[] = [];
  const api: Api = {
    uploadDocument: () => (calls.push("upload"), up.promise),
    requestSegment: (_id, s, e) => (calls.push(`segment ${s}-${e}`), seg.promise),
  };
  render(
    <SettingsProvider>
      <AppShell api={api} />
    </SettingsProvider>,
  );
  const pick = () => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [new File(["%PDF"], "sample.pdf", { type: "application/pdf" })] } });
  return { up, seg, calls, pick };
}
const live = () => screen.getByTestId("live-region").textContent;

test("q_fr001_1 mock: upload -> total pages and preparing text -> segment 1-5 -> reader screen with done text", async () => {
  const { up, seg, calls, pick } = setup();
  pick();
  expect(screen.getByTestId("open-status").textContent).toBe("파일을 여는 중");
  expect((screen.getByTestId("choose-file") as HTMLButtonElement).disabled).toBe(true); // 중복 선택 방지
  await act(async () => up.resolve(DOC));
  expect(screen.getByTestId("total-pages").textContent).toBe("총 11쪽");
  expect(screen.getByTestId("open-status").textContent).toBe("1–5쪽 준비 중"); // 색이 아닌 글자
  expect(live()).toBe("1–5쪽 준비 중");
  expect(calls).toEqual(["upload", "segment 1-5"]);
  expect(screen.queryByTestId("screen-reader")).toBeNull();
  await act(async () => seg.resolve(segmentFixture()));
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  expect(screen.getByTestId("segment-status").textContent).toBe("1–5쪽 준비 완료");
  expect(screen.getByTestId("total-pages").textContent).toBe("총 11쪽");
  expect(live()).toBe("1–5쪽 준비 완료");
  expect(screen.getAllByTestId("page-mark").map((e) => e.textContent)).toEqual(["1쪽", "2쪽", "3쪽", "4쪽"]);
  expect(screen.getByTestId("no-text-notice").textContent).toContain("텍스트층이 없어");
});

test("q_nf_a11y_1 mock: switching language re-translates the status text and the live region", async () => {
  const { up, seg, pick } = setup();
  pick();
  await act(async () => up.resolve(DOC));
  fireEvent.click(menuItem("English"));
  expect(screen.getByTestId("open-status").textContent).toBe("Pages 1–5 preparing");
  expect(live()).toBe("Pages 1–5 preparing");
  await act(async () => seg.resolve(segmentFixture()));
  expect(live()).toBe("Pages 1–5 ready");
  expect(screen.getByTestId("total-pages").textContent).toBe("11 pages total");
});

const ERRORS: [string, string, string][] = [
  ["unsupported_file", "PDF 파일이 아닙니다", "This is not a PDF file"],
  ["corrupt_pdf", "손상된 PDF", "damaged"],
  ["encrypted_pdf", "암호로 보호된 PDF", "password-protected"],
  ["no_text_layer", "텍스트층이 없는 PDF", "no text layer"],
  ["parse_failed", "변환하지 못했습니다", "Could not convert"],
  ["network", "서버에 연결하지 못했습니다", "Could not reach the server"],
  ["file_too_large", "30MB를 넘어", "larger than 30 MB"],
];
for (const [code, ko, en] of ERRORS) {
  test(`q_fr001_3 mock: ${code} shows the ko text (then en), no reading screen, and a way to choose another file`, async () => {
    const { up, seg, pick } = setup();
    pick();
    if (code === "no_text_layer" || code === "parse_failed") {
      await act(async () => up.resolve(DOC));
      await act(async () => seg.reject(new ApiError(code)));
    } else {
      await act(async () => up.reject(new ApiError(code)));
    }
    expect(screen.getByTestId("open-error").textContent).toContain(ko);
    expect(screen.queryByTestId("screen-reader")).toBeNull();
    expect(screen.queryByTestId("segment-status")).toBeNull();
    const choose = screen.getByTestId("choose-file") as HTMLButtonElement;
    expect(choose.textContent).toBe("다른 파일 선택");
    expect(choose.disabled).toBe(false);
    expect(live()).toContain("준비 실패");
    fireEvent.click(menuItem("English"));
    expect(screen.getByTestId("open-error").textContent).toContain(en);
    expect(screen.getByTestId("choose-file").textContent).toBe("Choose another file");
    expect(live()).toContain("failed");
  });
}

test("q_fr001_3 mock: error text comes from the code, not from the server message", async () => {
  const { up, pick } = setup();
  pick();
  const e = new ApiError("corrupt_pdf");
  e.message = "SERVER ENGLISH MESSAGE";
  await act(async () => up.reject(e));
  expect(screen.getByTestId("open-error").textContent).not.toContain("SERVER");
});

test("q_fr002_3 mock: reader renders figure with the caption directly below it and the original page on every block", async () => {
  const { up, seg, pick } = setup();
  pick();
  await act(async () => up.resolve(DOC));
  await act(async () => seg.resolve(segmentFixture()));
  const fig = document.querySelector('figure[data-kind="figure"]')!;
  expect(fig.querySelector("img")!.getAttribute("src")).toBe(`/api/documents/${DOC.documentId}/assets/p2f0`);
  expect(fig.lastElementChild!.tagName).toBe("FIGCAPTION");
  expect(fig.lastElementChild!.textContent).toBe("그림 1. 설명");
  for (const el of document.querySelectorAll("[data-block-id]")) expect(el.getAttribute("data-page")).toMatch(/^[1-4]$/);
  fireEvent.error(fig.querySelector("img")!);
  expect(screen.getByTestId("figure-error").textContent).toBe("그림을 불러오지 못했습니다.");
  expect(fig.querySelector("figcaption")).toBeTruthy();
});

test("q_fr001_1 mock: reader screen without a document tells the user to open one", () => {
  setup();
  fireEvent.click(screen.getByRole("button", { name: "한 열 읽기" }));
  expect(screen.getByTestId("reader-empty")).toBeTruthy();
});

// Q-UI-NOTICE-1 (M, 인수 증거 아님; R은 e2e/test_t17_upload_notice.py·test_t25_auth_retention.py). 문구 기준 DEC-156(T25, DEC-105 대체)
const NOTICE_KO = "올린 PDF와 변환 결과는 읽는 동안에만 서버에 임시로 보관됩니다. 마지막으로 사용한 뒤 30분이 지나거나 서버가 쉬는 상태가 되면 삭제됩니다.";
const NOTICE_EN = "Uploaded PDFs and converted text are kept on the server only while you read. They are deleted 30 minutes after last use, or when the server goes to sleep.";

test("q_ui_notice_1 mock: retention notice shows exact ko/en text with no live-region role, stays on error, absent on reading screen", async () => {
  const { up, seg, pick } = setup();
  const n = () => screen.getByTestId("open-retention-notice");
  expect(n().textContent).toBe(NOTICE_KO);
  expect(n().tagName).toBe("P");
  expect(n().getAttribute("role")).toBeNull();
  expect(n().getAttribute("aria-live")).toBeNull();
  fireEvent.click(menuItem("English"));
  expect(n().textContent).toBe(NOTICE_EN);
  fireEvent.click(menuItem("한국어"));
  pick();
  await act(async () => up.reject(new ApiError("file_too_large")));
  expect(screen.getByTestId("open-error").getAttribute("data-code")).toBe("file_too_large");
  expect(n().textContent).toBe(NOTICE_KO); // 오류 중에도 유지
  expect(document.querySelectorAll('[role="status"],[aria-live],[role="alert"]').length).toBe(1); // 알림 영역 1곳 그대로
  void seg;
});

test("q_ui_notice_1 mock: notice is not on the reading screen", async () => {
  const { up, seg, pick } = setup();
  pick();
  await act(async () => up.resolve(DOC));
  await act(async () => seg.resolve(segmentFixture()));
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
  expect(screen.queryByTestId("open-retention-notice")).toBeNull();
});

// DEC-109: 선택 직후 file.size 사전 검사 (M, 인수는 e2e R). 30 MiB = 31,457,280 이하 허용, +1부터 거절.
const LIMIT = 31_457_280;
const sized = (size: number, name = "big.pdf") => {
  const f = new File(["%PDF"], name, { type: "application/pdf" });
  Object.defineProperty(f, "size", { value: size });
  return f;
};
const pickFile = (f: File) => fireEvent.change(screen.getByTestId("file-input"), { target: { files: [f] } });

for (const [label, size] of [["limit-1", LIMIT - 1], ["exactly limit", LIMIT]] as const) {
  test(`q_nf_upload_1 mock: ${label} bytes is sent to the server (no client rejection)`, async () => {
    const { calls } = setup();
    pickFile(sized(size));
    expect(calls).toEqual(["upload"]);
    expect(screen.queryByTestId("open-error")).toBeNull();
    expect(screen.getByTestId("open-status")).toBeTruthy();
  });
}

test("q_nf_upload_1 mock: limit+1 is rejected before any request, ko then en, and another file can be chosen", async () => {
  const { calls, up, seg } = setup();
  pickFile(sized(LIMIT + 1));
  await act(async () => {});
  expect(calls).toEqual([]); // fetch 0회: 업로드도 구간 요청도 없음
  const err = screen.getByTestId("open-error");
  expect(err.getAttribute("data-code")).toBe("file_too_large");
  expect(err.textContent).toContain("30MB를 넘어");
  expect(screen.queryByTestId("screen-reader")).toBeNull();
  expect(screen.getByTestId("open-retention-notice")).toBeTruthy();
  expect(live()).toContain("준비 실패");
  fireEvent.click(menuItem("English"));
  expect(screen.getByTestId("open-error").textContent).toContain("larger than 30 MB");
  const choose = screen.getByTestId("choose-file") as HTMLButtonElement;
  expect(choose.disabled).toBe(false);
  expect(choose.textContent).toBe("Choose another file");
  pickFile(sized(1000, "ok.pdf")); // 이어서 다른 파일 선택 -> 정상 업로드
  expect(calls).toEqual(["upload"]);
  await act(async () => up.resolve(DOC));
  await act(async () => seg.resolve(segmentFixture()));
  expect(screen.getByTestId("screen-reader")).toBeTruthy();
});

// T30 K1 (M, 인수 증거 아님; R은 e2e/test_dr05_open_lightbox.py): 문서 열기 제목 h2는 DOM·글자·heading 역할을 유지한다(시각 숨김은 CSS, DR-05 §4)
test.each([["ko", "문서 열기"], ["en", "Open document"]] as const)("t30_k1 mock: open screen keeps its h2 heading with the screen.open text (%s); the visual title is .open-headline", (lang, title) => {
  setup();
  if (lang === "en") fireEvent.click(menuItem("English"));
  const h2 = document.querySelector('main[data-testid="screen-open"] > h2')!;
  expect(h2.textContent).toBe(title);
  expect(screen.getByRole("heading", { level: 2, name: title })).toBe(h2);
  expect(document.querySelectorAll(".open-headline")).toHaveLength(1);
  // 칩은 비대화형 li(초점 대상 아님, DR-05 §4)
  for (const id of ["open-chip-limit", "open-chip-chunk"]) {
    const c = screen.getByTestId(id);
    expect(c.tagName).toBe("LI");
    expect(c.getAttribute("tabindex")).toBeNull();
    expect(c.getAttribute("role")).toBeNull();
  }
});
