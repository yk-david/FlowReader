import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, isOffline, retryTransient, sleep, type Api } from "../api/client";
import type { ServerWarmState, WarmupInfo } from "../api/types";

/** 서버가 알려 준 준비 상태 + 클라이언트가 만든 `offline`. 서버 응답 전(재시도 중 포함)에는 `idle`이다. */
export type WarmState = ServerWarmState | "offline";
export const POLL_INTERVAL_MS = 2000;
export const POLL_LIMIT_MS = 90_000;

const SERVER_STATES: ServerWarmState[] = ["idle", "warming", "ready", "failed", "disabled"];
/** 모르는 응답(예: 이 경로가 없는 구버전 서버)은 준비 실패로 본다. */
const stateOf = (r: WarmupInfo | null): ServerWarmState => (r && SERVER_STATES.includes(r.state) ? r.state : "failed");

/**
 * T53(R3-012, DEC-383·384): 서버 변환기를 미리 준비시킨다. `start()`는 세션 확인·로그인 성공 직후에만 부른다
 * (화면 복귀·문서 열기·연결 회복에는 부르지 않는다, DEC-390). 실패는 상태로만 남고 화면에는 오류를 보이지 않는다.
 */
export function useWarmup(api: Pick<Api, "startWarmup" | "getWarmup">, onAuthRequired: () => void): { state: WarmState; start: () => void } {
  const [state, setState] = useState<WarmState>("idle");
  const run = useRef(0); // 새로 시작하거나 화면이 사라지면 앞 실행의 재시도·조회를 버린다
  const disabled = useRef(false); // 운영 스위치로 꺼진 서버: 이 페이지 수명 동안 더 부르지 않는다
  const authRequired = useRef(onAuthRequired);
  useEffect(() => {
    authRequired.current = onAuthRequired;
  });
  useEffect(
    () => () => {
      run.current++;
    },
    [],
  );

  const start = useCallback(() => {
    if (!api.startWarmup || disabled.current) return;
    const id = ++run.current;
    const stopped = () => id !== run.current;
    if (isOffline()) {
      setState("offline");
      return;
    }
    const apply = (r: WarmupInfo | null) => {
      const s = stateOf(r);
      if (s === "disabled") disabled.current = true;
      setState(s);
      return s;
    };
    const isAuth = (e: unknown) => e instanceof ApiError && e.code === "auth_required";

    void (async () => {
      let first: ServerWarmState;
      try {
        const r = await retryTransient(() => api.startWarmup!(), stopped);
        if (stopped()) return;
        first = apply(r);
      } catch (e) {
        if (stopped()) return;
        if (isAuth(e)) {
          setState("idle");
          authRequired.current();
        } else setState(isOffline() ? "offline" : "failed");
        return;
      }
      if (first !== "warming" || !api.getWarmup) return;

      // 준비가 끝날 때까지 상태만 조회한다. 화면이 한 번이라도 숨겨지면 멈추고, 돌아와도 다시 시작하지 않는다(DEC-390)
      let hidden = document.visibilityState === "hidden";
      const onVisibility = () => {
        if (document.visibilityState === "hidden") hidden = true;
      };
      document.addEventListener("visibilitychange", onVisibility);
      const since = Date.now();
      try {
        while (!hidden) {
          await sleep(POLL_INTERVAL_MS);
          if (hidden || stopped() || Date.now() - since > POLL_LIMIT_MS) return;
          try {
            const r = await api.getWarmup();
            if (stopped() || apply(r) !== "warming") return;
          } catch (e) {
            if (stopped()) return;
            if (isAuth(e)) {
              setState("idle");
              authRequired.current();
              return;
            }
            // 그 밖의 조회 실패는 다음 간격에 다시 본다
          }
        }
      } finally {
        document.removeEventListener("visibilitychange", onVisibility);
      }
    })();
  }, [api]);

  return { state, start };
}
