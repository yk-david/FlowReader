import type { DocumentInfo, Segment } from "../api/types";

/** 문서 열기 세션(메모리만 보관. 영속 저장 없음). File은 T08 원본 보기용으로 들고 있는다. */
export type Phase = "idle" | "uploading" | "preparing" | "ready" | "failed";

/** 첫 구간 이후의 구간 요청 상태(DEC-070·071). 한 번에 하나만 있다. */
export interface More {
  start: number;
  end: number;
  state: "loading" | "failed" | "done";
  errorCode: string | null;
}

export interface Session {
  phase: Phase;
  file: File | null;
  document: DocumentInfo | null;
  segment: Segment | null; // 처음 연 구간: 파일로 열면 [1–5], 저장 목록에서 열면 저장된 구간 중 가장 앞(T40)
  segments: Segment[]; // 준비된 모든 구간(첫 구간 포함), 시작 쪽 오름차순, 시작 쪽당 하나
  more: More | null;
  errorCode: string | null;
}

export const INITIAL: Session = { phase: "idle", file: null, document: null, segment: null, segments: [], more: null, errorCode: null };

export type Action =
  | { type: "pick"; file: File }
  | { type: "restore"; file: File; document: DocumentInfo; segments: Segment[] }
  | { type: "uploaded"; document: DocumentInfo }
  | { type: "segment"; segment: Segment }
  | { type: "failed"; code: string }
  | { type: "more-start"; start: number; end: number }
  | { type: "more-done"; segment: Segment }
  | { type: "more-failed"; code: string };

export function reduce(s: Session, a: Action): Session {
  switch (a.type) {
    case "pick":
      return { ...INITIAL, phase: "uploading", file: a.file };
    case "restore": {
      // T26: 목록에서 연 저장 문서. 서버 요청 없이 저장 구간으로 바로 읽기 상태가 된다(첫 구간 = 시작 쪽이 가장 앞인 구간)
      const segments = [...a.segments].sort((x, y) => x.startPage - y.startPage);
      return { ...INITIAL, phase: "ready", file: a.file, document: a.document, segment: segments[0], segments };
    }
    case "uploaded":
      return s.phase === "uploading" ? { ...s, phase: "preparing", document: a.document } : s;
    case "segment":
      return s.phase === "preparing" ? { ...s, phase: "ready", segment: a.segment, segments: [a.segment] } : s;
    case "failed":
      return s.phase === "uploading" || s.phase === "preparing" ? { ...s, phase: "failed", errorCode: a.code } : s;
    case "more-start":
      return s.phase === "ready" && s.more?.state !== "loading" ? { ...s, more: { start: a.start, end: a.end, state: "loading", errorCode: null } } : s;
    case "more-done": {
      if (s.phase !== "ready" || !s.more) return s;
      // 같은 시작 쪽은 한 번만 넣는다(되읽기·재시도로 중복이 생기지 않는다)
      const segments = [...s.segments.filter((g) => g.startPage !== a.segment.startPage), a.segment].sort((x, y) => x.startPage - y.startPage);
      return { ...s, segments, more: { ...s.more, state: "done" } };
    }
    case "more-failed":
      return s.phase === "ready" && s.more ? { ...s, more: { ...s.more, state: "failed", errorCode: a.code } } : s;
  }
}

/** 첫 구간: 1–5쪽(구간 크기 5). 총 쪽수가 5보다 작으면 표시는 총 쪽수까지(서버도 잘라 처리한다). */
export const FIRST_START = 1;
export const FIRST_END = 5;
export const SEGMENT_SIZE = 5;

export interface Range {
  start: number;
  end: number;
}

/** 5쪽 고정 창 전체 `[5k+1, min(5k+5, 총 쪽수)]`(마지막은 총 쪽수에서 자른다, ARCHITECTURE §2). */
export function windows(total: number): Range[] {
  const out: Range[] = [];
  for (let s = 1; s <= total; s += SEGMENT_SIZE) out.push({ start: s, end: Math.min(s + SEGMENT_SIZE - 1, total) });
  return out;
}

/** 5쪽 단위 구간 칸 전체(= windows, 기존 이름). */
export const slots = windows;

/** 쪽이 속한 5쪽 고정 창. 쪽이 1보다 작으면 1쪽 창, 총 쪽수보다 크면 마지막 창으로 자른다. */
export function windowOf(page: number, total: number): Range {
  const p = Math.min(Math.max(1, Math.floor(page)), Math.max(1, total));
  const start = Math.floor((p - 1) / SEGMENT_SIZE) * SEGMENT_SIZE + 1;
  return { start, end: Math.min(start + SEGMENT_SIZE - 1, Math.max(1, total)) };
}

/** 준비된 구간을 이어 붙은 것끼리 합친 범위(예: [1–5],[6–10] → [1–10]). */
export function readyRanges(segments: Segment[]): Range[] {
  const out: Range[] = [];
  for (const g of segments) {
    const last = out[out.length - 1];
    if (last && g.startPage === last.end + 1) last.end = g.endPage;
    else out.push({ start: g.startPage, end: g.endPage });
  }
  return out;
}

/**
 * 다음 구간 = 읽던 블록(readPage)이 속한 창 뒤의 첫 미준비 창(DEC-159 (6), DEC-030 ① 대체). 뒤에 없으면 null.
 * 순서대로만 누르면(읽는 쪽이 준비된 범위 안) 이전 규칙(준비된 마지막 쪽 + 1부터 5쪽)과 결과가 같다.
 */
export function nextRange(segments: Segment[], total: number, readPage: number): Range | null {
  if (total < 1) return null;
  const after = windowOf(readPage, total).end;
  const ready = new Set(segments.map((g) => g.startPage));
  return windows(total).find((r) => r.start > after && !ready.has(r.start)) ?? null;
}

/** 아직 준비되지 않은(요청 대기) 구간 칸. */
export function pendingSlots(segments: Segment[], total: number): Range[] {
  const ready = new Set(segments.map((g) => g.startPage));
  return windows(total).filter((r) => !ready.has(r.start));
}

/** 화면 빈칸 = 준비된 창 사이(마지막 준비 창보다 앞)의 미준비 창(DEC-150·159 (7)). 마지막 준비 창 뒤는 빈칸이 아니다(다음 구간 버튼 몫). */
export function gapRanges(segments: Segment[], total: number): Range[] {
  if (segments.length === 0) return [];
  const last = Math.max(...segments.map((g) => g.startPage));
  return pendingSlots(segments, total).filter((r) => r.start < last);
}

/** 창 하나의 상태: 준비 완료 / 요청 중 / 실패 / 미준비. */
export type WindowState = "ready" | "loading" | "failed" | "pending";
export function windowState(s: Pick<Session, "segments" | "more">, r: Range): WindowState {
  if (s.segments.some((g) => g.startPage === r.start)) return "ready";
  if (s.more && s.more.start === r.start) return s.more.state === "loading" ? "loading" : s.more.state === "failed" ? "failed" : "pending";
  return "pending";
}

/** 준비된 구간들을 한 구간처럼 합친 읽기용 Segment(쪽 정렬·blockId 중복 제거는 buildPages가 한다). */
export function mergeSegments(segments: Segment[]): Segment {
  const first = segments[0];
  return {
    ...first,
    startPage: Math.min(...segments.map((g) => g.startPage)),
    endPage: Math.max(...segments.map((g) => g.endPage)),
    blocks: segments.flatMap((g) => g.blocks),
    noTextPages: [...new Set(segments.flatMap((g) => g.noTextPages))].sort((a, b) => a - b),
  };
}
