// T32 홈 화면 웹앱(R2-012, DEC-218·219). 설치 배너 없음. 오프라인 읽기 준비(서비스 워커)는 offline.ts가 따로 맡는다(T42).

/** 테마별 `--surface` 값(styles.css 기존 토큰). 머리글 바탕과 같은 색을 브라우저·상태 표시줄 색(theme-color)으로 쓴다. */
export const THEME_COLOR = { light: "#ffffff", dark: "#1c1e21" } as const;

/** 홈 화면 앱(standalone)으로 열렸는지: 표준 `display-mode` 미디어 질의 또는 iOS Safari의 `navigator.standalone`. */
export function isStandalone(): boolean {
  if (typeof window === "undefined") return false;
  const mq = typeof window.matchMedia === "function" ? window.matchMedia("(display-mode: standalone)") : null;
  if (mq && mq.matches) return true;
  return (window.navigator as Navigator & { standalone?: boolean }).standalone === true;
}

/**
 * 앱이 정한 테마(`<html data-theme>`)에 `theme-color` 메타를 맞춘다. index.html의 메타 2개(라이트·다크 `media`)를
 * 둘 다 같은 값으로 바꾼다: 앱 안 수동 선택이 기기 설정(`prefers-color-scheme`)보다 우선하는 규칙과 같게(DEC 초안 T32).
 */
export function syncThemeColor(theme: "light" | "dark"): void {
  if (typeof document === "undefined") return;
  document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]').forEach((m) => {
    m.content = THEME_COLOR[theme];
  });
}
