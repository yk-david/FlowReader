import { useT } from "../i18n";
import { rangeLabel } from "./labels";
import { PreparingIndicator } from "./PreparingIndicator";
import type { Segment } from "../api/types";
import { ConvertNotice } from "../ui/OfflineNotices";
import { nextRange, pendingSlots, readyRanges, slots, type Range, type Session } from "./session";

interface Props {
  session: Session;
  readPage: number; // 읽은 위치(뷰포트 상단 블록의 쪽)
  onRequest: (start: number, end: number, scroll: boolean) => void;
  blocked?: boolean; // 오프라인이라 이 패널에서 누른 요청을 보내지 않음(T42)
}

/** 남은 쪽 수(DR-06 §4, DEC-213 (c)): 총 쪽수 − 준비된 구간들이 덮는 쪽의 합집합 크기. 같은 구간이 겹쳐도 한 번만 세고, 0 아래로 내려가지 않는다. */
export function remainingPages(segments: Segment[], total: number): number {
  const ready = new Set<number>();
  for (const g of segments) for (let p = g.startPage; p <= g.endPage; p++) ready.add(p);
  return Math.max(0, total - ready.size);
}

/** 다음 구간이 없을 때의 글자(DEC-159 (6)): 미준비 창이 하나도 없으면 기존 "마지막 구간까지 준비", 앞쪽에만 남았으면 "뒤쪽 구간 모두 준비". */
export function noNextKey(segments: Segment[], total: number): "segment.allReady" | "segment.allAfterReady" {
  return pendingSlots(segments, total).length === 0 ? "segment.allReady" : "segment.allAfterReady";
}

/** 본문 끝 인라인 구간 카드(DEC-070·071, T23 D-4): 준비된 범위·읽은 위치·요청 대기·실패/다시 시도, 다음 구간 읽기, 대기 표시 자리(DEC-081). 구간 이동은 시트의 칩(SegmentChips). 상태는 색이 아닌 글자. */
export function SegmentPanel({ session, readPage, onRequest, blocked = false }: Props) {
  const t = useT();
  const total = session.document?.totalPages ?? 0;
  const { segments, more } = session;
  const loading = more?.state === "loading";
  const next = nextRange(segments, total, readPage);
  const remaining = remainingPages(segments, total);
  const label = (r: Range) => rangeLabel(t, r.start, r.end);

  return (
    <section className="segment-panel" data-testid="segment-panel" aria-label={t("segment.panel.aria")}>
      <p data-testid="segment-status">
        {readyRanges(segments)
          .map((r) => t("segment.done", { range: label(r) }))
          .join(", ")}
      </p>
      {/* DR-06 §4(DEC-212·213): 읽은 위치와 남은 쪽 수를 한 줄로. 구분자는 보조기기에서 읽지 않는다. 남은 쪽이 1이면 단수 문구(DEC-214). */}
      <p className="seg-summary">
        <span data-testid="reading-position">{t("segment.positionShort", { page: String(readPage) })}</span>
        {remaining > 0 && (
          <>
            <span aria-hidden="true">{" · "}</span>
            <span data-testid="segment-pending">{remaining === 1 ? t("segment.pendingSummaryOne") : t("segment.pendingSummary", { count: String(remaining) })}</span>
          </>
        )}
      </p>
      {more && more.state === "failed" && (
        <div data-testid="segment-more-error" data-code={more.errorCode ?? undefined}>
          <p>{t("segment.failedMore", { range: label(more) })}</p>
          <button type="button" data-testid="segment-retry" onClick={() => onRequest(more.start, more.end, false)}>
            {t("segment.retry", { range: label(more) })}
          </button>
        </div>
      )}
      {next ? (
        <button type="button" className="btn-primary" data-testid="next-segment" disabled={loading} onClick={() => onRequest(next.start, next.end, false)}>
          {t("segment.next", { range: label(next) })}
        </button>
      ) : (
        <p data-testid="segment-all-ready">{t(noNextKey(segments, total))}</p>
      )}
      {blocked && <ConvertNotice kind="Segment" />}
      {/* 패널 끝 슬롯은 표시 유무와 무관하게 자리를 예약한다(DEC-081). 비어 있으면 숨김 처리. */}
      <div className="panel-end-slot" data-testid="segment-end-slot" aria-hidden={more && more.state === "loading" ? undefined : "true"}>
        {more && more.state === "loading" && <PreparingIndicator testId="segment-more-status" text={t("segment.preparing", { range: label(more) })} />}
      </div>
    </section>
  );
}

/**
 * 구간 시트(DR-03 §4 ①, T23): 3열 칩 그리드 + 다음 구간 버튼. 칩 하나 = 5쪽 구간 칸 하나, 상태 글자를 함께 보인다.
 * 칩을 누르면 기존 "구간 선택 → 이동"과 같은 요청·스크롤을 한 번에 한다(D-5). 다음 구간은 인라인 `next-segment`와 같은 요청(D-4).
 */
export function SegmentChips({ session, readPage, onMove, onNext, blocked = false }: { session: Session; readPage: number; onMove: (start: number, end: number) => void; onNext: (start: number, end: number) => void; blocked?: boolean }) {
  const t = useT();
  const total = session.document?.totalPages ?? 0;
  const { segments, more } = session;
  const loading = more?.state === "loading";
  const next = nextRange(segments, total, readPage);
  const ready = new Set(segments.map((g) => g.startPage));
  return (
    <div className="seg-sheet" role="group" aria-label={t("segment.move.aria")}>
      <div className="seg-chips">
        {slots(total).map((r) => {
          const state = ready.has(r.start) ? "ready" : "pending";
          return (
            <button key={r.start} type="button" className="seg-chip" data-testid="segment-chip" data-start={r.start} data-state={state} disabled={loading} onClick={() => onMove(r.start, r.end)}>
              <span className="seg-chip-range">{rangeLabel(t, r.start, r.end)}</span>
              <span className="seg-chip-state">{t(state === "ready" ? "segment.state.ready" : "segment.state.pending")}</span>
            </button>
          );
        })}
      </div>
      {next ? (
        <button type="button" className="btn-primary btn-wide" data-testid="sheet-next-segment" disabled={loading} onClick={() => onNext(next.start, next.end)}>
          {t("segment.next", { range: rangeLabel(t, next.start, next.end) })}
        </button>
      ) : (
        <p className="sheet-note">{t(noNextKey(segments, total))}</p>
      )}
      {blocked && <ConvertNotice kind="Segment" reveal />}
    </div>
  );
}
