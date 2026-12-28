// M: 가짜 배치로 읽은 비율 계산만 확인한다(DEC-386).
import { afterEach, beforeEach, expect, test } from "vitest";
import { currentProgress, windowProgress } from "./progress";
import { followingWindow } from "./usePrefetch";
import { env, installEnv, restoreEnv, yAt } from "./prefetchTestUtils";

const body = (pages: number[]) => {
  document.body.innerHTML = `<div data-testid="reader-body">${pages.map((p) => `<section class="page" data-page="${p}"><p data-block-id="b${p}" data-page="${p}">x</p></section>`).join("")}</div>`;
};
beforeEach(() => installEnv());
afterEach(() => {
  restoreEnv();
  document.body.innerHTML = "";
});

test("q_r3_prefetch_1 mock: ratio = (viewport bottom - first page top) / window height, clamped to 0..1", () => {
  body([1, 2, 3, 4, 5]);
  const at = (y: number) => {
    env.y = y;
    return windowProgress(document, { start: 1, end: 5 }, 800);
  };
  expect(at(0)).toBeCloseTo(0.16);
  expect(at(yAt(0.7))).toBeCloseTo(0.7);
  expect(at(9000)).toBe(1);
  expect(at(-2000)).toBe(0);
});

test("q_r3_prefetch_1 mock: no section of the window or zero height gives null", () => {
  body([1, 2, 3, 4, 5]);
  expect(windowProgress(document, { start: 6, end: 10 }, 800)).toBeNull();
  document.querySelector<HTMLElement>('[data-testid="reader-body"]')!.hidden = true;
  expect(windowProgress(document, { start: 1, end: 5 }, 800)).toBeNull();
});

test("q_r3_prefetch_1 mock: the current window is the one holding the top block, and only its own pages count", () => {
  body([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
  env.y = 4500; // 5쪽이 상단에 걸림
  expect(currentProgress(document, 11, 1, 800)).toEqual({ window: { start: 1, end: 5 }, ratio: 1 });
  env.y = 5500; // 6쪽이 상단에 걸림
  const p = currentProgress(document, 11, 1, 800)!;
  expect(p.window).toEqual({ start: 6, end: 10 });
  expect(p.ratio).toBeCloseTo(0.26);
  env.y = 20_000; // 본문을 다 지나감: 마지막 읽은 위치의 쪽
  expect(currentProgress(document, 11, 10, 800)).toEqual({ window: { start: 6, end: 10 }, ratio: 1 });
});

test("q_r3_prefetch_1 mock: the following window is strictly the next one and is cut at the last page", () => {
  expect(followingWindow({ start: 1, end: 5 }, 11)).toEqual({ start: 6, end: 10 });
  expect(followingWindow({ start: 6, end: 10 }, 11)).toEqual({ start: 11, end: 11 });
  expect(followingWindow({ start: 11, end: 11 }, 11)).toBeNull();
  expect(followingWindow({ start: 1, end: 3 }, 3)).toBeNull();
});
