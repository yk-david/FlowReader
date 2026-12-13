import { useEffect, useLayoutEffect, useRef, type ReactNode } from "react";
import { useT } from "../i18n";
import { CloseIcon } from "./icons";
import { lockScroll } from "./scrollLock";

/**
 * 공용 바텀시트(DR-03 §4·§5·§6, T23). 반투명 백드롭 + 하단 시트, `role="dialog" aria-modal="false"`.
 * ESC·백드롭·닫기 버튼으로 닫는다. 닫힌 뒤 초점은 연 독 칸으로 돌아간다(AppShell이 처리).
 */
export function BottomSheet({ testId, label, onClose, children }: { testId: string; label: string; onClose: () => void; children: ReactNode }) {
  const t = useT();
  const ref = useRef<HTMLDivElement>(null);
  const close = useRef(onClose);
  close.current = onClose;

  // 열린 동안 뒤 본문 스크롤 잠금(T27 재작업 2). layout effect라 닫힘과 같은 커밋의 이동 스크롤보다 먼저 풀린다
  useLayoutEffect(() => lockScroll(), []);

  useEffect(() => {
    // 열리면 시트로 초점을 옮겨 보조기기가 시트 안에서 시작하게 한다(스크롤 없음)
    ref.current?.focus({ preventScroll: true });
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") close.current();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, []);

  return (
    <>
      <div className="sheet-backdrop" data-testid="sheet-backdrop" aria-hidden="true" onClick={() => close.current()} />
      <div ref={ref} className="sheet" role="dialog" aria-modal="false" aria-label={label} data-testid={testId} tabIndex={-1}>
        <div className="sheet-handle" aria-hidden="true" />
        <div className="sheet-head">
          <p className="sheet-title" aria-hidden="true">
            {label}
          </p>
          <button type="button" className="sheet-close" data-testid="sheet-close" aria-label={t("sheet.close")} onClick={() => close.current()}>
            <CloseIcon />
          </button>
        </div>
        <div className="sheet-body">{children}</div>
      </div>
    </>
  );
}
