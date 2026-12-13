/**
 * 바텀시트가 열린 동안 뒤 본문(문서) 스크롤 잠금(T27 재작업 2, K14).
 *
 * - 루트에 `data-scroll-lock`을 달아 `overflow: hidden`(styles.css)으로 문서 스크롤을 막는다. 문서 위치는 바꾸지 않으므로
 *   (body `position: fixed` 방식과 달리) 잠그는 동안에도 `scrollY`가 그대로이고 스크롤 이벤트·읽은 쪽 갱신이 일어나지 않는다.
 *   iOS Safari 16 이상은 루트 `overflow: hidden`을 터치 스크롤에도 적용한다.
 * - 더 오래된 iOS를 위해 잠금 중에는 시트·라이트박스 밖(백드롭 등)에서 시작한 touchmove를 막는다(non-passive).
 *   시트 안 목록 스크롤은 막지 않고, 시트 끝에서 본문으로 넘어가는 것은 `.sheet { overscroll-behavior: contain }`이 막는다.
 * - 잠금은 횟수로 센다. 여러 번 잠그면 마지막 해제에서만 루트 속성과 터치 가드를 뗀다. 해제 함수는 여러 번 불러도 한 번만 센다.
 *   라이트박스의 `data-lightbox` 잠금과는 별도 속성이라 서로의 해제가 상대 잠금을 풀지 않는다.
 */
export const SCROLL_LOCK_ATTR = "data-scroll-lock";
/** 잠금 중에도 터치 이동을 허용하는 영역(그 안의 스크롤은 각자의 overscroll-behavior가 가둔다). */
export const SCROLL_ALLOW_SELECTOR = ".sheet, .fig-lightbox";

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
    document.documentElement.setAttribute(SCROLL_LOCK_ATTR, "");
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
