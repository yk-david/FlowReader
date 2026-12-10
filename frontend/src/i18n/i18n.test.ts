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
  test("q_ui002_1 unit: translate substitutes variables", () => {
    expect(translate("en", "announce.screen", { name: "X" })).toBe("X screen");
  });
});
