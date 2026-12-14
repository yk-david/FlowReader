/// <reference types="node" />
// T32 홈 화면 웹앱(R2-012, DEC-218·219). 정적 파일(매니페스트·아이콘 PNG·index.html·styles.css 토큰)을 실제 파일로 읽는 검사와
// standalone 판정·theme-color 동기화·안내 표시(M: matchMedia·navigator.standalone 가짜). 인수(R)는 e2e/test_t32_webapp.py.
import { act, cleanup, render, screen } from "@testing-library/react";
import { readFileSync, existsSync } from "node:fs";
import { resolve } from "node:path";
import { inflateSync } from "node:zlib";
import { createElement } from "react";
import { afterEach, beforeEach, describe, expect, test } from "vitest";
import { INITIAL } from "../reader/session";
import { SettingsProvider, useSettings } from "../settings/SettingsContext";
import type { StorageLike } from "../settings/settings";
import { DICTS } from "../i18n";
import { AuthScreen } from "./AuthScreen";
import { OpenScreen } from "./OpenScreen";
import { isStandalone, syncThemeColor, THEME_COLOR } from "./webapp";

// jsdom 환경의 전역 URL은 node:fs가 받지 않으므로 경로 문자열을 쓴다.
const FRONT = resolve(import.meta.dirname, "../..");
const read = (rel: string) => readFileSync(resolve(FRONT, rel));
const text = (rel: string) => read(rel).toString("utf-8");

/** styles.css의 `:root, :root[data-theme="light"]`(라이트)·`:root[data-theme="dark"]` 블록에서 토큰 값을 읽는다. */
function tokens(): { light: Record<string, string>; dark: Record<string, string> } {
  const css = text("src/styles.css");
  const block = (sel: RegExp) => {
    const m = css.match(sel);
    if (!m) throw new Error("token block not found: " + sel);
    const out: Record<string, string> = {};
    for (const t of m[1].matchAll(/(--[\w-]+)\s*:\s*([^;]+);/g)) out[t[1]] = t[2].trim().toLowerCase();
    return out;
  };
  return { light: block(/:root, :root\[data-theme="light"\]\s*\{([^}]*)\}/), dark: block(/:root\[data-theme="dark"\]\s*\{([^}]*)\}/) };
}

/** PNG 해석(새 패키지 없이 node:zlib): IHDR와 RGB(A) 픽셀. 8비트·비인터레이스만(생성 스크립트 출력 형식). */
function decodePng(buf: Buffer) {
  expect(buf.subarray(0, 8).equals(Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]))).toBe(true);
  expect(buf.subarray(12, 16).toString("latin1")).toBe("IHDR");
  const width = buf.readUInt32BE(16), height = buf.readUInt32BE(20), bitDepth = buf[24], colorType = buf[25], interlace = buf[28];
  const chunks: Buffer[] = [];
  for (let i = 8; i < buf.length; ) {
    const len = buf.readUInt32BE(i), type = buf.subarray(i + 4, i + 8).toString("latin1");
    if (type === "IDAT") chunks.push(buf.subarray(i + 8, i + 8 + len));
    i += 12 + len;
  }
  const bpp = colorType === 6 ? 4 : colorType === 2 ? 3 : 0;
  const pixels: number[][] = [];
  if (bitDepth === 8 && interlace === 0 && bpp) {
    const raw = inflateSync(Buffer.concat(chunks)), stride = width * bpp;
    let prev = new Uint8Array(stride);
    for (let y = 0, p = 0; y < height; y++, p += stride + 1) {
      const f = raw[p], line = Uint8Array.from(raw.subarray(p + 1, p + 1 + stride));
      for (let x = 0; x < stride; x++) {
        const a = x >= bpp ? line[x - bpp] : 0, b = prev[x], c = x >= bpp ? prev[x - bpp] : 0;
        const pa = Math.abs(b - c), pb = Math.abs(a - c), pc = Math.abs(a + b - 2 * c);
        const pred = f === 1 ? a : f === 2 ? b : f === 3 ? (a + b) >> 1 : f === 4 ? (pa <= pb && pa <= pc ? a : pb <= pc ? b : c) : 0;
        line[x] = (line[x] + pred) & 255;
      }
      for (let x = 0; x < stride; x += bpp) pixels.push(Array.from(line.subarray(x, x + bpp)));
      prev = line;
    }
  }
  return { width, height, bitDepth, colorType, interlace, pixels };
}
const hex = (rgb: number[]) => "#" + rgb.slice(0, 3).map((v) => v.toString(16).padStart(2, "0")).join("");
const rgbOf = (h: string) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));

const MANIFEST_WANT = {
  name: "FlowReader",
  short_name: "FlowReader",
  id: "/",
  start_url: "/",
  scope: "/",
  display: "standalone",
  theme_color: "#ffffff",
  background_color: "#f7f7f5",
  icons: [
    { src: "/icon-192.png", sizes: "192x192", type: "image/png", purpose: "any" },
    { src: "/icon-512.png", sizes: "512x512", type: "image/png", purpose: "any" },
    { src: "/icon-maskable-512.png", sizes: "512x512", type: "image/png", purpose: "maskable" },
  ],
};
const ICON_FILES: [string, number][] = [
  ["icon-192.png", 192],
  ["icon-512.png", 512],
  ["icon-maskable-512.png", 512],
  ["apple-touch-icon.png", 180],
];

describe("t32 static web app files", () => {
  test("t32_k1 static: manifest.webmanifest is JSON with exactly the DEC-218 fields (no orientation/lang/description/screenshots/shortcuts)", () => {
    const m = JSON.parse(text("public/manifest.webmanifest"));
    expect(m).toEqual(MANIFEST_WANT);
  });

  test("t32_k1 static: 4 icon files exist, IHDR size matches the declaration, 8-bit RGB without alpha (opaque)", () => {
    const m = JSON.parse(text("public/manifest.webmanifest"));
    for (const icon of m.icons) expect(ICON_FILES.map(([f]) => "/" + f)).toContain(icon.src);
    for (const [file, size] of ICON_FILES) {
      expect(existsSync(resolve(FRONT, "public", file)), file).toBe(true);
      const png = decodePng(read("public/" + file));
      expect([png.width, png.height], file).toEqual([size, size]);
      const declared = m.icons.find((i: { src: string }) => i.src === "/" + file);
      if (declared) expect(declared.sizes).toBe(`${size}x${size}`);
      expect(png.bitDepth, file).toBe(8);
      expect(png.colorType, file).toBe(2); // RGB: 알파 채널 없음 = 모든 픽셀 불투명(apple-touch-icon 요구)
      expect(png.pixels.length, file).toBe(size * size);
    }
  });

  test("t32_k1 static: manifest colors and icon colors are existing styles.css token values (no new color)", () => {
    const tk = tokens();
    const m = JSON.parse(text("public/manifest.webmanifest"));
    expect(m.theme_color).toBe(tk.light["--surface"]);
    expect(m.background_color).toBe(tk.light["--bg"]);
    expect(THEME_COLOR.light).toBe(tk.light["--surface"]);
    expect(THEME_COLOR.dark).toBe(tk.dark["--surface"]);
    const bg = tk.light["--accent"], fg = tk.light["--surface"];
    expect(bg).toBe("#2b5fa6"); // DEC-219 (a) 사용자 선택
    const [B, F] = [rgbOf(bg), rgbOf(fg)];
    for (const [file, size] of ICON_FILES) {
      const { pixels } = decodePng(read("public/" + file));
      expect(hex(pixels[0]), file).toBe(bg); // 모서리 = 바탕
      expect(hex(pixels[size * size - 1]), file).toBe(bg);
      expect(pixels.some((p) => hex(p) === fg), file).toBe(true); // 책 선
      // 모든 픽셀이 바탕과 선 두 색의 혼합(가장자리 안티에일리어싱)뿐: 같은 비율 t로 세 채널이 설명된다(오차 2)
      // 픽셀·채널마다 expect를 부르면(약 178만 회) 병렬 실행에서 5000ms를 넘으므로(T32 재개 1), 같은 대상·식·기준으로
      // 어긋난 픽셀·채널을 모은 뒤 한 번에 단언한다. `!(차이 <= 2)`는 NaN도 어긋남으로 센다(원래 toBeLessThanOrEqual과 같음).
      let checked = 0, badCount = 0;
      const badSamples: string[] = []; // 실패 메시지용 앞 20개
      for (let i = 0; i < pixels.length; i++) {
        const p = pixels[i];
        const t = (p[0] - B[0]) / (F[0] - B[0]);
        for (let c = 0; c < 3; c++) {
          checked++;
          const d = Math.abs(B[c] + t * (F[c] - B[c]) - p[c]);
          if (!(d <= 2) && ++badCount <= 20) badSamples.push(`px ${i} ch ${c} ${hex(p)} diff ${d}`);
        }
      }
      expect({ badCount, badSamples }, file).toEqual({ badCount: 0, badSamples: [] });
      expect(checked, file).toBe(size * size * 3); // 대상 픽셀·채널 수 불변(전 픽셀 × 3채널)
    }
  });

  test("t32_k1 static: maskable icon draws only inside the centered 80% safe circle (outside is background)", () => {
    const size = 512, r = 0.4 * size, c = (size - 1) / 2;
    const { pixels } = decodePng(read("public/icon-maskable-512.png"));
    const bg = tokens().light["--accent"];
    let outside = 0;
    for (let y = 0; y < size; y++)
      for (let x = 0; x < size; x++) if (Math.hypot(x - c, y - c) > r && hex(pixels[y * size + x]) !== bg) outside++;
    expect(outside).toBe(0);
  });

  test("t32_k11 static: Docker build context (.dockerignore allowlist) includes manifest, icons and the other Vite build inputs (C-17)", () => {
    // 허용 목록 방식(`*` 뒤 `!경로`)을 단순 규칙으로 해석한다: 마지막으로 맞는 줄이 이긴다. 줄은 `*`, `**/이름`, `**/*.확장자`, 경로(폴더면 그 아래 전부)만 쓴다.
    const rules = text("../.dockerignore")
      .split(/\r?\n/)
      .map((l) => l.trim())
      .filter((l) => l && !l.startsWith("#"));
    for (const r of rules) expect(/^!?(\*|\*\*\/[\w.*-]+|[\w./-]+)$/.test(r), `unsupported .dockerignore rule: ${r}`).toBe(true);
    const matches = (pat: string, path: string) => {
      if (pat === "*") return true;
      if (pat.startsWith("**/")) {
        const name = pat.slice(3);
        const parts = path.split("/");
        return name.startsWith("*.") ? parts.some((p) => p.endsWith(name.slice(1))) : parts.includes(name);
      }
      return path === pat || path.startsWith(pat + "/");
    };
    const included = (path: string) => {
      let inc = true;
      for (const r of rules) {
        const neg = r.startsWith("!");
        if (matches(neg ? r.slice(1) : r, path)) inc = neg;
      }
      return inc;
    };
    const mustInclude = [
      "frontend/public/manifest.webmanifest",
      ...ICON_FILES.map(([f]) => "frontend/public/" + f),
      "frontend/index.html",
      "frontend/package.json",
      "frontend/package-lock.json",
      "frontend/vite.config.ts",
      "frontend/tsconfig.json",
      "frontend/src/main.tsx",
    ];
    for (const p of mustInclude) expect(included(p), p).toBe(true);
    // 허용 목록 원칙은 그대로: 비밀·샘플·문서·테스트·빌드 산출물은 빌드 입력 밖
    for (const p of [".env", "samples/sample-11p.pdf", "docs/PROGRESS.md", "e2e/conftest.py", "frontend/node_modules/x", "frontend/dist/index.html", "backend/tests/x.py"])
      expect(included(p), p).toBe(false);
  });

  test("t32_k4 static: index.html head has manifest/apple-touch-icon links, theme-color light/dark, apple/mobile meta, viewport-fit=cover", () => {
    const doc = new DOMParser().parseFromString(text("index.html"), "text/html");
    const one = (sel: string) => {
      const els = doc.head.querySelectorAll(sel);
      expect(els.length, sel).toBe(1);
      return els[0];
    };
    expect(one('link[rel="manifest"]').getAttribute("href")).toBe("/manifest.webmanifest");
    expect(one('link[rel="apple-touch-icon"]').getAttribute("href")).toBe("/apple-touch-icon.png");
    expect(one('meta[name="apple-mobile-web-app-capable"]').getAttribute("content")).toBe("yes");
    expect(one('meta[name="mobile-web-app-capable"]').getAttribute("content")).toBe("yes");
    expect(one('meta[name="apple-mobile-web-app-title"]').getAttribute("content")).toBe("FlowReader");
    expect(one('meta[name="apple-mobile-web-app-status-bar-style"]').getAttribute("content")).toBe("default");
    const tc = [...doc.head.querySelectorAll('meta[name="theme-color"]')].map((m) => [m.getAttribute("media"), m.getAttribute("content")]);
    expect(tc).toEqual([
      ["(prefers-color-scheme: light)", "#ffffff"],
      ["(prefers-color-scheme: dark)", "#1c1e21"],
    ]);
    const vp = (one('meta[name="viewport"]').getAttribute("content") ?? "").split(",").map((s) => s.trim());
    expect(vp).toEqual(["width=device-width", "initial-scale=1.0", "viewport-fit=cover"]);
    // 외부 URL 0: 링크는 모두 같은 출처 상대 경로
    for (const l of doc.querySelectorAll("link[href]")) expect(l.getAttribute("href")!.startsWith("/")).toBe(true);
    expect(doc.documentElement.outerHTML).not.toMatch(/serviceWorker|https?:\/\//);
  });
});

// ---------- M: 판정·동기화·안내 ----------
type MQ = (q: string) => { matches: boolean; addEventListener(): void; removeEventListener(): void };
function fakeMatchMedia(matching: string[]) {
  window.matchMedia = ((q: string) => ({ matches: matching.includes(q), addEventListener() {}, removeEventListener() {} })) as MQ as unknown as typeof window.matchMedia;
}
function setNavigatorStandalone(v: boolean | undefined) {
  Object.defineProperty(window.navigator, "standalone", { value: v, configurable: true });
}
function headMetas() {
  document.head.innerHTML =
    '<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)"><meta name="theme-color" content="#1c1e21" media="(prefers-color-scheme: dark)">';
}
const metaContents = () => [...document.querySelectorAll<HTMLMetaElement>('meta[name="theme-color"]')].map((m) => m.content);
function memStorage(init: Record<string, string> = {}): StorageLike & { data: Record<string, string> } {
  const data = { ...init };
  return { data, getItem: (k) => (k in data ? data[k] : null), setItem: (k, v) => void (data[k] = v) };
}

beforeEach(() => {
  fakeMatchMedia([]);
  setNavigatorStandalone(undefined);
  headMetas();
});
afterEach(cleanup);

describe("t32 isStandalone (mock)", () => {
  test("t32_k6 mock: false in a normal browser tab", () => {
    expect(isStandalone()).toBe(false);
  });
  test("t32_k6 mock: true when (display-mode: standalone) matches", () => {
    fakeMatchMedia(["(display-mode: standalone)"]);
    expect(isStandalone()).toBe(true);
  });
  test("t32_k6 mock: true when iOS navigator.standalone === true (matchMedia false)", () => {
    setNavigatorStandalone(true);
    expect(isStandalone()).toBe(true);
  });
  test("t32_k6 mock: false without matchMedia and without navigator.standalone", () => {
    (window as { matchMedia?: unknown }).matchMedia = undefined;
    expect(isStandalone()).toBe(false);
  });
});

describe("t32 theme-color sync (mock)", () => {
  test("t32_k5 mock: syncThemeColor sets both theme-color metas to the theme --surface", () => {
    syncThemeColor("dark");
    expect(metaContents()).toEqual(["#1c1e21", "#1c1e21"]);
    syncThemeColor("light");
    expect(metaContents()).toEqual(["#ffffff", "#ffffff"]);
  });

  test("t32_k5 mock: SettingsProvider applies saved theme, manual switch, and system dark (auto) to theme-color", () => {
    let api: ReturnType<typeof useSettings> | null = null;
    const Probe = () => ((api = useSettings()), null);
    const store = memStorage({ "flowreader.theme": "dark" });
    render(createElement(SettingsProvider, { storage: store, children: createElement(Probe) }));
    expect(document.documentElement.dataset.theme).toBe("dark");
    expect(metaContents()).toEqual(["#1c1e21", "#1c1e21"]);
    act(() => api!.setSetting("theme", "light"));
    expect(metaContents()).toEqual(["#ffffff", "#ffffff"]);
    expect(store.data["flowreader.theme"]).toBe("light"); // 저장 로직 불변
    act(() => api!.setSetting("theme", "dark"));
    expect(metaContents()).toEqual(["#1c1e21", "#1c1e21"]);
    cleanup();
    // auto + 기기 다크 -> 다크, 수동 라이트가 기기 다크보다 우선
    fakeMatchMedia(["(prefers-color-scheme: dark)"]);
    headMetas();
    render(createElement(SettingsProvider, { storage: memStorage({ "flowreader.theme": "auto" }), children: createElement(Probe) }));
    expect(metaContents()).toEqual(["#1c1e21", "#1c1e21"]);
    cleanup();
    headMetas();
    render(createElement(SettingsProvider, { storage: memStorage({ "flowreader.theme": "light" }), children: createElement(Probe) }));
    expect(metaContents()).toEqual(["#ffffff", "#ffffff"]);
  });
});

describe("t32 home screen notices (mock)", () => {
  const renderAuth = (lang: "ko" | "en") =>
    render(createElement(SettingsProvider, { storage: memStorage({ "flowreader.lang": lang }), children: createElement(AuthScreen, { onSubmit: async () => {}, errorCode: null }) }));
  const renderOpen = (lang: "ko" | "en", withLibrary: boolean) =>
    render(
      createElement(SettingsProvider, {
        storage: memStorage({ "flowreader.lang": lang }),
        children: createElement(OpenScreen, { session: INITIAL, onPick: () => {}, library: withLibrary ? { items: null, onOpen: () => {}, onDelete: () => {} } : undefined }),
      }),
    );
  const liveCount = () => document.querySelectorAll("[role=status],[aria-live],[role=alert]").length;

  test("t32_k6 mock: password screen has no home-screen notice in a normal tab", () => {
    renderAuth("ko");
    expect(screen.queryByTestId("auth-homescreen-notice")).toBeNull();
  });

  for (const lang of ["ko", "en"] as const) {
    for (const how of ["display-mode", "navigator.standalone"] as const) {
      test(`t32_k6 mock: password screen shows the ${lang} notice when standalone (${how}), not a live region`, () => {
        if (how === "display-mode") fakeMatchMedia(["(display-mode: standalone)"]);
        else setNavigatorStandalone(true);
        renderAuth(lang);
        const before = liveCount();
        const n = screen.getByTestId("auth-homescreen-notice");
        expect(n.textContent).toBe(DICTS[lang]["auth.notice.homeScreen"]);
        expect(n.tagName).toBe("P");
        expect(n.hasAttribute("role") || n.hasAttribute("aria-live")).toBe(false);
        expect(n.closest("[role=status],[aria-live],[role=alert]")).toBeNull();
        expect(liveCount()).toBe(before);
        // 설명 문단 바로 뒤, 입력 칸 앞
        expect(screen.getByTestId("auth-desc").nextElementSibling).toBe(n);
      });
    }
  }

  for (const lang of ["ko", "en"] as const) {
    test(`t32_k6 mock: open screen always shows the ${lang} home-screen notice right below (outside) the retention box (DEC-231)`, () => {
      renderOpen(lang, true);
      const n = screen.getByTestId("open-homescreen-notice");
      expect(n.textContent).toBe(DICTS[lang]["open.notice.homeScreen"]);
      expect(n.classList.contains("open-notice")).toBe(true);
      expect(n.closest(".open-notice-box")).toBeNull();
      const box = n.previousElementSibling!;
      expect(box.classList.contains("open-notice-box")).toBe(true);
      expect(n.parentElement!.classList.contains("open-stage")).toBe(true);
      expect(n.parentElement!.lastElementChild).toBe(n);
      // 상자 안 순서는 T26 그대로: 기기 안내 → 보관 안내(마지막)
      expect([...box.children].map((e) => e.getAttribute("data-testid"))).toEqual(["open-device-notice", "open-retention-notice"]);
      expect(n.hasAttribute("role") || n.hasAttribute("aria-live")).toBe(false);
      expect(n.closest("[role=status],[aria-live],[role=alert]")).toBeNull();
    });
  }

  test("t32_k6 mock: open screen notice is shown regardless of standalone and without the library", () => {
    renderOpen("ko", false);
    expect(screen.getByTestId("open-homescreen-notice").textContent).toBe(DICTS.ko["open.notice.homeScreen"]);
    cleanup();
    fakeMatchMedia(["(display-mode: standalone)"]);
    renderOpen("ko", true);
    expect(screen.getByTestId("open-homescreen-notice").textContent).toBe(DICTS.ko["open.notice.homeScreen"]);
  });

  test("t32 unit: new i18n keys are the DEC-218 (6) text in ko and en", () => {
    expect(DICTS.ko["open.notice.homeScreen"]).toBe("iPhone에서 홈 화면에 추가한 앱은 Safari와 저장 공간·로그인이 따로라, 목록이 따로 쌓이고 비밀번호를 한 번 더 입력해야 합니다.");
    expect(DICTS.en["open.notice.homeScreen"]).toBe(
      "On iPhone, an app added to the Home Screen keeps its storage and sign-in separate from Safari, so it has its own list and asks for the password again.",
    );
    expect(DICTS.ko["auth.notice.homeScreen"]).toBe("홈 화면 앱은 Safari와 로그인이 따로라 비밀번호를 한 번 더 입력합니다.");
    expect(DICTS.en["auth.notice.homeScreen"]).toBe("The Home Screen app signs in separately from Safari, so enter the password once more.");
  });
});
