import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, isOffline, type Api } from "../api/client";
import type { Segment } from "../api/types";
import { currentProgress } from "./progress";
import { windows, type Range } from "./session";

export const PREFETCH_RATIO = 0.7; // DEC-378
export const BUSY_RETRY_MS = 5000; // DEC-386: skipped(busy) 뒤 다시 판정할 때까지
export const MAX_TRIES = 3; // DEC-386: 창마다 보내는 횟수 상한

export type PrefetchState = "idle" | "requesting" | "done" | "skipped" | "failed";

export interface PrefetchInput {
  api: Pick<Api, "prefetchSegment">;
  /** 읽기 화면이고 문서가 준비됨 */
  enabled: boolean;
  /** 진행 중 요청을 그대로 둘 수 있는 화면(문서가 준비됐고 문서 열기 화면이 아님). false가 되면 끊는다 */
  keep: boolean;
  /** 문서를 연 한 번(File 객체가 열 때마다 새로 생긴다). 바뀌면 시도 기록을 새로 시작한다 */
  file: File | null;
  documentId: string | null;
  total: number;
  segments: Segment[];
  /** 사용자 구간 요청 진행 중 */
  userBusy: boolean;
  /** 마지막 읽은 위치(쪽) */
  readPage: number;
}

interface Tries {
  sent: number;
  over: boolean;
  waiting: boolean;
}

/** 문서를 연 한 번 동안의 기록. */
interface Run {
  stopped: boolean;
  tries: Map<number, Tries>;
  ctl: AbortController | null;
  timers: Set<ReturnType<typeof setTimeout>>;
}
const newRun = (): Run => ({ stopped: false, tries: new Map(), ctl: null, timers: new Set() });

/** 이 창 바로 뒤 창(DEC-386: "뒤의 첫 미준비 창"이 아님). 마지막 창이면 null. */
export function followingWindow(w: Range, total: number): Range | null {
  return windows(total).find((r) => r.start === w.end + 1) ?? null;
}

/**
 * T54(R3-013, DEC-377·378·386): 현재 창을 70% 읽으면 바로 다음 한 창을 서버에 미리 준비시킨다.
 * 결과는 화면·세션·브라우저 저장소에 넣지 않는다. 사용자가 누르면 기존 요청으로 서버 캐시를 받는다. 실패는 상태 값으로만 남는다.
 */
export function usePrefetch(input: PrefetchInput): { state: PrefetchState; range: Range | null } {
  const [status, setStatus] = useState<{ state: PrefetchState; range: Range | null }>({ state: "idle", range: null });
  const latest = useRef(input);
  latest.current = input;
  const run = useRef<Run>(newRun());

  const abort = useCallback(() => {
    if (!run.current.ctl) return;
    run.current.ctl.abort();
    run.current.ctl = null;
    setStatus({ state: "idle", range: null });
  }, []);

  const judge = useCallback(() => {
    const { api, enabled, documentId, total, segments, userBusy, readPage } = latest.current;
    const r = run.current;
    if (!api.prefetchSegment || !enabled || !documentId || userBusy || r.stopped || r.ctl) return;
    if (document.visibilityState !== "visible" || isOffline()) return;
    const at = currentProgress(document, total, readPage, window.innerHeight);
    if (!at || at.ratio < PREFETCH_RATIO) return;
    const next = followingWindow(at.window, total);
    if (!next || segments.some((g) => g.startPage === next.start)) return;
    const t = r.tries.get(next.start) ?? { sent: 0, over: false, waiting: false };
    if (t.over || t.waiting || t.sent >= MAX_TRIES) return;
    r.tries.set(next.start, t);
    t.sent++;
    const ctl = new AbortController();
    r.ctl = ctl;
    const finish = (state: PrefetchState) => {
      r.ctl = null;
      setStatus({ state, range: next });
    };
    setStatus({ state: "requesting", range: next });
    api.prefetchSegment(documentId, next.start, next.end, ctl.signal).then(
      (res) => {
        if (r.ctl !== ctl) return; // 끊은 요청(숨김·문서 전환)의 늦은 응답
        if (res.status === "skipped" && res.reason === "busy") {
          t.waiting = true;
          const timer = setTimeout(() => {
            r.timers.delete(timer);
            t.waiting = false;
            judge();
          }, BUSY_RETRY_MS);
          r.timers.add(timer);
        } else {
          t.over = true;
          if (res.status === "skipped") r.stopped = true; // disabled·not_adjacent: 이 문서에서는 더 요청하지 않는다
        }
        finish(res.status === "skipped" ? "skipped" : "done");
      },
      (e: unknown) => {
        if (r.ctl !== ctl) return;
        t.over = true;
        if (e instanceof ApiError && (e.code === "auth_required" || e.code === "document_not_found")) r.stopped = true; // 비밀번호 화면·재업로드는 다음 사용자 요청이 맡는다
        finish("failed");
      },
    );
  }, []);

  // 문서를 새로 열면(같은 문서를 다시 열어도) 진행 중 요청을 끊고 기록을 새로 시작한다
  const { file, enabled, keep, userBusy } = input;
  useEffect(() => {
    run.current = newRun();
    setStatus({ state: "idle", range: null });
    return () => {
      const r = run.current;
      r.ctl?.abort();
      r.ctl = null;
      r.timers.forEach(clearTimeout);
    };
  }, [file]);

  useEffect(() => {
    if (!keep) abort();
  }, [keep, abort]);

  useEffect(() => {
    const onVisibility = () => {
      if (document.visibilityState === "visible") judge();
      else abort();
    };
    document.addEventListener("visibilitychange", onVisibility);
    return () => document.removeEventListener("visibilitychange", onVisibility);
  }, [abort, judge]);

  // 읽기 화면이 됐을 때, 구간이 더해졌을 때, 사용자 요청이 끝났을 때
  const count = input.segments.length;
  useEffect(() => {
    if (enabled && !userBusy) judge();
  }, [enabled, count, userBusy, file, judge]);

  useEffect(() => {
    if (!enabled) return;
    let raf = 0;
    const onScroll = () => {
      if (!raf)
        raf = requestAnimationFrame(() => {
          raf = 0;
          judge();
        });
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      if (raf) cancelAnimationFrame(raf);
    };
  }, [enabled, judge]);

  return status;
}
