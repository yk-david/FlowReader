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
  test("dr03_t23_k15 unit: T23 keys are the DR-03 §7 text (+ DEC-151 Q-A) in ko and en", () => {
    const want: Record<string, [string, string]> = {
      "dock.segments": ["구간·이동", "Segments"],
      "dock.bookmarks": ["북마크 {n}", "Bookmarks {n}"],
      "dock.bookmarksSub": ["목록", "List"],
      "dock.original": ["원본", "Original"],
      "dock.originalSub": ["현재 쪽", "Current page"],
      "dock.settings": ["설정", "Display"],
      "dock.miniMenu": ["{page} / {total}쪽 · 메뉴", "p.{page}/{total} · Menu"],
      "dock.miniMenuAria": ["현재 {page}쪽, 메뉴 열기", "Page {page}, open menu"],
      "sheet.close": ["닫기", "Close"],
      "sheet.done": ["완료", "Done"],
      "sheet.reset": ["초기화", "Reset"],
      "bookmark.guide": ["본문 문단의 글자를 선택하면 하단 막대에서 북마크를 추가할 수 있어요.", "Select any paragraph text to add a bookmark from the bottom bar."],
      "bookmark.markedBadge": ["북마크됨", "Bookmarked"],
      "dock.pageOf": ["{page}/{total}쪽", "p.{page}/{total}"],
      "dock.settingsGlyph": ["가", "Aa"],
    };
    for (const [k, [ko, en]] of Object.entries(want)) {
      expect(DICTS.ko[k as keyof typeof DICTS.ko], k).toBe(ko);
      expect(DICTS.en[k as keyof typeof DICTS.en], k).toBe(en);
    }
  });
  test("t30_k15 unit: DR-05 §7 lightbox keys (7 pairs) in ko and en", () => {
    const want: Record<string, [string, string]> = {
      "lightbox.aria": ["그림 크게 보기", "Image viewer"],
      "lightbox.openAria": ["{page}쪽 그림 크게 보기", "Enlarge figure on page {page}"],
      "lightbox.close": ["닫기", "Close"],
      "lightbox.prev": ["이전 그림", "Previous figure"],
      "lightbox.next": ["다음 그림", "Next figure"],
      "lightbox.zoomAria": ["확대 배율 {zoom}% (눌러서 변경)", "Zoom {zoom}% (press to change)"],
      "lightbox.originalShort": ["원본 {page}쪽", "Original p.{page}"],
    };
    for (const [k, [ko, en]] of Object.entries(want)) {
      expect(DICTS.ko[k as keyof typeof DICTS.ko], k).toBe(ko);
      expect(DICTS.en[k as keyof typeof DICTS.en], k).toBe(en);
    }
    expect(Object.keys(DICTS.ko).filter((k) => k.startsWith("lightbox.")).sort()).toEqual(Object.keys(want).sort());
  });
  test("t31_k9 unit: DR-06 §7 segment summary keys (3 pairs, DEC-214) in ko and en; old keys kept", () => {
    const want: Record<string, [string, string]> = {
      "segment.positionShort": ["읽은 위치 {page}쪽", "Reading p.{page}"],
      "segment.pendingSummary": ["남은 {count}쪽은 필요할 때 준비", "{count} more pages load on demand"],
      "segment.pendingSummaryOne": ["남은 1쪽은 필요할 때 준비", "1 more page loads on demand"],
    };
    for (const [k, [ko, en]] of Object.entries(want)) {
      expect(DICTS.ko[k as keyof typeof DICTS.ko], k).toBe(ko);
      expect(DICTS.en[k as keyof typeof DICTS.en], k).toBe(en);
    }
    expect(DICTS.ko["segment.position"]).toBe("읽은 위치: {page}쪽");
    expect(DICTS.ko["segment.pending"]).toBe("요청 대기: {ranges}");
    expect(DICTS.en["segment.position"]).toBe("Reading position: page {page}");
    expect(DICTS.en["segment.pending"]).toBe("Waiting for request: {ranges}");
  });
  test("q_ui002_1 unit: translate substitutes variables", () => {
    expect(translate("en", "announce.screen", { name: "X" })).toBe("X screen");
  });
});
