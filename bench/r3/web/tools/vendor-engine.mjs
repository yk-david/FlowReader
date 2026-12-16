// node_modules/docling.rs-wasm/web → bench/r3/web/vendor/docling.rs-wasm/ 복사(내려받기 0).
// serve.py는 bench/r3/web/만 내보내므로 엔진 파일을 이 아래에 둔다. vendor/는 Git에 넣지 않는다.
// 사용(저장소 루트): npm --prefix bench/r3 run vendor
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const r3 = path.resolve(here, "..", "..");
const pkgDir = path.join(r3, "node_modules", "docling.rs-wasm");
const dest = path.join(r3, "web", "vendor", "docling.rs-wasm");
const FILES = [
  ["web/docling_wasm.js", "docling_wasm.js"],
  ["web/docling_wasm_bg.wasm", "docling_wasm_bg.wasm"],
  ["LICENSE", "LICENSE"],
  ["LICENSE-adobe-glyph-list.txt", "LICENSE-adobe-glyph-list.txt"],
];

const pkg = JSON.parse(fs.readFileSync(path.join(pkgDir, "package.json"), "utf8"));
const lock = JSON.parse(fs.readFileSync(path.join(r3, "package-lock.json"), "utf8"));
const locked = lock.packages && lock.packages["node_modules/docling.rs-wasm"];
if (!locked || locked.version !== pkg.version) {
  console.error("package-lock.json과 설치된 docling.rs-wasm 버전이 다르다");
  process.exit(1);
}
fs.rmSync(dest, { recursive: true, force: true });
fs.mkdirSync(dest, { recursive: true });
const files = [];
for (const [src, name] of FILES) {
  const data = fs.readFileSync(path.join(pkgDir, src));
  fs.writeFileSync(path.join(dest, name), data);
  files.push({ name, source: `node_modules/docling.rs-wasm/${src}`, bytes: data.length,
    sha256: createHash("sha256").update(data).digest("hex") });
}
const manifest = { package: pkg.name, version: pkg.version, license: pkg.license,
  repository: pkg.repository && pkg.repository.url, integrity: locked.integrity, resolved: locked.resolved, files };
fs.writeFileSync(path.join(dest, "vendor.json"), JSON.stringify(manifest, null, 1) + "\n");
console.log(JSON.stringify(manifest, null, 1));
