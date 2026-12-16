// node_modules → bench/r3/web/vendor/<패키지>/ 복사(내려받기 0). serve.py는 bench/r3/web/만 내보내므로
// 엔진·ORT·pdf.js 파일을 이 아래에 둔다. vendor/는 Git에 넣지 않는다.
// T36: docling.rs-wasm. T37: onnxruntime-web(DEC-297, ORT 파일 6개)·pdfjs-dist(DEC-299). 모델은 여기서 다루지 않는다
// (web/tools/fetch-models.mjs → bench/r3/models/).
// 사용(저장소 루트): npm --prefix bench/r3 run vendor
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const r3 = path.resolve(here, "..", "..");
const lock = JSON.parse(fs.readFileSync(path.join(r3, "package-lock.json"), "utf8"));

// [패키지, [[원본 경로, 대상 이름] | [원본 폴더/, 대상 폴더/]]]
const PACKAGES = [
  ["docling.rs-wasm", [
    ["web/docling_wasm.js", "docling_wasm.js"],
    ["web/docling_wasm_bg.wasm", "docling_wasm_bg.wasm"],
    ["LICENSE", "LICENSE"],
    ["LICENSE-adobe-glyph-list.txt", "LICENSE-adobe-glyph-list.txt"],
  ]],
  ["onnxruntime-web", [
    // CPU(wasm EP): ort.wasm.min.mjs → ort-wasm-simd-threaded.{mjs,wasm}
    ["dist/ort.wasm.min.mjs", "ort.wasm.min.mjs"],
    ["dist/ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.mjs"],
    ["dist/ort-wasm-simd-threaded.wasm", "ort-wasm-simd-threaded.wasm"],
    // GPU(native WebGPU EP, JSEP 아님): ort.webgpu.min.mjs → ort-wasm-simd-threaded.asyncify.{mjs,wasm}
    ["dist/ort.webgpu.min.mjs", "ort.webgpu.min.mjs"],
    ["dist/ort-wasm-simd-threaded.asyncify.mjs", "ort-wasm-simd-threaded.asyncify.mjs"],
    ["dist/ort-wasm-simd-threaded.asyncify.wasm", "ort-wasm-simd-threaded.asyncify.wasm"],
  ]],
  ["pdfjs-dist", [
    ["build/pdf.min.mjs", "build/pdf.min.mjs"],
    ["build/pdf.worker.min.mjs", "build/pdf.worker.min.mjs"],
    ["cmaps/", "cmaps/"],
    ["standard_fonts/", "standard_fonts/"],
    ["wasm/", "wasm/"],
    ["iccs/", "iccs/"],
    ["LICENSE", "LICENSE"],
  ]],
];

function sha256(data) {
  return createHash("sha256").update(data).digest("hex");
}

function listFiles(dir) {
  const out = [];
  for (const e of fs.readdirSync(dir, { withFileTypes: true }).sort((a, b) => a.name.localeCompare(b.name))) {
    const p = path.join(dir, e.name);
    if (e.isDirectory()) out.push(...listFiles(p).map((n) => path.join(e.name, n)));
    else out.push(e.name);
  }
  return out;
}

const manifests = [];
for (const [name, entries] of PACKAGES) {
  const pkgDir = path.join(r3, "node_modules", name);
  const dest = path.join(r3, "web", "vendor", name);
  const pkg = JSON.parse(fs.readFileSync(path.join(pkgDir, "package.json"), "utf8"));
  const locked = lock.packages && lock.packages[`node_modules/${name}`];
  if (!locked || locked.version !== pkg.version) {
    console.error(`package-lock.json과 설치된 ${name} 버전이 다르다`);
    process.exit(1);
  }
  fs.rmSync(dest, { recursive: true, force: true });
  fs.mkdirSync(dest, { recursive: true });
  const files = [];
  const copy = (src, to) => {
    const data = fs.readFileSync(path.join(pkgDir, src));
    fs.mkdirSync(path.dirname(path.join(dest, to)), { recursive: true });
    fs.writeFileSync(path.join(dest, to), data);
    files.push({ name: to.split(path.sep).join("/"), source: `node_modules/${name}/${src.split(path.sep).join("/")}`,
      bytes: data.length, sha256: sha256(data) });
  };
  for (const [src, to] of entries) {
    if (src.endsWith("/")) {
      for (const rel of listFiles(path.join(pkgDir, src))) copy(path.join(src, rel), path.join(to, rel));
    } else {
      copy(src, to);
    }
  }
  const manifest = { package: pkg.name, version: pkg.version, license: pkg.license,
    repository: pkg.repository && (pkg.repository.url || pkg.repository), integrity: locked.integrity,
    resolved: locked.resolved, files };
  fs.writeFileSync(path.join(dest, "vendor.json"), JSON.stringify(manifest, null, 1) + "\n");
  manifests.push({ package: pkg.name, version: pkg.version, license: pkg.license, integrity: locked.integrity,
    files: files.length, bytes: files.reduce((s, f) => s + f.bytes, 0) });
}
console.log(JSON.stringify(manifests, null, 1));
