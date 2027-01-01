// M: DR-07 §4.3·§6·§7.2와 DEC-411·416의 표시 규칙(글자·버튼·단일 알림·읽던 위치). 모양·대비는 e2e/test_t42_offline.py(R)가 잰다.
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { Readiness } from "../app/offline";
import { SettingsProvider } from "../settings/SettingsContext";
import { ConvertNotice, KeepPlace, OfflineBanner, OfflineCard } from "./OfflineNotices";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
  Element.prototype.scrollIntoView = vi.fn(() => Promise.resolve()) as unknown as typeof Element.prototype.scrollIntoView; // 최신 Chrome은 Promise를 돌려준다
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

const card = (state: Readiness, extra: Partial<Parameters<typeof OfflineCard>[0]> = {}) => {
  const fns = { onCancel: vi.fn(), onRetry: vi.fn(), onApply: vi.fn() };
  render(
    <SettingsProvider>
      <OfflineCard state={state} applyDisabled={false} {...fns} {...extra} />
    </SettingsProvider>,
  );
  return fns;
};

test.each<[Readiness, string, string | null, "onCancel" | "onRetry" | "onApply" | null]>([
  ["preparing", "준비 중", "취소", "onCancel"],
  ["ready", "준비됨", null, null],
  ["failed", "실패", "다시 준비", "onRetry"],
  ["notReady", "준비 안 됨", "다시 준비", "onRetry"],
  ["updateWaiting", "업데이트 대기", "지금 적용", "onApply"],
])("q_r3_offline_2 mock: card %s says it in words and offers only its own button", (state, word, label, handler) => {
  const fns = card(state);
  expect(screen.getByTestId("offline-readiness-state").textContent).toBe(word);
  expect(screen.queryAllByRole("button").map((b) => b.textContent)).toEqual(label ? [label] : []);
  if (handler) {
    fireEvent.click(screen.getByRole("button"));
    expect(fns[handler]).toHaveBeenCalledTimes(1);
  }
  expect(document.querySelector("[role=status], [aria-live]")).toBeNull();
});

test("q_r3_offline_2 mock: dec_416 apply now cannot be pressed while a file is opening", () => {
  const fns = card("updateWaiting", { applyDisabled: true });
  fireEvent.click(screen.getByTestId("offline-apply"));
  expect(fns.onApply).not.toHaveBeenCalled();
});

test("q_r3_offline_1 mock: banner and notices carry their text, no button and no live region, and scroll into view", () => {
  const { unmount } = render(
    <SettingsProvider>
      <OfflineBanner />
      <ConvertNotice kind="Segment" />
    </SettingsProvider>,
  );
  expect(screen.getByTestId("offline-banner").textContent).toBe("오프라인 상태저장한 구간·그림·원본 보기는 계속 읽을 수 있습니다.");
  expect(screen.getByTestId("offline-convert-notice").textContent).toBe("오프라인에서는 미준비 구간을 변환할 수 없습니다. 연결이 돌아온 뒤 다시 눌러 주세요.");
  expect(Element.prototype.scrollIntoView).toHaveBeenCalledWith({ block: "nearest" });
  expect(document.querySelector("button, [role=status], [aria-live]")).toBeNull();
  expect(unmount).not.toThrow(); // 그 Promise를 effect의 정리 함수로 돌려주면 안내가 사라질 때 화면 전체가 죽는다
});

test("q_r3_offline_2 mock: dec_416 the block being read is put back when the banner comes and goes, whoever moved it", () => {
  let top = 100;
  const scrollBy = vi.spyOn(window, "scrollBy").mockImplementation(((_x: number, dy: number) => void (top -= dy)) as typeof window.scrollBy);
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockImplementation(() => ({ top, bottom: top + 50 }) as DOMRect);
  const onShift = vi.fn();
  const Page = ({ on, push }: { on: boolean; push: number }) => (
    <>
      <KeepPlace on={on} onShift={onShift}>
        {on && <p ref={(e) => void (e && (top += push))}>banner</p>}
      </KeepPlace>
      <div data-testid="reader-body">
        <p data-block-id="b1" data-page="1">
          글
        </p>
      </div>
    </>
  );
  const { rerender } = render(<Page on={false} push={70} />);
  rerender(<Page on={false} push={70} />);
  expect(onShift).not.toHaveBeenCalled();
  rerender(<Page on push={70} />);
  expect(scrollBy).toHaveBeenCalledTimes(1);
  expect(top).toBe(100);
  expect(onShift).toHaveBeenCalledTimes(1);
  rerender(<Page on={false} push={0} />); // 브라우저가 스스로 맞춤: 스크롤하지 않지만 기준은 다시 잡는다
  expect(scrollBy).toHaveBeenCalledTimes(1);
  expect(onShift).toHaveBeenCalledTimes(2);
});
