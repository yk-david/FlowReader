import { describe, expect, test } from "vitest";
import { DICTS, translate } from "./index";

describe("dictionary", () => {
  test("q_ui002_1 unit: ko and en have the identical key set", () => {
    expect(Object.keys(DICTS.en).sort()).toEqual(Object.keys(DICTS.ko).sort());
  });
  test("q_ui002_1 unit: no empty entries, placeholders match across languages", () => {
    for (const k of Object.keys(DICTS.ko) as (keyof typeof DICTS.ko)[]) {
      expect(DICTS.ko[k].length).toBeGreaterThan(0);
      expect(DICTS.en[k].length).toBeGreaterThan(0);
      expect(DICTS.en[k].match(/\{\w+\}/g) ?? []).toEqual(DICTS.ko[k].match(/\{\w+\}/g) ?? []);
    }
  });
  test("q_r2_auth_1 unit: T25 auth keys exist in ko and en", () => {
    for (const k of ["auth.title", "auth.label", "auth.submit", "auth.failed", "auth.required", "error.auth_required"] as const) {
      expect(DICTS.ko[k].length).toBeGreaterThan(0);
      expect(DICTS.en[k].length).toBeGreaterThan(0);
    }
  });
  test("q_ui_notice_1 unit: retention notice is the DEC-156 text", () => {
    expect(DICTS.ko["open.notice.retention"]).toBe("올린 PDF와 변환 결과는 읽는 동안에만 서버에 임시로 보관됩니다. 마지막으로 사용한 뒤 30분이 지나거나 서버가 쉬는 상태가 되면 삭제됩니다.");
    expect(DICTS.en["open.notice.retention"]).toBe("Uploaded PDFs and converted text are kept on the server only while you read. They are deleted 30 minutes after last use, or when the server goes to sleep.");
  });
  test("q_ui002_1 unit: translate substitutes variables", () => {
    expect(translate("en", "announce.screen", { name: "X" })).toBe("X screen");
  });
});
