/**
 * 바텀시트가 열린 동안 뒤 본문(문서) 스크롤 잠금(T27 재작업 2, K14).
 *
 * - 루트에 `data-scroll-lock`을 달아 `overflow: hidden`(styles.css)으로 문서 스크롤을 막는다. 문서 위치는 바꾸지 않으므로
 *   (body `position: fixed` 방식과 달리) 잠그는 동안에도 `scrollY`가 그대로이고 스크롤 이벤트·읽은 쪽 갱신이 일어나지 않는다.
 *   iOS Safari 16 이상은 루트 `overflow: hidden`을 터치 스크롤에도 적용한다.
 * - 본문 폭 변화 0(T27 재개 1, DEC-249): 잠그기 직전 스크롤바가 실제로 폭을 차지할 때만(`innerWidth - clientWidth > 0`,
 *   일반 스크롤바) 속성 값 `gutter`로 스크롤바 자리를 남긴다(`scrollbar-gutter: stable`). 오버레이·숨김 스크롤바(모바일·Mac·
 *   헤드리스 Chrome)에서 자리를 남기면 오히려 본문이 좁아져 재줄바꿈·scrollY 이동이 생기므로 값을 비운다.
 * - 더 오래된 iOS를 위해 잠금 중에는 시트·라이트박스 밖(백드롭 등)에서 시작한 touchmove를 막는다(non-passive).
 *   시트 안 목록 스크롤은 막지 않고, 시트 끝에서 본문으로 넘어가는 것은 `.sheet { overscroll-behavior: contain }`이 막는다.
 * - 잠금은 횟수로 센다. 여러 번 잠그면 마지막 해제에서만 루트 속성과 터치 가드를 뗀다. 해제 함수는 여러 번 불러도 한 번만 센다.
 *   라이트박스의 `data-lightbox` 잠금과는 별도 속성이라 서로의 해제가 상대 잠금을 풀지 않는다.
 */
export const SCROLL_LOCK_ATTR = "data-scroll-lock";
/** 잠금 중에도 터치 이동을 허용하는 영역(그 안의 스크롤은 각자의 overscroll-behavior가 가둔다). */
export const SCROLL_ALLOW_SELECTOR = ".sheet, .fig-lightbox";
/** 잠글 때 스크롤바가 폭을 차지했으면 붙이는 속성 값(styles.css가 이때만 스크롤바 자리를 남긴다). */
export const SCROLL_LOCK_GUTTER = "gutter";

/** 문서 스크롤바가 지금 차지하는 폭(px). 오버레이·숨김 스크롤바면 0. */
export function scrollbarWidth(): number {
  return Math.max(0, window.innerWidth - document.documentElement.clientWidth);
}

let count = 0;

function guard(e: TouchEvent) {
  const t = e.target;
  if (t instanceof Element && t.closest(SCROLL_ALLOW_SELECTOR)) return;
  if (e.cancelable) e.preventDefault();
}

/** 문서 스크롤을 잠그고 해제 함수를 돌려준다. */
export function lockScroll(): () => void {
  count += 1;
  if (count === 1) {
    // 속성을 달기 전에 잰다(잠금 뒤에는 overflow: hidden이라 스크롤바가 사라진다)
    document.documentElement.setAttribute(SCROLL_LOCK_ATTR, scrollbarWidth() > 0 ? SCROLL_LOCK_GUTTER : "");
    document.addEventListener("touchmove", guard, { passive: false });
  }
  let released = false;
  return () => {
    if (released) return;
    released = true;
    count -= 1;
    if (count === 0) {
      document.documentElement.removeAttribute(SCROLL_LOCK_ATTR);
      document.removeEventListener("touchmove", guard);
    }
  };
}

/** 현재 잠금 횟수(테스트용). */
export const scrollLockCount = () => count;
