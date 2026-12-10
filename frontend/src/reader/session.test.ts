// M: 상태 전이(준비 중 → 완료/실패)
import { describe, expect, test } from "vitest";
import { DOC, segmentFixture } from "../fixtures";
import { INITIAL, reduce } from "./session";

const file = new File(["x"], "a.pdf");

describe("session reducer", () => {
  test("q_fr001_1 mock: idle -> uploading -> preparing -> ready keeps the File and the segment", () => {
    let s = reduce(INITIAL, { type: "pick", file });
    expect(s.phase).toBe("uploading");
    s = reduce(s, { type: "uploaded", document: DOC });
    expect(s.phase).toBe("preparing");
    expect(s.document?.totalPages).toBe(11);
    s = reduce(s, { type: "segment", segment: segmentFixture() });
    expect(s.phase).toBe("ready");
    expect(s.file).toBe(file);
    expect(s.errorCode).toBeNull();
  });
  test("q_fr001_3 mock: failure in either step ends in failed with a code and no segment", () => {
    const up = reduce(reduce(INITIAL, { type: "pick", file }), { type: "failed", code: "encrypted_pdf" });
    expect(up).toMatchObject({ phase: "failed", errorCode: "encrypted_pdf", segment: null });
    const prep = reduce(reduce(reduce(INITIAL, { type: "pick", file }), { type: "uploaded", document: DOC }), { type: "failed", code: "no_text_layer" });
    expect(prep).toMatchObject({ phase: "failed", errorCode: "no_text_layer", segment: null });
    expect(prep.document).toEqual(DOC);
  });
  test("q_fr001_3 mock: a new pick clears the earlier document, segment and error", () => {
    const failed = reduce(reduce(INITIAL, { type: "pick", file }), { type: "failed", code: "corrupt_pdf" });
    expect(reduce(failed, { type: "pick", file })).toMatchObject({ phase: "uploading", document: null, segment: null, errorCode: null });
  });
  test("q_fr001_1 mock: late results in the wrong phase are ignored", () => {
    expect(reduce(INITIAL, { type: "segment", segment: segmentFixture() })).toBe(INITIAL);
    expect(reduce(INITIAL, { type: "uploaded", document: DOC })).toBe(INITIAL);
  });
});
