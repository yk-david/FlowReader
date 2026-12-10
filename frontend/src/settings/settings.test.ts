// 단위 테스트. 가짜 localStorage를 쓰므로 모두 M(mock)이다. 인수 증거는 e2e/test_settings.py(R).
import { describe, expect, test } from "vitest";
import { DEFAULTS, STORAGE_KEYS, loadSettings, resolveTheme, saveSetting, type StorageLike } from "./settings";

function fake(init: Record<string, string> = {}) {
  const data = { ...init };
  const s: StorageLike & { data: Record<string, string> } = {
    data,
    getItem: (k) => (k in data ? data[k] : null),
    setItem: (k, v) => {
      data[k] = v;
    },
  };
  return s;
}

describe("settings store (M)", () => {
  test("q_ui_indep_1 mock: defaults are system, ko, sans, 18, 1.6", () => {
    expect(loadSettings(fake())).toEqual({ theme: "system", lang: "ko", font: "sans", fontSizePx: 18, lineHeight: 1.6 });
    expect(loadSettings(null)).toEqual(DEFAULTS);
  });

  test("q_ui_indep_1 mock: five distinct flowreader.* keys", () => {
    const keys = Object.values(STORAGE_KEYS);
    expect(keys).toHaveLength(5);
    expect(new Set(keys).size).toBe(5);
    expect(keys.every((k) => k.startsWith("flowreader."))).toBe(true);
  });

  test("q_ui_indep_1 mock: saving one setting writes only its own key", () => {
    const s = fake();
    expect(saveSetting(s, "theme", "dark")).toBe(true);
    expect(Object.keys(s.data)).toEqual(["flowreader.theme"]);
    saveSetting(s, "lang", "en");
    saveSetting(s, "fontSizePx", 22);
    saveSetting(s, "lineHeight", 2.0);
    saveSetting(s, "font", "serif");
    expect(Object.keys(s.data).sort()).toEqual(Object.values(STORAGE_KEYS).sort());
    expect(loadSettings(s)).toEqual({ theme: "dark", lang: "en", font: "serif", fontSizePx: 22, lineHeight: 2.0 });
  });

  test("q_ui_indep_1 mock: an invalid stored value resets only that setting", () => {
    const s = fake({
      "flowreader.theme": "purple",
      "flowreader.lang": "en",
      "flowreader.font": "serif",
      "flowreader.fontSizePx": "19",
      "flowreader.lineHeight": "1.7",
    });
    expect(loadSettings(s)).toEqual({ theme: "system", lang: "en", font: "serif", fontSizePx: 18, lineHeight: 1.6 });
  });

  test("q_ui_indep_1 mock: storage that throws on read/write falls back without throwing", () => {
    const bad: StorageLike = {
      getItem: () => {
        throw new Error("denied");
      },
      setItem: () => {
        throw new Error("quota");
      },
    };
    expect(loadSettings(bad)).toEqual(DEFAULTS);
    expect(saveSetting(bad, "lang", "en")).toBe(false);
    expect(saveSetting(null, "lang", "en")).toBe(false);
  });

  test("q_ui001_1 mock: manual theme wins, system follows the device", () => {
    expect(resolveTheme("system", true)).toBe("dark");
    expect(resolveTheme("system", false)).toBe("light");
    expect(resolveTheme("light", true)).toBe("light");
    expect(resolveTheme("dark", false)).toBe("dark");
  });
});
