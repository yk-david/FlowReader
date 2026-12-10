import { useCallback } from "react";
import { en } from "./en";
import { ko, type DictKey } from "./ko";
import type { Lang } from "../settings/settings";
import { useSettings } from "../settings/SettingsContext";

export type { DictKey };
export const DICTS: Record<Lang, Record<DictKey, string>> = { ko, en };

export function translate(lang: Lang, key: DictKey, vars?: Record<string, string>): string {
  let s = DICTS[lang][key];
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.replace(`{${k}}`, v);
  return s;
}

export function useT() {
  const { settings } = useSettings();
  const lang = settings.lang;
  return useCallback((key: DictKey, vars?: Record<string, string>) => translate(lang, key, vars), [lang]);
}
