import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useState, type ReactNode } from "react";
import { syncThemeColor } from "../app/webapp";
import {
  getBrowserStorage,
  loadSettings,
  resolveTheme,
  saveSetting,
  type SettingKey,
  type Settings,
  type StorageLike,
} from "./settings";

interface SettingsApi {
  settings: Settings;
  resolvedTheme: "light" | "dark";
  setSetting: <K extends SettingKey>(key: K, value: Settings[K]) => void;
}

const Ctx = createContext<SettingsApi | null>(null);
const DARK_QUERY = "(prefers-color-scheme: dark)";

function systemDark(): boolean {
  return typeof window !== "undefined" && typeof window.matchMedia === "function" && window.matchMedia(DARK_QUERY).matches;
}

/** storage를 생략하면 브라우저 localStorage(접근 불가이면 메모리만). 테스트는 가짜를 주입한다. */
export function SettingsProvider({ children, storage }: { children: ReactNode; storage?: StorageLike | null }) {
  const [store] = useState<StorageLike | null>(() => (storage === undefined ? getBrowserStorage() : storage));
  const [settings, setSettings] = useState<Settings>(() => loadSettings(store));
  const [dark, setDark] = useState<boolean>(systemDark);

  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const mq = window.matchMedia(DARK_QUERY);
    const on = () => setDark(mq.matches);
    mq.addEventListener("change", on);
    return () => mq.removeEventListener("change", on);
  }, []);

  const resolvedTheme = resolveTheme(settings.theme, dark);

  useLayoutEffect(() => {
    document.documentElement.dataset.theme = resolvedTheme;
    syncThemeColor(resolvedTheme); // T32: 브라우저·상태 표시줄 색(theme-color)을 앱 테마의 --surface로
  }, [resolvedTheme]);
  useLayoutEffect(() => {
    document.documentElement.lang = settings.lang;
  }, [settings.lang]);

  const setSetting = useCallback(<K extends SettingKey>(key: K, value: Settings[K]) => {
    setSettings((s) => ({ ...s, [key]: value })); // 화면에는 저장 성공 여부와 무관하게 적용
    saveSetting(store, key, value); // 자기 키 하나만 저장
  }, [store]);

  const api = useMemo(() => ({ settings, resolvedTheme, setSetting }), [settings, resolvedTheme, setSetting]);
  return <Ctx.Provider value={api}>{children}</Ctx.Provider>;
}

export function useSettings(): SettingsApi {
  const v = useContext(Ctx);
  if (!v) throw new Error("SettingsProvider missing");
  return v;
}
