import { useId, useLayoutEffect, useRef } from "react";
import { useT } from "../i18n";
import { captureAnchor, restoreAnchor, type Anchor } from "./anchor";
import { LINE_HEIGHTS, stepSize } from "./readingStyle";
import { useSettings } from "./SettingsContext";
import { DEFAULTS, type FontFamily, type Settings } from "./settings";

/**
 * 읽기 설정 3종(글꼴·글자 크기·줄 간격). T23: 하단 독 `가 설정` 칸으로 여는 바텀시트 안 내용(DR-03 §4 ③).
 * 보이는 라벨은 기존 그룹 이름 키를 그대로 쓴다(T23 D-8). 설정별 기본값과 통합 초기화를 함께 둔다(DEC-142).
 */
export function ReadingSettings({ onDone }: { onDone?: () => void } = {}) {
  const t = useT();
  const { settings, setSetting } = useSettings();
  const anchor = useRef<Anchor | null>(null);
  const fontId = useId();
  const sizeId = useId();
  const lhId = useId();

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
  // 통합 초기화: 세 읽기 설정만 기본값(테마·언어 불변, DEC-142). 앵커는 한 번만 잡는다.
  const resetAll = () => {
    anchor.current = captureAnchor(document);
    setSetting("font", DEFAULTS.font);
    setSetting("fontSizePx", DEFAULTS.fontSizePx);
    setSetting("lineHeight", DEFAULTS.lineHeight);
  };
  const size = settings.fontSizePx;
  const fonts: { v: FontFamily; k: "reading.font.sans" | "reading.font.serif" }[] = [
    { v: "sans", k: "reading.font.sans" },
    { v: "serif", k: "reading.font.serif" },
  ];
  return (
    <div className="reading-panel" role="group" aria-label={t("reading.panel.aria")} data-testid="reading-settings-panel">
      <p className="rs-label" id={fontId}>
        {t("reading.font.aria")}
      </p>
      <div className="seg" role="group" aria-labelledby={fontId} data-testid="font-group">
        {fonts.map((f) => (
          <button key={f.v} type="button" data-value={f.v} aria-pressed={settings.font === f.v} onClick={() => change("font", f.v)}>
            {t(f.k)}
          </button>
        ))}
      </div>
      <p className="rs-label" id={sizeId}>
        {t("reading.size.aria")}
      </p>
      <div className="seg" role="group" aria-labelledby={sizeId} data-testid="size-group">
        <button type="button" data-testid="size-smaller" aria-label={t("reading.size.smaller")} disabled={size === 16} onClick={() => change("fontSizePx", stepSize(size, -1))}>
          {t("dock.settingsGlyph")}−
        </button>
        <span className="seg-value" data-testid="size-value" aria-live="off">
          {t("reading.size.value", { n: String(size) })}
        </span>
        <button type="button" data-testid="size-larger" aria-label={t("reading.size.larger")} disabled={size === 24} onClick={() => change("fontSizePx", stepSize(size, 1))}>
          {t("dock.settingsGlyph")}+
        </button>
        <button type="button" data-testid="size-reset" onClick={() => change("fontSizePx", DEFAULTS.fontSizePx)}>
          {t("reading.size.reset")}
        </button>
      </div>
      <p className="rs-label" id={lhId}>
        {t("reading.lh.aria")}
      </p>
      <div className="seg" role="group" aria-labelledby={lhId} data-testid="lh-group">
        {LINE_HEIGHTS.map((v) => (
          <button key={v} type="button" data-value={v} aria-pressed={settings.lineHeight === v} onClick={() => change("lineHeight", v)}>
            {v.toFixed(1)}
          </button>
        ))}
        <button type="button" data-testid="lh-reset" onClick={() => change("lineHeight", DEFAULTS.lineHeight)}>
          {t("reading.lh.reset")}
        </button>
      </div>
      <div className="rs-foot">
        <button type="button" data-testid="reading-reset-all" onClick={resetAll}>
          {t("sheet.reset")}
        </button>
        <button type="button" className="btn-primary" data-testid="sheet-done" onClick={() => onDone?.()}>
          {t("sheet.done")}
        </button>
      </div>
    </div>
  );
}
