import { Component, useEffect, useRef, type ReactNode } from "react";
import type { Readiness } from "../app/offline";
import { useT, type DictKey } from "../i18n";
import { captureAnchor, restoreAnchor, type Anchor } from "../settings/anchor";

// T42(DR-07 §4.3) 오프라인 표시. 알림은 AppShell의 상태 알림 한 곳이 맡으므로 여기에는 role/aria-live가 없다.

export function OfflineBanner() {
  const t = useT();
  return (
    <div className="offline-banner" data-testid="offline-banner">
      <p className="offline-title">{t("offline.banner.title")}</p>
      <p>{t("offline.banner.body")}</p>
    </div>
  );
}

/** 변환할 수 없다는 안내(DEC-416): 누른 자리에 하나. 버튼이 화면·시트 아래 끝에 있어도 안내가 보이게 필요한 만큼만 스크롤한다. */
export function ConvertNotice({ kind }: { kind: "File" | "Segment" }) {
  const t = useT();
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    ref.current?.scrollIntoView({ block: "nearest" }); // 반환값(Promise)을 정리 함수로 넘기지 않는다
  }, []);
  return (
    <div ref={ref} className="inline-alert" data-testid="offline-convert-notice">
      {t(`offline.cannotConvert${kind}`)}
    </div>
  );
}

export interface OfflineCardProps {
  state: Readiness;
  applyDisabled: boolean; // 새로고침이 업로드·첫 구간 준비를 끊지 않게(DEC-416 (마))
  onCancel: () => void;
  onRetry: () => void;
  onApply: () => void;
}

export const readinessKey = (s: Readiness): DictKey => `offline.ready.${s}`;
const DESC: Record<Readiness, DictKey> = {
  preparing: "offline.ready.preparingDesc",
  ready: "offline.ready.readyDesc",
  failed: "offline.ready.failedDesc",
  notReady: "offline.ready.notReadyDesc",
  updateWaiting: "offline.ready.updateDesc",
};

/** 문서 열기의 "오프라인 읽기 준비" 카드. 상태는 글자로 적고, 준비됨·준비 안 됨은 배지로 둔다. */
export function OfflineCard({ state, applyDisabled, onCancel, onRetry, onApply }: OfflineCardProps) {
  const t = useT();
  const label = t(readinessKey(state));
  const badge = (
    <span className="offline-badge" data-state={state} data-testid="offline-readiness-state">
      {label}
    </span>
  );
  return (
    <div className="offline-card" data-testid="offline-readiness" data-state={state}>
      <div className="offline-card-text">
        <p className="offline-title">
          {t("offline.ready.title")}
          {state === "notReady" ? <> {badge}</> : state !== "ready" && <> · <span data-testid="offline-readiness-state">{label}</span></>}
        </p>
        <p className="offline-card-desc">{t(DESC[state])}</p>
      </div>
      {state === "ready" && badge}
      {state === "preparing" && (
        <button type="button" data-testid="offline-cancel" onClick={onCancel}>
          {t("offline.ready.cancel")}
        </button>
      )}
      {(state === "failed" || state === "notReady") && (
        <button type="button" className="offline-retry" data-testid="offline-retry" onClick={onRetry}>
          {t("offline.ready.retry")}
        </button>
      )}
      {state === "updateWaiting" && (
        <button type="button" className="btn-primary" data-testid="offline-apply" disabled={applyDisabled} onClick={onApply}>
          {t("offline.ready.applyNow")}
        </button>
      )}
    </div>
  );
}

/**
 * 본문 위에 무엇이 생기거나 사라져도(`on`이 바뀜) 읽던 블록의 화면 위치를 그대로 둔다(DEC-416 (라)).
 * DOM이 바뀌기 직전 위치를 재야 해서 클래스의 getSnapshotBeforeUpdate를 쓴다.
 */
export class KeepPlace extends Component<{ on: boolean; onShift: () => void; children?: ReactNode }> {
  getSnapshotBeforeUpdate(prev: { on: boolean }): Anchor | null {
    return prev.on !== this.props.on ? captureAnchor(document) : null;
  }
  componentDidUpdate(_p: unknown, _s: unknown, anchor: Anchor | null) {
    if (!anchor) return;
    restoreAnchor(document, anchor, (dy) => window.scrollBy(0, dy));
    this.props.onShift(); // 브라우저가 스스로 맞춘 경우(Chrome 스크롤 앵커)에도 위치는 바뀌었다
  }
  render() {
    return this.props.children ?? null;
  }
}
