import type { DictKey } from "../i18n";

type T = (key: DictKey, vars?: Record<string, string>) => string;

/** "1–5쪽" / "11쪽" (영어: "Pages 1–5" / "Page 11") */
export function rangeLabel(t: T, start: number, end: number): string {
  return start === end ? t("reader.page", { page: String(start) }) : t("reader.range", { start: String(start), end: String(end) });
}
