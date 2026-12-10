import { useEffect, useState } from "react";

const EDGE = 80; // 맨 위·맨 끝 근처에서는 항상 보인다
const HIDE_AFTER = 24; // 아래로 이만큼 이어서 내리면 숨긴다
const SHOW_AFTER = 12; // 위로 이만큼 올리면 다시 보인다
const INPUT_WINDOW = 1500; // 손가락·휠·키 입력 뒤 이 시간 안의 스크롤만 사용자 스크롤로 본다(관성 스크롤 포함)
const SCROLL_KEYS = new Set(["ArrowDown", "ArrowUp", "PageDown", "PageUp", " ", "Home", "End"]);
const CHROME = ".app-top, .nav, .reading-toggle";

// 같은 방향으로 이어진 이동량(acc)과 현재 위치로 숨김 여부를 정한다(DEC-114)
export function nextHidden(hidden: boolean, acc: number, y: number, maxY: number): boolean {
  if (y < EDGE || y > maxY - EDGE) return false;
  if (acc >= HIDE_AFTER) return true;
  if (acc <= -SHOW_AFTER) return false;
  return hidden;
}

// 읽기 화면에서 아래로 읽으면 위 머리글과 아래 도구막대를 숨기고, 위로 올리면 다시 보인다.
// 원본 복귀·북마크 이동 같은 프로그램 스크롤은 숨기지 않는다. 메뉴에 키보드 포커스가 오면 보인다.
export function useAutoHideChrome(active: boolean, forceShow: boolean): boolean {
  const [hidden, setHidden] = useState(false);

  useEffect(() => {
    setHidden(false);
    if (!active) return;
    let lastY = window.scrollY;
    let acc = 0;
    let lastInput = -Infinity;
    const input = () => {
      lastInput = performance.now();
    };
    const onKey = (e: KeyboardEvent) => {
      if (SCROLL_KEYS.has(e.key)) input();
    };
    const onScroll = () => {
      const y = window.scrollY;
      const dy = y - lastY;
      lastY = y;
      if (dy === 0) return;
      acc = Math.sign(dy) === Math.sign(acc) ? acc + dy : dy;
      const maxY = document.documentElement.scrollHeight - window.innerHeight;
      if (performance.now() - lastInput > INPUT_WINDOW) {
        if (y < EDGE || y > maxY - EDGE) setHidden(false);
        return;
      }
      setHidden((h) => nextHidden(h, acc, y, maxY));
    };
    const onFocus = (e: FocusEvent) => {
      if (e.target instanceof Element && e.target.closest(CHROME)) setHidden(false);
    };
    const opts = { passive: true } as const;
    window.addEventListener("wheel", input, opts);
    window.addEventListener("touchstart", input, opts);
    window.addEventListener("touchmove", input, opts);
    window.addEventListener("keydown", onKey);
    window.addEventListener("scroll", onScroll, opts);
    document.addEventListener("focusin", onFocus);
    return () => {
      window.removeEventListener("wheel", input);
      window.removeEventListener("touchstart", input);
      window.removeEventListener("touchmove", input);
      window.removeEventListener("keydown", onKey);
      window.removeEventListener("scroll", onScroll);
      document.removeEventListener("focusin", onFocus);
    };
  }, [active]);

  return hidden && !forceShow;
}
