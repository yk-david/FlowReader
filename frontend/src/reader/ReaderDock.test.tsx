// M: 미니 배지 마크업만 확인한다(인수 증거가 아니다. 크기·대비·위치는 e2e R, T29 K7).
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, expect, test } from "vitest";
import { en } from "../i18n/en";
import { ko } from "../i18n/ko";
import { SettingsProvider } from "../settings/SettingsContext";
import { ReaderDock } from "./ReaderDock";

beforeEach(() => {
  localStorage.clear();
  window.matchMedia = (() => ({ matches: false, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia;
});
afterEach(cleanup);

function dock(lang: "ko" | "en", hidden: boolean, onReveal = () => {}) {
  const store = new Map<string, string>([["flowreader.lang", lang]]);
  const storage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => void store.set(k, v) };
  return render(
    <SettingsProvider storage={storage}>
      <ReaderDock page={4} total={11} bookmarks={0} hidden={hidden} replaced={false} sheet={null} onSheet={() => {}} onOriginal={() => {}} onReveal={onReveal} />
    </SettingsProvider>,
  );
}

for (const [lang, dict] of [["ko", ko], ["en", en]] as const) {
  test(`t29_k7 dr04 mock (${lang}): hidden mini badge shows the light chip text {page}/{total} with the existing dock.miniMenuAria name, and a tap reveals`, () => {
    let reveals = 0;
    dock(lang, true, () => reveals++);
    const btn = screen.getByTestId("dock-mini");
    expect(btn.tagName).toBe("BUTTON");
    expect(btn.className).toBe("dock-mini");
    const chips = btn.querySelectorAll(".mini-menu-chip");
    expect(chips.length).toBe(1);
    expect(chips[0].tagName).toBe("SPAN");
    expect(chips[0].textContent).toBe("4/11"); // 언어 중립 숫자 표기(DEC-193·200)
    expect(btn.textContent).toBe("4/11");
    expect(btn.getAttribute("aria-label")).toBe(dict["dock.miniMenuAria"].replace("{page}", "4"));
    expect(screen.getByRole("button", { name: dict["dock.miniMenuAria"].replace("{page}", "4") })).toBe(btn);
    fireEvent.click(btn);
    expect(reveals).toBe(1);
  });
}

test("t29_k7 dr04 mock: the mini badge is not rendered while the dock is shown, and the dock.miniMenu key stays in both dictionaries", () => {
  dock("ko", false);
  expect(screen.queryByTestId("dock-mini")).toBeNull();
  expect(document.querySelector(".mini-menu-chip")).toBeNull();
  expect(typeof ko["dock.miniMenu"]).toBe("string");
  expect(typeof en["dock.miniMenu"]).toBe("string");
});
