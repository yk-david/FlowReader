import { useEffect, useId, useLayoutEffect, useRef, useState } from "react";
import { useT } from "../i18n";
import { TextSizeIcon } from "../ui/icons";
import { captureAnchor, restoreAnchor, type Anchor } from "./anchor";
import { LINE_HEIGHTS, stepSize } from "./readingStyle";
import { useSettings } from "./SettingsContext";
import { DEFAULTS, type FontFamily, type Settings } from "./settings";

/** 읽기 설정 3종(글꼴·글자 크기·줄 간격). 화면 아래 고정 버튼으로 열린다(DEC-082, 083). */
export function ReadingSettings({ onOpenChange }: { onOpenChange?: (open: boolean) => void } = {}) {
  const t = useT();
  const { settings, setSetting } = useSettings();
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const anchor = useRef<Anchor | null>(null);
  // 선택 북마크 막대가 패널과 같은 자리를 쓰므로 알린다(DEC-101). 열기/닫기 입력에서 로컬 상태와 같은 값을 함께 보내
  // 패널 표시와 막대 숨김이 같은 커밋에 들어가게 한다(C-14). 언마운트되면(화면 전환) 닫힘으로 되돌린다.
  const notify = useRef(onOpenChange);
  notify.current = onOpenChange;
  useEffect(() => () => notify.current?.(false), []);
  const toggle = () => {
    const next = !open;
    setOpen(next);
    onOpenChange?.(next);
  };

  // 새 값이 DOM에 적용된 직후(같은 커밋) 같은 블록 위치로 보정한다(DEC-084)
  useLayoutEffect(() => {
    const a = anchor.current;
    anchor.current = null;
    if (a) restoreAnchor(document, a, (dy) => window.scrollBy(0, dy));
  }, [settings.font, settings.fontSizePx, settings.lineHeight]);

  const change = <K extends "font" | "fontSizePx" | "lineHeight">(key: K, value: Settings[K]) => {
    anchor.current = captureAnchor(document);
    setSetting(key, value);
  };
  const size = settings.fontSizePx;
  const fonts: { v: FontFamily; k: "reading.font.sans" | "reading.font.serif" }[] = [
    { v: "sans", k: "reading.font.sans" },
    { v: "serif", k: "reading.font.serif" },
  ];
  return (
    <>
      <button type="button" className="reading-toggle" data-testid="reading-settings-toggle" aria-expanded={open} aria-controls={panelId} onClick={toggle}>
        <TextSizeIcon />
        <span>{t("reading.toggle")}</span>
      </button>
      {open && (
        <div id={panelId} className="reading-panel" role="group" aria-label={t("reading.panel.aria")} data-testid="reading-settings-panel">
          <div className="seg" role="group" aria-label={t("reading.font.aria")} data-testid="font-group">
            {fonts.map((f) => (
              <button key={f.v} type="button" data-value={f.v} aria-pressed={settings.font === f.v} onClick={() => change("font", f.v)}>
                {t(f.k)}
              </button>
            ))}
          </div>
          <div className="seg" role="group" aria-label={t("reading.size.aria")} data-testid="size-group">
            <button type="button" data-testid="size-smaller" aria-label={t("reading.size.smaller")} disabled={size === 16} onClick={() => change("fontSizePx", stepSize(size, -1))}>
              -
            </button>
            <span className="seg-value" data-testid="size-value" aria-live="off">
              {t("reading.size.value", { n: String(size) })}
            </span>
            <button type="button" data-testid="size-larger" aria-label={t("reading.size.larger")} disabled={size === 24} onClick={() => change("fontSizePx", stepSize(size, 1))}>
              +
            </button>
            <button type="button" data-testid="size-reset" onClick={() => change("fontSizePx", DEFAULTS.fontSizePx)}>
              {t("reading.size.reset")}
            </button>
          </div>
          <div className="seg" role="group" aria-label={t("reading.lh.aria")} data-testid="lh-group">
            {LINE_HEIGHTS.map((v) => (
              <button key={v} type="button" data-value={v} aria-pressed={settings.lineHeight === v} onClick={() => change("lineHeight", v)}>
                {v.toFixed(1)}
              </button>
            ))}
            <button type="button" data-testid="lh-reset" onClick={() => change("lineHeight", DEFAULTS.lineHeight)}>
              {t("reading.lh.reset")}
            </button>
          </div>
        </div>
      )}
    </>
  );
}
