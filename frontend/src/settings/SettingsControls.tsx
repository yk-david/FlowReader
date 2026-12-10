import { useT, type DictKey } from "../i18n";
import { useSettings } from "./SettingsContext";
import type { Lang, Theme } from "./settings";

const THEMES: { value: Theme; label: DictKey }[] = [
  { value: "system", label: "theme.system" },
  { value: "light", label: "theme.light" },
  { value: "dark", label: "theme.dark" },
];
const LANGS: { value: Lang; label: DictKey }[] = [
  { value: "ko", label: "lang.ko" },
  { value: "en", label: "lang.en" },
];

/** 테마·언어 전환. 글꼴·크기·줄 간격 UI는 T11. */
export function SettingsControls() {
  const t = useT();
  const { settings, setSetting } = useSettings();
  return (
    <div className="settings" role="group" aria-label={t("settings.aria")}>
      <div className="seg" role="group" aria-label={t("theme.aria")} data-testid="theme-group">
        {THEMES.map((o) => (
          <button key={o.value} type="button" data-value={o.value} aria-pressed={settings.theme === o.value} onClick={() => setSetting("theme", o.value)}>
            {t(o.label)}
          </button>
        ))}
      </div>
      <div className="seg" role="group" aria-label={t("lang.aria")} data-testid="lang-group">
        {LANGS.map((o) => (
          <button key={o.value} type="button" lang={o.value} data-value={o.value} aria-pressed={settings.lang === o.value} onClick={() => setSetting("lang", o.value)}>
            {t(o.label)}
          </button>
        ))}
      </div>
    </div>
  );
}
