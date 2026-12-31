// M: fetch는 가짜. 오류 코드 → 사전 키 매핑과 응답 해석.
import { describe, expect, test } from "vitest";
import { DICTS } from "../i18n";
import { ApiError, assetUrl, createApi, errorKey } from "./client";

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

describe("errorKey", () => {
  test("q_fr001_3 mock: every server error code the screen handles maps to its own ko/en text", () => {
    const codes = ["unsupported_file", "corrupt_pdf", "encrypted_pdf", "document_not_found", "range_invalid", "parse_failed", "no_text_layer", "network", "file_too_large"];
    const keys = codes.map(errorKey);
    expect(new Set(keys).size).toBe(codes.length);
    for (const k of keys) {
      expect(k).not.toBe("error.generic");
      expect(DICTS.ko[k].length).toBeGreaterThan(0);
      expect(DICTS.en[k]).not.toBe(DICTS.ko[k]);
    }
  });
  test("q_fr001_3 mock: unknown codes fall back to the generic text", () => {
    for (const c of ["internal_error", "not_found", "http_502", "whatever"]) expect(errorKey(c)).toBe("error.generic");
  });
});

test("q_r2_auth_1 mock: auth codes map to their own ko/en text", () => {
  expect(errorKey("auth_required")).toBe("error.auth_required");
  expect(errorKey("auth_failed")).toBe("auth.failed");
  for (const k of [errorKey("auth_required"), errorKey("auth_failed")]) expect(DICTS.en[k]).not.toBe(DICTS.ko[k]);
});

describe("api", () => {
  test("q_fr001_1 mock: upload posts multipart file to /api/documents and returns the Document", async () => {
    let seen: { url: string; init?: RequestInit } | null = null;
    const api = createApi((async (url: string, init?: RequestInit) => {
      seen = { url, init };
      return json(201, { documentId: "x", fileName: "a.pdf", totalPages: 11, parserVersion: "v" });
    }) as unknown as typeof fetch);
    const doc = await api.uploadDocument(new File(["%PDF"], "a.pdf"));
    expect(doc.totalPages).toBe(11);
    expect(seen!.url).toBe("/api/documents");
    expect(seen!.init?.method).toBe("POST");
    expect((seen!.init?.body as FormData).get("file")).toBeInstanceOf(File);
  });
  test("q_fr001_1 mock: segment request body is {startPage,endPage}", async () => {
    let seen: { url: string; init?: RequestInit } | null = null;
    const api = createApi((async (url: string, init?: RequestInit) => {
      seen = { url, init };
      return json(200, { status: "done", blocks: [] });
    }) as unknown as typeof fetch);
    await api.requestSegment("abc", 1, 5);
    expect(seen!.url).toBe("/api/documents/abc/segments");
    expect(JSON.parse(seen!.init!.body as string)).toEqual({ startPage: 1, endPage: 5 });
  });
  test("q_fr003_3 mock: t40_c17 re-reading sends cachedOnly:true and a not_cached answer is a value; an ordinary body has no cachedOnly key", async () => {
    const bodies: string[] = [];
    const miss = { documentId: "abc", startPage: 6, endPage: 10, status: "skipped", reason: "not_cached" };
    const api = createApi((async (_url: string, init?: RequestInit) => {
      bodies.push(init!.body as string);
      return json(200, miss);
    }) as unknown as typeof fetch);
    expect(await api.requestSegment("abc", 6, 10, true)).toEqual(miss);
    await api.requestSegment("abc", 6, 10);
    expect(bodies).toEqual(['{"startPage":6,"endPage":10,"cachedOnly":true}', '{"startPage":6,"endPage":10}']);
  });
  test("q_r3_prefetch_1 mock: prefetch uses the same endpoint with purpose and an abort signal; skipped is a normal answer", async () => {
    let seen: { url: string; init?: RequestInit } | null = null;
    const skipped = { documentId: "abc", startPage: 6, endPage: 10, status: "skipped", reason: "busy" };
    const api = createApi((async (url: string, init?: RequestInit) => {
      seen = { url, init };
      return json(200, skipped);
    }) as unknown as typeof fetch);
    const ctl = new AbortController();
    expect(await api.prefetchSegment!("abc", 6, 10, ctl.signal)).toEqual(skipped);
    expect(seen!.url).toBe("/api/documents/abc/segments");
    expect(JSON.parse(seen!.init!.body as string)).toEqual({ startPage: 6, endPage: 10, purpose: "prefetch" });
    expect(seen!.init!.signal).toBe(ctl.signal);
  });
  const failWith = async (res: Response | Error) => {
    const api = createApi((async () => {
      if (res instanceof Error) throw res;
      return res;
    }) as unknown as typeof fetch);
    return api.requestSegment("abc", 1, 5).then(
      () => null,
      (e) => (e as ApiError).code,
    );
  };
  test("q_fr001_3 mock: {error:{code}} bodies become ApiError(code) and the server message is not used", async () => {
    expect(await failWith(json(415, { error: { code: "unsupported_file", message: "English server text" } }))).toBe("unsupported_file");
    expect(await failWith(json(404, { error: { code: "document_not_found", message: "x" } }))).toBe("document_not_found");
  });
  test("q_fr001_3 mock: failed Segment bodies (422/500) carry their code; no_text_layer is not a success", async () => {
    const seg = (code: string) => ({ documentId: "abc", startPage: 1, endPage: 1, status: "failed", cacheHit: false, blocks: [], noTextPages: [], error: { code, message: "m" } });
    expect(await failWith(json(422, seg("no_text_layer")))).toBe("no_text_layer");
    expect(await failWith(json(500, seg("parse_failed")))).toBe("parse_failed");
  });
  test("q_fr001_3 mock: network failure, non-JSON error and failed status without error body", async () => {
    expect(await failWith(new TypeError("Failed to fetch"))).toBe("network");
    expect(await failWith(new Response("<html>", { status: 502 }))).toBe("http_502");
    expect(await failWith(json(200, { status: "failed" }))).toBe("parse_failed");
  });
  test("q_r2_auth_1 mock: GET /api/session returns {authRequired, authenticated}", async () => {
    let seen: { url: string; init?: RequestInit } | null = null;
    const api = createApi((async (url: string, init?: RequestInit) => {
      seen = { url, init };
      return json(200, { authRequired: true, authenticated: false });
    }) as unknown as typeof fetch);
    expect(await api.getSession!()).toEqual({ authRequired: true, authenticated: false });
    expect(seen!.url).toBe("/api/session");
    expect(seen!.init?.method ?? "GET").toBe("GET");
  });
  test("q_r2_auth_1 mock: POST /api/session sends {password}; 204 resolves, 401 auth_failed rejects", async () => {
    let seen: { url: string; init?: RequestInit } | null = null;
    let status = 204;
    const api = createApi((async (url: string, init?: RequestInit) => {
      seen = { url, init };
      return status === 204 ? new Response(null, { status: 204 }) : json(401, { error: { code: "auth_failed", message: "m" } });
    }) as unknown as typeof fetch);
    await expect(api.login!("pw-test")).resolves.toBeUndefined();
    expect(seen!.url).toBe("/api/session");
    expect(seen!.init?.method).toBe("POST");
    expect(JSON.parse(seen!.init!.body as string)).toEqual({ password: "pw-test" });
    status = 401;
    await expect(api.login!("x")).rejects.toMatchObject({ code: "auth_failed" });
  });
  test("q_r2_auth_1 mock: 401 auth_required on protected calls becomes ApiError(auth_required)", async () => {
    expect(await failWith(json(401, { error: { code: "auth_required", message: "m" } }))).toBe("auth_required");
  });
  test("q_r3_warm_1 mock: POST /api/warmup has no body, GET /api/warmup reads the state, a failed state is a value (not an error)", async () => {
    const seen: { url: string; init?: RequestInit }[] = [];
    const api = createApi((async (url: string, init?: RequestInit) => {
      seen.push({ url, init });
      return json(200, init?.method === "POST" ? { state: "warming", elapsedMs: null } : { state: "failed", elapsedMs: 12, converterBuilds: 0, events: [] });
    }) as unknown as typeof fetch);
    expect(await api.startWarmup!()).toEqual({ state: "warming", elapsedMs: null });
    expect((await api.getWarmup!()).state).toBe("failed");
    expect(seen.map((x) => [x.init?.method ?? "GET", x.url, x.init?.body])).toEqual([
      ["POST", "/api/warmup", undefined],
      ["GET", "/api/warmup", undefined],
    ]);
  });
  test("q_fr002_3 mock: asset url", () => {
    expect(assetUrl("abc", "p2f0")).toBe("/api/documents/abc/assets/p2f0");
  });
});
