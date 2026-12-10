import { describe, expect, it } from "vitest";
import { nextHidden } from "./useAutoHideChrome";

// DEC-114: 아래로 이어서 24px 이상 내리면 숨기고, 위로 12px 이상 올리거나 맨 위·맨 끝 근처면 보인다
describe("nextHidden", () => {
  const maxY = 5000;
  it("아래로 충분히 내리면 숨긴다", () => {
    expect(nextHidden(false, 24, 1000, maxY)).toBe(true);
    expect(nextHidden(false, 23, 1000, maxY)).toBe(false);
  });
  it("위로 올리면 다시 보인다", () => {
    expect(nextHidden(true, -12, 1000, maxY)).toBe(false);
    expect(nextHidden(true, -11, 1000, maxY)).toBe(true);
  });
  it("맨 위·맨 끝 근처에서는 항상 보인다", () => {
    expect(nextHidden(true, 100, 79, maxY)).toBe(false);
    expect(nextHidden(true, 100, maxY - 79, maxY)).toBe(false);
  });
});
