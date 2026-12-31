import { useId, type CSSProperties } from "react";
import { useT } from "../i18n";
import { ConvertNotice } from "../ui/OfflineNotices";
import type { SearchHit, SearchResult } from "./search";

/** 검색 시트 상태(AppShell이 들고 있다: 알림 1곳·언어 전환 때 다시 계산). */
export type SearchState =
  | { status: "idle" }
  | { status: "short" }
  | { status: "searching" }
  | { status: "done"; result: SearchResult; previewFailed: boolean };

// 입력 칸 모양은 기존 `.segment-panel select` 규칙과 같은 값·토큰만 쓴다(DEC-160, 새 값 0, DEC-239).
// 예외: 글자 크기 16px — iOS Safari는 16px 미만 입력에 포커스하면 화면을 확대한다(T27 재작업 1, viewport 확대 제한은 쓰지 않음)
const INPUT_STYLE: CSSProperties = {
  boxSizing: "border-box", width: "100%", maxWidth: "100%", minHeight: 44, padding: "0 12px", fontFamily: "var(--ui)", fontSize: 16,
  background: "var(--surface)", color: "var(--fg)", border: "1px solid var(--border-strong)", borderRadius: 8,
};
const FORM_STYLE: CSSProperties = { display: "flex", flexWrap: "wrap", gap: 8, margin: 0 };

/** 결과 하나를 가리키는 값(목록 key, 오프라인 안내 자리). */
export const hitKey = (h: SearchHit) => `${h.kind}-${h.blockId ?? h.page}`;

/** 검색 상태 글자(시트 안 표시와 상태 알림이 같은 문구를 쓴다). */
export function searchStatusText(t: ReturnType<typeof useT>, s: SearchState): string {
  if (s.status === "short") return t("search.tooShort");
  if (s.status === "searching") return t("search.searching");
  if (s.status !== "done") return "";
  const { exact, preview, moreExact, morePreview } = s.result;
  const parts = [exact.length + preview.length === 0 ? t("search.none") : t("search.resultCount", { exact: String(exact.length), preview: String(preview.length) })];
  if (moreExact || morePreview) parts.push(t("search.more"));
  if (s.previewFailed) parts.push(t("search.previewFailed"));
  return parts.join(" ");
}

/**
 * 본문 검색 시트 내용(T27, DEC-149·159·160). T23 `BottomSheet` 안에 놓인다. 기존 클래스만 쓴다
 * (목록 `.bookmark-panel`·`.bm-go`, 라벨 `.rs-label`, 안내 `.sheet-note`, 실행 `.btn-primary`).
 * 결과는 정확 결과(쪽 순) 다음 미리보기(근사치, 쪽 순). 항목마다 종류 글자·쪽 번호·문맥.
 */
export function SearchSheet({ query, state, busy, onQuery, onSubmit, onPick, blockedHit }: { query: string; state: SearchState; busy: boolean; onQuery: (q: string) => void; onSubmit: (q: string) => void; onPick: (hit: SearchHit) => void; blockedHit?: string }) {
  const t = useT();
  const id = useId();
  const status = searchStatusText(t, state);
  const hits = state.status === "done" ? [...state.result.exact, ...state.result.preview] : [];
  return (
    <section className="bookmark-panel" data-testid="search-panel" aria-label={t("search.open")}>
      <form
        role="search"
        style={FORM_STYLE}
        onSubmit={(e) => {
          e.preventDefault();
          onSubmit(query);
        }}
      >
        <label className="rs-label" htmlFor={id} style={{ flex: "1 1 100%" }}>
          {t("search.label")}
        </label>
        <input id={id} type="search" data-testid="search-input" value={query} autoComplete="off" enterKeyHint="search" style={{ ...INPUT_STYLE, flex: "1 1 10em", width: "auto", minWidth: 0 }} onChange={(e) => onQuery(e.target.value)} />
        <button type="submit" className="btn-primary" data-testid="search-submit" disabled={state.status === "searching"}>
          {t("search.submit")}
        </button>
      </form>
      {status && (
        <p className="sheet-note" data-testid="search-status">
          {status}
        </p>
      )}
      {hits.length > 0 && (
        <ul data-testid="search-results">
          {hits.map((h) => (
            <li key={hitKey(h)} data-testid="search-result" data-kind={h.kind} data-page={h.page} data-for-block={h.blockId ?? undefined}>
              <button type="button" className="bm-go" data-testid="search-go" disabled={busy} onClick={() => onPick(h)}>
                {t("search.item", { kind: t(h.kind === "exact" ? "search.exact" : "search.preview"), page: String(h.page), context: h.context })}
              </button>
              {blockedHit === hitKey(h) && <ConvertNotice kind="Segment" reveal />}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
