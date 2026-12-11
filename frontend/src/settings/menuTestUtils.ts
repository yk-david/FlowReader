import { screen } from "@testing-library/react";

/**
 * 머리글 팝오버(T22) 안의 테마·언어 버튼을 찾는다(테스트 전용).
 * jsdom은 닫힌 `[popover]`를 UA 스타일로 숨기지만 showPopover·popovertarget 호출은 구현하지 않아 패널을 열 수 없다.
 * 그래서 숨김 포함으로 찾되, 그 버튼이 popover 패널 안에 있고 패널을 여는 트리거가 있는지 확인한다.
 * 실제 열림·닫힘·잘림은 e2e(`e2e/test_dr03_immersive.py`)가 판정한다.
 */
export function menuItem(name: string): HTMLElement {
  const b = screen.getByRole("button", { name, hidden: true });
  const pop = b.closest<HTMLElement>("[popover]");
  if (!pop || !pop.id) throw new Error(`menu item "${name}" is not inside a popover panel`);
  const trigger = screen.getByTestId(`${pop.id}-trigger`);
  if (trigger.getAttribute("popovertarget") !== pop.id) throw new Error(`trigger for ${pop.id} does not target it`);
  return b;
}
