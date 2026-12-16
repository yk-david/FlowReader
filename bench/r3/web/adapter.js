// T36 형식 어댑터: docling.rs-wasm `to:"json"`(DoclingDocument, docling-core 스키마) → 제품 Block 형식.
// 제품 형식 정본: frontend/src/api/types.ts, ARCHITECTURE §4. 서버 어댑터(backend/app/parser/docling_adapter.py,
// backend/app/segments.py _build_blocks)와 같은 규칙을 따른다(라벨 매핑 DEC-021, bbox 좌상단 원점 0~1 DEC-008,
// blockId 쪽 안 순번·readingOrder 구간 순번 DEC-051, 그림 자산 p{쪽}f{번호} DEC-054).
// 이 모듈은 DOM을 쓰지 않는다(브라우저·Node 단위 테스트 공용).

/** 서버 어댑터 `_LABEL_KIND`와 같은 표. 여기 없는 라벨(table, formula, page_header, footnote, code 등)은 건너뛰고 센다. */
export const LABEL_KIND = Object.freeze({
  section_header: "heading",
  title: "heading",
  text: "paragraph",
  paragraph: "paragraph",
  list_item: "paragraph",
  caption: "caption",
  picture: "figure",
});

/** 엔진 오류 문구 → 제품 오류 코드. 원문은 `engineMessage`로 따로 남긴다. */
export function mapEngineError(message) {
  const m = String(message || "");
  if (/no embedded text layer/i.test(m)) return "no_text_layer";
  if (/outside the document|inverted|^pages:/i.test(m)) return "range_invalid";
  if (/not a readable PDF|damaged|could not be parsed/i.test(m)) return "corrupt_pdf";
  return "parse_failed";
}

export class RangeMismatch extends Error {
  constructor(detail) {
    super("range_mismatch");
    this.code = "range_mismatch";
    this.detail = detail;
  }
}

function round4(v) {
  return Math.round(Math.min(1, Math.max(0, v)) * 1e4) / 1e4;
}

/** 서버 `_norm_bbox`와 같은 식. 좌하단 원점(docling 기본)이면 y를 뒤집는다. */
export function normBbox(bbox, width, height) {
  if (!bbox || !width || !height) return null;
  const origin = String(bbox.coord_origin || "BOTTOMLEFT").toUpperCase();
  let y0;
  let y1;
  if (origin.includes("TOPLEFT")) {
    y0 = bbox.t / height;
    y1 = bbox.b / height;
  } else {
    y0 = (height - bbox.t) / height;
    y1 = (height - bbox.b) / height;
  }
  return [round4(bbox.l / width), round4(y0), round4(bbox.r / width), round4(y1)];
}

export function resolveRef(doc, ref) {
  const m = /^#\/(\w+)\/(\d+)$/.exec(String(ref || ""));
  if (!m) return null;
  const arr = doc[m[1]];
  return Array.isArray(arr) ? arr[Number(m[2])] || null : null;
}

/**
 * docling-core `iterate_items()` 기본값과 같은 순회: body 루트부터 깊이 우선, 그룹은 내보내지 않고 자식만 순회,
 * content_layer가 body가 아닌 항목은 내보내지 않음, 그림의 자식은 더 내려가지 않음(traverse_pictures=False).
 * T52(DEC-321) 예외: 내보낸 그림 바로 뒤에 그 그림의 **직속 자식** 중 라벨이 caption인 것만 엔진 children 순서대로
 * 내보낸다(docling.rs는 캡션을 그림 자식으로 둔다. 서버 Docling은 body 직속). 그 밖의 직속 자식(그림 안 글·그룹 등)은
 * 내보내지 않고 `stats.skippedPictureChildren`에 하나씩 센다(손자는 보지 않는다). 그림 자식도 같은 `seen`을 써서
 * 어느 항목이든 한 번만 다룬다(이미 본 항목은 내보내지도 세지도 않는다).
 */
export function* iterateItems(doc, stats = null) {
  const seen = new Set();
  function* pictureChildren(pic) {
    for (const c of pic.children || []) {
      const child = resolveRef(doc, c && c.$ref);
      if (!child || seen.has(child)) continue;
      seen.add(child);
      if (labelOf(child) === "caption" && (child.content_layer || "body") === "body") {
        yield child;
      } else if (stats) {
        stats.skippedPictureChildren = (stats.skippedPictureChildren || 0) + 1;
      }
    }
  }
  function* walk(node, isRoot) {
    if (!node || seen.has(node)) return;
    seen.add(node);
    const ref = String(node.self_ref || "");
    const isGroup = isRoot || ref.startsWith("#/groups/");
    const emitted = !isGroup && (node.content_layer || "body") === "body";
    if (emitted) yield node;
    if (!isRoot && ref.startsWith("#/pictures/")) {
      if (emitted) yield* pictureChildren(node);
      return;
    }
    for (const c of node.children || []) yield* walk(resolveRef(doc, c && c.$ref), false);
  }
  yield* walk(doc.body, true);
}

function labelOf(item) {
  return String((item && item.label) || "").split(".").pop().toLowerCase();
}

function b64ToBytes(b64) {
  if (typeof atob === "function") {
    const s = atob(b64);
    const out = new Uint8Array(s.length);
    for (let i = 0; i < s.length; i++) out[i] = s.charCodeAt(i);
    return out;
  }
  return new Uint8Array(Buffer.from(b64, "base64"));
}

export function pngSize(bytes) {
  const sig = [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a];
  if (!bytes || bytes.length < 24 || sig.some((v, i) => bytes[i] !== v)) return null;
  const dv = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  return [dv.getUint32(16), dv.getUint32(20)];
}

export async function sha256Hex(bytes) {
  const d = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(d), (b) => b.toString(16).padStart(2, "0")).join("");
}

/** 제품과 같은 문서 ID: 원본 바이트 SHA-256 앞 16자(backend/app/documents.py). */
export async function documentIdOf(bytes) {
  return (await sha256Hex(bytes)).slice(0, 16);
}

/** 엔진이 돌려준 쪽 목록(`pages` 키의 page_no, 원본 쪽 번호). */
export function enginePages(doc) {
  return Object.values(doc.pages || {})
    .map((p) => Number(p.page_no))
    .filter((n) => Number.isInteger(n))
    .sort((a, b) => a - b);
}

/**
 * DoclingDocument → {blocks, assets, inputPages, processedPages, noTextPages, provPages, skippedItems,
 * skippedPictureChildren}.
 * 엔진이 요청 구간 밖 쪽을 내면 RangeMismatch를 던진다(서버 어댑터의 ParseFailed와 같은 자리, 멈추고 보고).
 * 쪽 번호: docling.rs `pages:"A-B"` 출력의 page_no는 원본 쪽 번호다(6–10 요청 → 6..10). 서버처럼 임시 PDF 쪽을
 * 환산하지 않는다.
 */
export async function toSegment(doc, { documentId, start, end }) {
  const pages = enginePages(doc);
  const outside = pages.filter((p) => p < start || p > end);
  if (!pages.length || outside.length) {
    throw new RangeMismatch({ enginePages: pages, start, end });
  }
  const pageSize = new Map(Object.values(doc.pages || {}).map((p) => [Number(p.page_no), p.size || {}]));

  const raws = [];
  const assets = [];
  const figCount = new Map();
  let skipped = 0;
  const walkStats = { skippedPictureChildren: 0 };
  for (const item of iterateItems(doc, walkStats)) {
    const kind = LABEL_KIND[labelOf(item)];
    const prov = Array.isArray(item.prov) && item.prov.length ? item.prov[0] : null;
    if (!kind || !prov) {
      skipped += 1;
      continue;
    }
    let text = null;
    if (kind !== "figure") {
      text = String(item.text || "").trim();
      if (!text) {
        skipped += 1;
        continue;
      }
    }
    const page = Number(prov.page_no);
    const size = pageSize.get(page);
    const bbox = size ? normBbox(prov.bbox, size.width, size.height) : null;
    if (page < start || page > end || !pages.includes(page)) {
      throw new RangeMismatch({ enginePages: pages, itemPage: page, start, end });
    }
    if (!bbox) {
      skipped += 1;
      continue;
    }
    const raw = { page, kind, bbox, ref: item.self_ref };
    if (text !== null) {
      raw.text = text;
    } else {
      raw.captionRefs = (item.captions || []).map((c) => c && c.$ref).filter(Boolean);
      const k = figCount.get(page) || 0;
      figCount.set(page, k + 1);
      const uri = item.image && item.image.uri;
      const m = typeof uri === "string" ? /^data:image\/png;base64,(.*)$/.exec(uri) : null;
      if (m) {
        const bytes = b64ToBytes(m[1]);
        const wh = pngSize(bytes);
        const assetId = `p${page}f${k}`;
        assets.push({
          assetId,
          width: wh ? wh[0] : null,
          height: wh ? wh[1] : null,
          sha256: await sha256Hex(bytes),
        });
        raw.assetId = assetId;
      }
    }
    raws.push(raw);
  }

  // backend/app/segments.py _build_blocks와 같은 조립
  const perPage = new Map();
  const refToId = new Map();
  const blocks = raws.map((raw, i) => {
    const n = perPage.get(raw.page) || 0;
    perPage.set(raw.page, n + 1);
    const block = {
      blockId: `${documentId}:p${raw.page}:b${n}`,
      kind: raw.kind,
      readingOrder: i,
      page: raw.page,
      bbox: raw.bbox.slice(),
    };
    if (raw.text !== undefined) block.text = raw.text;
    if (raw.assetId) block.assetId = raw.assetId;
    if (raw.ref) refToId.set(raw.ref, block.blockId);
    return block;
  });
  const byId = new Map(blocks.map((b) => [b.blockId, b]));
  raws.forEach((raw, i) => {
    const block = blocks[i];
    if (block.kind !== "figure") return;
    for (const ref of raw.captionRefs || []) {
      const cid = refToId.get(ref);
      const cap = cid ? byId.get(cid) : null;
      if (cap && cap.kind === "caption" && !("figureBlockId" in cap)) {
        block.captionBlockId = cid;
        cap.figureBlockId = block.blockId;
        break;
      }
    }
  });

  // 텍스트층 없는 쪽: 엔진이 낸 쪽 중 글 항목(라벨·층 무관)의 출처가 하나도 없는 쪽
  const provPages = new Set();
  for (const t of doc.texts || []) {
    if (!String(t.text || "").trim()) continue;
    for (const p of t.prov || []) provPages.add(Number(p.page_no));
  }
  const noTextPages = pages.filter((p) => !provPages.has(p));

  return {
    blocks,
    assets,
    inputPages: pages.length,
    processedPages: pages,
    noTextPages,
    provPages: [...provPages].sort((a, b) => a - b),
    // 내지 않은 그림 직속 자식도 건너뜀에 더하고 따로 적는다(서버 skipped_items와 비교할 때 뺄 수 있게, DEC-321)
    skippedItems: skipped + walkStats.skippedPictureChildren,
    skippedPictureChildren: walkStats.skippedPictureChildren,
  };
}
