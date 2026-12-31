/// <reference types="vitest/config" />
/// <reference types="node" />
import { createHash } from "node:crypto";
import { existsSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { join, posix, relative, resolve, sep } from "node:path";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

const apiProxy = { "/api": "http://127.0.0.1:8000" };
// DEC-106: 터널(Cloudflare quick tunnel) 주소만 Host로 추가 허용한다. true(모든 호스트)는 쓰지 않는다.
const tunnelHosts = [".trycloudflare.com"];

/**
 * T42 서비스 워커 스위치. false로 바꿔 배포하면 이미 설치된 서비스 워커가 스스로 등록을 풀고 앱 캐시를 지운다(문서·북마크·설정은 그대로).
 * `sw.js`를 지우거나 T42를 되돌리는 것으로는 풀리지 않는다. 시험용으로 `FLOWREADER_SW=off`도 같은 빌드를 만든다.
 */
const SERVICE_WORKER = true;
const swOn = SERVICE_WORKER && process.env.FLOWREADER_SW !== "off";
const SW_SLOT = "/*__BUILD__*/ null";

const PDFJS = resolve(import.meta.dirname, "node_modules/pdfjs-dist");
const PDFJS_DIRS = ["cmaps", "standard_fonts"];

/** 원본 보기·텍스트층이 쓰는 PDF.js 데이터(cMap·표준 글꼴)를 `/pdfjs/`로 낸다. 이름에 해시가 없어 1년 캐시인 `assets/` 밖에 둔다. */
function pdfjsData(): Plugin {
  return {
    name: "flowreader-pdfjs-data",
    configureServer(server) {
      server.middlewares.use("/pdfjs", (req, res, next) => {
        const [, dir, name] = (req.url ?? "").split("?")[0].split("/");
        const file = PDFJS_DIRS.includes(dir) && name ? join(PDFJS, dir, posix.basename(name)) : "";
        if (file && existsSync(file)) res.end(readFileSync(file));
        else next();
      });
    },
    generateBundle() {
      for (const dir of PDFJS_DIRS)
        for (const name of readdirSync(join(PDFJS, dir))) this.emitFile({ type: "asset", fileName: `pdfjs/${dir}/${name}`, source: readFileSync(join(PDFJS, dir, name)) });
    },
  };
}

/** 빌드가 끝난 출력 폴더의 모든 파일(`sw.js` 제외)과 내용 해시를 `sw.js`에 넣는다. */
function serviceWorker(): Plugin {
  let outDir = "";
  return {
    name: "flowreader-service-worker",
    config: (_, { command }) => ({ define: { "import.meta.env.VITE_SERVICE_WORKER": JSON.stringify(command === "build" && swOn) } }),
    configResolved(c) {
      outDir = resolve(c.root, c.build.outDir);
    },
    writeBundle: {
      order: "post",
      sequential: true,
      handler() {
        const sw = join(outDir, "sw.js");
        const template = readFileSync(sw, "utf-8");
        if (template.split(SW_SLOT).length !== 2) throw new Error("sw.js: build slot not found");
        const files: Record<string, string> = {};
        if (swOn)
          for (const e of readdirSync(outDir, { recursive: true, withFileTypes: true })) {
            const file = join(e.parentPath, e.name);
            if (e.isFile() && file !== sw) files["/" + relative(outDir, file).split(sep).join("/")] = "sha256-" + createHash("sha256").update(readFileSync(file)).digest("base64");
          }
        const sorted = Object.fromEntries(Object.entries(files).sort(([a], [b]) => (a < b ? -1 : 1)));
        const version = createHash("sha256").update(template).update(JSON.stringify(sorted)).digest("hex").slice(0, 12);
        writeFileSync(sw, template.replace(SW_SLOT, () => JSON.stringify({ version, off: !swOn, files: sorted })));
      },
    },
  };
}

export default defineConfig({
  plugins: [react(), pdfjsData(), serviceWorker()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: apiProxy,
    allowedHosts: tunnelHosts,
  },
  preview: {
    host: "127.0.0.1",
    port: 4173,
    strictPort: true,
    proxy: apiProxy,
    allowedHosts: tunnelHosts,
  },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
