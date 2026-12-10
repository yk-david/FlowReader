import { useRef } from "react";
import { errorKey } from "../api/client";
import { useT } from "../i18n";
import { rangeLabel } from "../reader/labels";
import { PreparingIndicator } from "../reader/PreparingIndicator";
import type { Session } from "../reader/session";
import { ArrowIcon, BookArt, FileIcon } from "../ui/icons";

interface Props {
  session: Session;
  onPick: (file: File) => void;
}

/** 문서 열기 화면: 파일 선택, 총 쪽수, 첫 구간 상태, 오류와 다른 파일 선택 경로. */
export function OpenScreen({ session, onPick }: Props) {
  const t = useT();
  const input = useRef<HTMLInputElement>(null);
  const busy = session.phase === "uploading" || session.phase === "preparing";
  const failed = session.phase === "failed";
  const total = session.document?.totalPages;
  const end = total ? Math.min(5, total) : 5;

  return (
    <>
      <div className="open-art" aria-hidden="true">
        <BookArt />
      </div>
      <p className="open-desc">{t("screen.open.desc")}</p>
      <input
        ref={input}
        type="file"
        accept="application/pdf,.pdf"
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
        data-testid="file-input"
        onChange={(e) => {
          const f = e.target.files?.[0];
          e.target.value = ""; // 같은 파일을 다시 골라도 change가 일어나게 한다
          if (f) onPick(f);
        }}
      />
      <button type="button" className="btn-primary btn-wide" data-testid="choose-file" disabled={busy} onClick={() => input.current?.click()}>
        <FileIcon />
        <span>{failed ? t("open.chooseOther") : t("open.choose")}</span>
        <ArrowIcon />
      </button>
      {session.document && (
        <p data-testid="doc-info">
          <span data-testid="doc-name">{session.document.fileName}</span> · <span data-testid="total-pages">{t("open.total", { n: String(total) })}</span>
        </p>
      )}
      {session.phase === "uploading" && <PreparingIndicator testId="open-status" text={t("open.uploading")} />}
      {session.phase === "preparing" && <PreparingIndicator testId="open-status" text={t("segment.preparing", { range: rangeLabel(t, 1, end) })} />}
      {failed && session.errorCode && (
        <p data-testid="open-error" data-code={session.errorCode}>
          {t(errorKey(session.errorCode))}
        </p>
      )}
      <p className="open-notice" data-testid="open-retention-notice">
        {t("open.notice.retention")}
      </p>
    </>
  );
}
