// 읽기 설정 값 -> 본문 영역 CSS 변수 (DEC-085). React 비의존 순수 로직.
import type { FontFamily, Settings } from "./settings";

export const SIZES = [16, 18, 20, 22, 24] as const;
export const LINE_HEIGHTS = [1.4, 1.6, 1.8, 2.0] as const;

// 산세리프는 앱에 포함한 IBM Plex Sans KR(DEC-110), 세리프는 기기 내장 글꼴. 없으면 일반 계열로 대체된다.
export const FONT_STACKS: Record<FontFamily, string> = {
  sans: '"IBM Plex Sans KR", system-ui, "Malgun Gothic", "Noto Sans KR", sans-serif',
  serif: '"Batang", "Noto Serif KR", "Times New Roman", serif',
};

/** 크기 한 단계 이동. 한계를 넘으면 그대로(버튼은 한계에서 비활성). */
export function stepSize(cur: Settings["fontSizePx"], dir: -1 | 1): Settings["fontSizePx"] {
  const i = SIZES.indexOf(cur) + dir;
  return SIZES[Math.min(SIZES.length - 1, Math.max(0, i))];
}

export function readingVars(s: Pick<Settings, "font" | "fontSizePx" | "lineHeight">): Record<string, string> {
  return { "--reader-font": FONT_STACKS[s.font], "--reader-size": `${s.fontSizePx}px`, "--reader-lh": String(s.lineHeight) };
}
