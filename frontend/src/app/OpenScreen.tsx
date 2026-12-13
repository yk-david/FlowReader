import { useRef } from "react";
import { errorKey } from "../api/client";
import { useT } from "../i18n";
import { LibraryList } from "../library/LibraryList";
import type { LibraryEntry } from "../library/store";
import { rangeLabel } from "../reader/labels";
import { PreparingIndicator } from "../reader/PreparingIndicator";
import type { Session } from "../reader/session";
import { ArrowIcon, FileIcon, ReflowArt } from "../ui/icons";

/** T26: 이 기기에 저장된 PDF 목록. 저장 기능이 꺼진 환경(IndexedDB 없음)에서는 넘기지 않는다(목록·기기 저장 안내 없음). */
export interface LibraryProps {
  items: LibraryEntry[] | null; // null = 그리지 않음(아직 읽는 중이거나 비어 있음)
  onOpen: (entry: LibraryEntry) => void;
  onDelete: (entry: LibraryEntry) => void;
}

interface Props {
  session: Session;
  onPick: (file: File) => void;
  library?: LibraryProps;
}

/**
 * 문서 열기 화면: 파일 선택, 총 쪽수, 첫 구간 상태, 오류와 다른 파일 선택 경로.
 * DR-03 §4: 수직 균형 컨테이너 안 히어로 카드(삽화·헤드라인·설명·주 버튼·사전 안내 칩) + 아래 보관 안내 박스. 드래그&드롭 없음(DEC-137).
 */
export function OpenScreen({ session, onPick, library }: Props) {
  const t = useT();
  const input = useRef<HTMLInputElement>(null);
  const busy = session.phase === "uploading" || session.phase === "preparing";
  const failed = session.phase === "failed";
  const total = session.document?.totalPages;
  const end = total ? Math.min(5, total) : 5;

  return (
    <div className="open-stage">
      <div className="open-card">
        <div className="open-art" aria-hidden="true">
          <ReflowArt />
        </div>
        <p className="open-headline">{t("open.headline")}</p>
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
        <button type="button" className="btn-primary btn-wide open-cta" data-testid="choose-file" disabled={busy} onClick={() => input.current?.click()}>
          <FileIcon />
          <span>{failed ? t("open.chooseOther") : t("open.choose")}</span>
          <ArrowIcon />
        </button>
        <ul className="open-chips" data-testid="open-chips">
          <li className="chip" data-testid="open-chip-limit">{t("open.chip.limit")}</li>
          <li className="chip" data-testid="open-chip-chunk">{t("open.chip.chunk")}</li>
        </ul>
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
      </div>
      {/* T26: 파일 선택 카드 아래 저장 목록(DEC-158 (3)) */}
      {library && library.items && <LibraryList items={library.items} busy={busy} onOpen={library.onOpen} onDelete={library.onDelete} />}
      <div className="open-notice-box">
        {/* T26: 기기 저장 안내(DEC-158 (8)). 보관 안내 박스 안, 보관 안내 앞. 알림 영역 아님(role·aria-live 없음) */}
        {library && (
          <p className="open-notice" data-testid="open-device-notice">
            {t("open.notice.device")}
          </p>
        )}
        <p className="open-notice" data-testid="open-retention-notice">
          {t("open.notice.retention")}
        </p>
      </div>
      {/* T32(DEC-218 (6)·DEC-231 (다)): 홈 화면 앱 저장소·로그인 분리 안내. 보관 안내 상자 밖 바로 아래, standalone 여부와 무관하게 항상.
          글자는 기존 .open-notice, 상자와의 간격은 .open-stage의 기존 gap(14px). 알림 영역 아님 */}
      <p className="open-notice" data-testid="open-homescreen-notice">
        {t("open.notice.homeScreen")}
      </p>
    </div>
  );
}
