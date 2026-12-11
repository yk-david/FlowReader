import { useRef, type RefObject } from "react";
import { useT, type DictKey } from "../i18n";
import { CheckIcon, ChevronIcon } from "../ui/icons";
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

/** 고른 뒤 팝오버를 닫고 초점을 트리거로 돌린다(T22 D-1). 열려 있지 않거나 popover API가 없으면 아무것도 하지 않는다. */
function closeMenu(panel: RefObject<HTMLDivElement | null>, trigger: RefObject<HTMLButtonElement | null>) {
  const p = panel.current;
  if (!p || typeof p.hidePopover !== "function") return;
  let open = false;
  try {
    open = p.matches(":popover-open");
  } catch {
    return; // :popover-open을 모르는 환경
  }
  if (!open) return;
  p.hidePopover();
  trigger.current?.focus({ preventScroll: true }); // 고정 머리글 안이라 스크롤할 필요가 없다(읽던 위치 불변)
}

/**
 * 테마·언어 전환(DR-03 §4·§5): 머리글의 트리거 2개 + 네이티브 `popover="auto"` 패널 2개.
 * 패널 안은 기존 `role="group"` + `aria-pressed` 버튼 그룹을 그대로 쓴다(`role="menu"`·`aria-haspopup` 없음, DR-03 §6).
 * ESC·바깥 클릭 닫기는 브라우저가 한다. 글꼴·크기·줄 간격 UI는 T11.
 */
export function SettingsControls() {
  const t = useT();
  const { settings, setSetting } = useSettings();
  const themePanel = useRef<HTMLDivElement>(null);
  const langPanel = useRef<HTMLDivElement>(null);
  const themeTrigger = useRef<HTMLButtonElement>(null);
  const langTrigger = useRef<HTMLButtonElement>(null);
  return (
    <div className="settings" role="group" aria-label={t("settings.aria")}>
      <button ref={themeTrigger} type="button" className="menu-trigger" data-testid="theme-menu-trigger" popoverTarget="theme-menu">
        <span>{t("header.themeMenu")}</span>
        <ChevronIcon />
      </button>
      <div ref={themePanel} id="theme-menu" className="menu-pop" popover="auto" data-testid="theme-menu">
        <div className="menu-group" role="group" aria-label={t("theme.aria")} data-testid="theme-group">
          {THEMES.map((o) => (
            <button
              key={o.value}
              type="button"
              data-value={o.value}
              aria-pressed={settings.theme === o.value}
              onClick={() => {
                setSetting("theme", o.value);
                closeMenu(themePanel, themeTrigger);
              }}
            >
              <span>{t(o.label)}</span>
              {settings.theme === o.value && <CheckIcon />}
            </button>
          ))}
        </div>
      </div>
      <button ref={langTrigger} type="button" className="menu-trigger" data-testid="lang-menu-trigger" popoverTarget="lang-menu">
        <span>{t("header.langMenu")}</span>
        <ChevronIcon />
      </button>
      <div ref={langPanel} id="lang-menu" className="menu-pop" popover="auto" data-testid="lang-menu">
        <div className="menu-group" role="group" aria-label={t("lang.aria")} data-testid="lang-group">
          {LANGS.map((o) => (
            <button
              key={o.value}
              type="button"
              lang={o.value}
              data-value={o.value}
              aria-pressed={settings.lang === o.value}
              onClick={() => {
                setSetting("lang", o.value);
                closeMenu(langPanel, langTrigger);
              }}
            >
              <span>{t(o.label)}</span>
              {settings.lang === o.value && <CheckIcon />}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
