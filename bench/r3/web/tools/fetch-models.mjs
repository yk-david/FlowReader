// T37: Heron 레이아웃 모델(INT8·FP32)과 고지 파일을 고정 스냅샷에서 한 번 받아 SHA-256을 검증한다(DEC-298).
// 받는 곳: docling.rs GitHub 릴리스 `models-v1-df257987d1fc`(바이트가 바뀌지 않는 스냅샷, Apache-2.0).
// 두는 곳: bench/r3/models/(Git 제외). 벤치 페이지는 이 파일을 같은 출처 `/models/`로만 읽는다(외부 CDN 0).
// 사용(저장소 루트): node bench/r3/web/tools/fetch-models.mjs [--only int8|fp32|notices] [--check]
//   --check: 내려받지 않고 이미 있는 파일의 크기·SHA-256만 대조한다(exit 0 일치, 1 불일치·없음).
// 사용자 기기 자동 내려받기와 무관하다: 이것은 개발자가 한 번 돌리는 스크립트다(PRD3 K8, 페이지는 버튼을 눌러야 받는다).
import { createHash } from "node:crypto";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const SNAPSHOT = "models-v1-df257987d1fc";
export const BASE_URL = `https://github.com/docling-project/docling.rs/releases/download/${SNAPSHOT}/`;
// 모델 두 개는 승인 목록(DEC-298)의 고정 해시·크기로 검증한다. 고지 파일 세 개는 받은 뒤 해시를 기록만 한다.
export const FILES = [
  { name: "layout_heron_int8.onnx", group: "int8", bytes: 68695321,
    sha256: "c6d2a3a6db5ce6b2b7565195bceab58ef0b53389413323588e4038dcd90c70be" },
  { name: "layout_heron.onnx", group: "fp32", bytes: 172208540,
    sha256: "2150792a080e2f63894cc6f0d4208a6d531c191d4804b8f35a694ca455874680" },
  { name: "SHA256SUMS", group: "notices" },
  { name: "MODELS_NOTICE.md", group: "notices" },
  { name: "LICENSE-Apache-2.0.txt", group: "notices" },
];

const here = path.dirname(fileURLToPath(import.meta.url));
const MODELS = path.resolve(here, "..", "..", "models");

function sha256File(p) {
  const h = createHash("sha256");
  const fd = fs.openSync(p, "r");
  const buf = Buffer.allocUnsafe(1 << 20);
  try {
    for (;;) {
      const n = fs.readSync(fd, buf, 0, buf.length, null);
      if (!n) break;
      h.update(buf.subarray(0, n));
    }
  } finally {
    fs.closeSync(fd);
  }
  return h.digest("hex");
}

/** SHA256SUMS 본문("<hex>  <name>" 줄)에서 이름 → 해시. */
export function parseSums(text) {
  const out = {};
  for (const line of String(text).split(/\r?\n/)) {
    const m = line.trim().match(/^([0-9a-f]{64})\s+\*?(.+)$/i);
    if (m) out[m[2].trim()] = m[1].toLowerCase();
  }
  return out;
}

function verify(f, p) {
  if (!fs.existsSync(p)) return { ok: false, reason: "missing" };
  const bytes = fs.statSync(p).size;
  const sha256 = sha256File(p);
  if (f.bytes !== undefined && bytes !== f.bytes) return { ok: false, reason: `size ${bytes} != ${f.bytes}`, bytes, sha256 };
  if (f.sha256 && sha256 !== f.sha256) return { ok: false, reason: "sha256 mismatch", bytes, sha256 };
  return { ok: true, bytes, sha256 };
}

async function download(f, dest) {
  const url = BASE_URL + f.name;
  const tmp = `${dest}.part`;
  const resp = await fetch(url, { redirect: "follow" });
  if (!resp.ok || !resp.body) throw new Error(`${f.name}: HTTP ${resp.status}`);
  const out = fs.createWriteStream(tmp);
  const h = createHash("sha256");
  let n = 0;
  for await (const chunk of resp.body) {
    h.update(chunk);
    n += chunk.length;
    if (!out.write(chunk)) await new Promise((r) => out.once("drain", r));
  }
  await new Promise((r, j) => out.end((e) => (e ? j(e) : r())));
  const sha256 = h.digest("hex");
  if ((f.bytes !== undefined && n !== f.bytes) || (f.sha256 && sha256 !== f.sha256)) {
    fs.rmSync(tmp, { force: true });
    throw new Error(`${f.name}: 검증 실패 bytes=${n} sha256=${sha256}`);
  }
  fs.renameSync(tmp, dest);
  return { url, bytes: n, sha256 };
}

async function main(argv) {
  const only = argv.includes("--only") ? argv[argv.indexOf("--only") + 1] : null;
  const checkOnly = argv.includes("--check");
  fs.mkdirSync(MODELS, { recursive: true });
  const rows = [];
  let bad = 0;
  for (const f of FILES) {
    if (only && f.group !== only) continue;
    const p = path.join(MODELS, f.name);
    let v = verify(f, p);
    if (!v.ok && !checkOnly) {
      await download(f, p);
      v = verify(f, p);
    }
    if (!v.ok) bad += 1;
    rows.push({ name: f.name, group: f.group, ok: v.ok, reason: v.reason || null, bytes: v.bytes ?? null,
      sha256: v.sha256 ?? null, expectedSha256: f.sha256 || null, source: BASE_URL + f.name });
  }
  // 받은 SHA256SUMS가 있으면 모델 해시를 그 목록과도 대조한다(상류 목록과 승인 값이 같은지).
  const sumsPath = path.join(MODELS, "SHA256SUMS");
  let sums = null;
  if (fs.existsSync(sumsPath)) {
    sums = parseSums(fs.readFileSync(sumsPath, "utf8"));
    // 스냅샷 이름의 접미사는 SHA256SUMS 자체의 SHA-256 앞 12자다(바뀌지 않는 스냅샷 확인).
    const sumsRow = rows.find((r) => r.name === "SHA256SUMS");
    const sumsSha = sumsRow ? sumsRow.sha256 : sha256File(sumsPath);
    if (!sumsSha || !SNAPSHOT.endsWith(sumsSha.slice(0, 12))) {
      bad += 1;
      if (sumsRow) {
        sumsRow.ok = false;
        sumsRow.reason = "SHA256SUMS 해시가 스냅샷 이름과 다르다";
      }
    }
    for (const r of rows) {
      if (r.expectedSha256 && sums[r.name] && sums[r.name] !== r.expectedSha256) {
        r.ok = false;
        r.reason = "SHA256SUMS 목록과 승인 해시가 다르다";
        bad += 1;
      }
      r.inSha256Sums = sums[r.name] ? sums[r.name] === r.sha256 : null;
    }
  }
  const manifest = { snapshot: SNAPSHOT, baseUrl: BASE_URL, license: "Apache-2.0 (MODELS_NOTICE.md)", files: rows };
  if (!checkOnly) fs.writeFileSync(path.join(MODELS, "fetch-manifest.json"), JSON.stringify(manifest, null, 1) + "\n");
  console.log(JSON.stringify(manifest, null, 1));
  return bad ? 1 : 0;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).then((c) => process.exit(c), (e) => {
    console.error(String((e && e.message) || e));
    process.exit(1);
  });
}
