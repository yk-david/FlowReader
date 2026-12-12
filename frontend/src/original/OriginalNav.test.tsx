// M: 가짜 PDF 엔진. `<` `>` 쪽 이동(DEC-076): 렌더 인자, 경계, 재로딩 0, 배율 유지, 접근성 이름.
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import { SettingsProvider } from "../settings/SettingsContext";
import type { PdfEngine } from "./engine";
import { OriginalView } from "./OriginalView";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(cleanup);
const file = new File(["%PDF"], "a.pdf", { type: "application/pdf" });
const flush = () => act(async () => {});
const b = (id: string) => screen.getByTestId(id) as HTMLButtonElement;

function fake(numPages = 11) {
  const log = { loads: 0, renders: [] as { page: number; width: number }[] };
  const engine: PdfEngine = {
    async load() {
      log.loads++;
      return {
        numPages,
        render: (page, _c, width) => (log.renders.push({ page, width }), { done: Promise.resolve({ page, cssWidth: width, cssHeight: width }), cancel() {} }),
        destroy() {},
      };
    },
  };
  return { engine, log };
}
function view(engine: PdfEngine, page: number, total = 11, f: File | null = file) {
  return render(
    <SettingsProvider>
      <OriginalView file={f} page={page} total={total} engine={engine} onBack={() => {}} />
    </SettingsProvider>,
  );
}

test("q_fr001_2 mock: > and < change the rendered page, keep the zoom, and never reload the PDF", async () => {
  const { engine, log } = fake();
  view(engine, 4);
  await flush();
  fireEvent.click(b("zoom-in"));
  await flush();
  const w = log.renders.at(-1)!.width;
  fireEvent.click(b("page-next"));
  await flush();
  expect(log.renders.at(-1)).toEqual({ page: 5, width: w });
  expect(screen.getByTestId("original-page").textContent).toBe("원본 5/11쪽"); // T24(DEC-151): original.pageShort
  expect(screen.getByTestId("original-pill-page").textContent).toBe("5/11"); // 필의 쪽 숫자도 같은 쪽
  expect(screen.getByTestId("original-canvas").getAttribute("data-rendered-page")).toBe("5");
  fireEvent.click(b("page-prev"));
  fireEvent.click(b("page-prev"));
  await flush();
  expect(log.renders.at(-1)!.page).toBe(3);
  expect(screen.getByTestId("zoom-level").textContent).toBe("125%");
  expect(log.loads).toBe(1);
});

test("q_fr001_2 mock: prev is disabled on page 1 and next on the last page, the other stays enabled", async () => {
  const first = fake();
  view(first.engine, 1);
  await flush();
  expect(b("page-prev").disabled).toBe(true);
  expect(b("page-next").disabled).toBe(false);
  cleanup();
  const last = fake();
  view(last.engine, 11);
  await flush();
  expect(b("page-next").disabled).toBe(true);
  expect(b("page-prev").disabled).toBe(false);
  cleanup();
  const small = fake(3); // 서버 총 쪽수보다 로컬 파일이 짧으면 로컬 쪽수가 끝이다
  view(small.engine, 3, 11);
  await flush();
  expect(b("page-next").disabled).toBe(true);
});

test("q_nf_a11y_1 mock: page indicator is polite live, buttons are named (en names are checked below), and invalid or missing files disable them", async () => {
  const { engine } = fake();
  view(engine, 4);
  await flush();
  expect(screen.getByTestId("original-page").getAttribute("aria-live")).toBe("polite");
  expect(screen.getByRole("button", { name: "이전 쪽" })).toBe(b("page-prev"));
  expect(screen.getByRole("button", { name: "다음 쪽" })).toBe(b("page-next"));
  cleanup();
  const bad = fake();
  view(bad.engine, 99);
  await flush();
  expect(b("page-prev").disabled && b("page-next").disabled).toBe(true);
  cleanup();
  view(bad.engine, 2, 11, null);
  await flush();
  // T29 (DR-04 권장안 ①, DEC-095 같은 의미 수정): 파일이 없으면 비활성 버튼 대신 쪽 버튼 자체가 없다(누를 수 있는 쪽 버튼 0)
  expect(screen.queryByTestId("page-prev")).toBeNull();
  expect(screen.queryByTestId("page-next")).toBeNull();
});
