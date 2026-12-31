import { useT } from "../i18n";
import { rangeLabel } from "../reader/labels";
import { useSettings } from "../settings/SettingsContext";
import { ConvertNotice } from "../ui/OfflineNotices";
import type { LibraryEntry } from "./store";

interface Props {
  items: LibraryEntry[];
  busy: boolean; // 문서를 여는 중에는 열기·삭제를 막는다
  blockedId?: string; // 저장된 구간이 없어 오프라인에서 열지 못한 문서(T42)
  onOpen: (entry: LibraryEntry) => void;
  onDelete: (entry: LibraryEntry) => void;
}

/** 마지막 연 시각: 선택 언어 형식(ko-KR / en-US, 날짜 medium + 시각 short). 읽을 수 없는 값은 그대로. */
export function formatOpenedAt(iso: string, lang: "ko" | "en"): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return new Intl.DateTimeFormat(lang === "ko" ? "ko-KR" : "en-US", { dateStyle: "medium", timeStyle: "short" }).format(d);
}

/**
 * T26(R2-002, DEC-158): 이 기기에 저장된 PDF 목록. 최근에 연 순서. 항목마다 파일명(열기 버튼)·삭제 버튼과
 * "총 N쪽 · 준비: 1–10쪽 · 마지막으로 연 시각" 한 줄. 새 디자인 값 없이 기존 카드·목록·버튼 클래스만 쓴다(DEC-160).
 * 알림(삭제 완료 등)은 AppShell의 상태 알림 한 곳에서 한다(여기에는 role/aria-live 없음).
 */
export function LibraryList({ items, busy, blockedId, onOpen, onDelete }: Props) {
  const t = useT();
  const { settings } = useSettings();
  return (
    <div data-testid="library">
      <section className="open-card bookmark-panel" aria-labelledby="library-title">
        <h3 id="library-title" className="sheet-title" data-testid="library-title">
          {t("library.title")}
        </h3>
        {items.length === 0 ? (
          <p className="sheet-note" data-testid="library-empty">
            {t("library.empty")}
          </p>
        ) : (
          <ul data-testid="library-list">
            {items.map((e) => {
              const parts = [t("library.pages", { n: String(e.totalPages) })];
              if (e.ready.length) parts.push(t("library.ready", { ranges: e.ready.map((r) => rangeLabel(t, r.start, r.end)).join(", ") }));
              parts.push(t("library.lastOpened", { time: formatOpenedAt(e.lastOpenedAt, settings.lang) }));
              return (
                <li key={e.documentId} data-testid="library-item" data-document-id={e.documentId}>
                  <button type="button" className="bm-go" data-testid="library-open" aria-label={`${t("library.open")} · ${e.fileName}`} disabled={busy} onClick={() => onOpen(e)}>
                    {e.fileName}
                  </button>
                  <button type="button" data-testid="library-delete" aria-label={`${t("library.delete")} · ${e.fileName}`} disabled={busy} onClick={() => onDelete(e)}>
                    {t("library.delete")}
                  </button>
                  <p className="sheet-note" data-testid="library-meta">
                    {parts.join(" · ")}
                  </p>
                  {blockedId === e.documentId && <ConvertNotice kind="Segment" />}
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </div>
  );
}
