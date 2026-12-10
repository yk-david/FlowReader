// 설정 모델·저장·테마 결정 (ARCHITECTURE §4). React에 의존하지 않는 순수 로직.
export type Theme = "system" | "light" | "dark";
export type Lang = "ko" | "en";
export type FontFamily = "sans" | "serif";

export interface Settings {
  theme: Theme;
  lang: Lang;
  font: FontFamily;
  fontSizePx: 16 | 18 | 20 | 22 | 24;
  lineHeight: 1.4 | 1.6 | 1.8 | 2.0;
}
export type SettingKey = keyof Settings;

export const DEFAULTS: Settings = {
  theme: "system",
  lang: "ko",
  font: "sans",
  fontSizePx: 18,
  lineHeight: 1.6,
};

export const KEY_PREFIX = "flowreader.";
export const STORAGE_KEYS: Record<SettingKey, string> = {
  theme: `${KEY_PREFIX}theme`,
  lang: `${KEY_PREFIX}lang`,
  font: `${KEY_PREFIX}font`,
  fontSizePx: `${KEY_PREFIX}fontSizePx`,
  lineHeight: `${KEY_PREFIX}lineHeight`,
};

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

// 값 -> 문자열 / 문자열 -> 값(허용 목록에 없으면 undefined = 기본값 사용)
const parsers: { [K in SettingKey]: (raw: string) => Settings[K] | undefined } = {
  theme: (r) => (r === "system" || r === "light" || r === "dark" ? r : undefined),
  lang: (r) => (r === "ko" || r === "en" ? r : undefined),
  font: (r) => (r === "sans" || r === "serif" ? r : undefined),
  fontSizePx: (r) => {
    const n = Number(r);
    return ([16, 18, 20, 22, 24] as const).find((v) => v === n);
  },
  lineHeight: (r) => {
    const n = Number(r);
    return ([1.4, 1.6, 1.8, 2.0] as const).find((v) => v === n);
  },
};

/** 브라우저 저장소. 접근 자체가 예외이면 null(메모리 상태만 사용). */
export function getBrowserStorage(): StorageLike | null {
  try {
    return window.localStorage ?? null;
  } catch {
    return null;
  }
}

/** 설정 하나를 읽는다. 없거나 잘못되었거나 읽기 예외이면 그 설정만 기본값. */
export function loadSetting<K extends SettingKey>(storage: StorageLike | null, key: K): Settings[K] {
  try {
    const raw = storage?.getItem(STORAGE_KEYS[key]);
    if (raw != null) {
      const v = parsers[key](raw);
      if (v !== undefined) return v;
    }
  } catch {
    /* 읽기 불가: 기본값 */
  }
  return DEFAULTS[key];
}

export function loadSettings(storage: StorageLike | null): Settings {
  return {
    theme: loadSetting(storage, "theme"),
    lang: loadSetting(storage, "lang"),
    font: loadSetting(storage, "font"),
    fontSizePx: loadSetting(storage, "fontSizePx"),
    lineHeight: loadSetting(storage, "lineHeight"),
  };
}

/** 설정 하나만 자기 키에 쓴다. 실패하면 false(화면에는 이미 적용된 상태). */
export function saveSetting<K extends SettingKey>(storage: StorageLike | null, key: K, value: Settings[K]): boolean {
  try {
    if (!storage) return false;
    storage.setItem(STORAGE_KEYS[key], String(value));
    return true;
  } catch {
    return false;
  }
}

/** `<html data-theme>`에 들어갈 값. 수동 선택이 기기 설정보다 우선. */
export function resolveTheme(theme: Theme, systemPrefersDark: boolean): "light" | "dark" {
  if (theme === "light" || theme === "dark") return theme;
  return systemPrefersDark ? "dark" : "light";
}
