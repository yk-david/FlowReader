import { useCallback, useEffect, useRef, useState } from "react";
import { isOffline } from "../api/client";
import { DB_NAME } from "../library/store";

// T42(R3-004, DEC-279·389·411): 오프라인 판정과 "오프라인 읽기 준비"(서비스 워커 `public/sw.js`) 상태.
// 홈 화면 앱 설치 여부(webapp.ts)와는 따로 판정한다.

/** 연결 상태(`navigator.onLine`). 연결은 있는데 서버에 닿지 않는 경우는 여기서 알 수 없다(요청 실패 문구가 맡는다). */
export function useOnline(): boolean {
  const [online, setOnline] = useState(() => !isOffline());
  useEffect(() => {
    const read = () => setOnline(!isOffline());
    window.addEventListener("online", read);
    window.addEventListener("offline", read);
    return () => {
      window.removeEventListener("online", read);
      window.removeEventListener("offline", read);
    };
  }, []);
  return online;
}

export type Readiness = "preparing" | "ready" | "failed" | "notReady" | "updateWaiting";

/** 앱이 쓰는 서비스 워커 묶음. 개발 서버·테스트·해제 빌드·미지원 브라우저에서는 없다(카드를 그리지 않는다). */
export const defaultServiceWorker: ServiceWorkerContainer | undefined =
  import.meta.env.VITE_SERVICE_WORKER && "serviceWorker" in navigator ? navigator.serviceWorker : undefined;

/** 서비스 워커에게 묻는다: `status` = 필요한 파일이 모두 있는가, `prepare` = 빠진 파일을 받아 모두 갖췄는가. */
const ask = (worker: ServiceWorker, type: "status" | "prepare") =>
  new Promise<boolean>((resolve) => {
    const ch = new MessageChannel();
    ch.port1.onmessage = (e: MessageEvent<{ complete?: boolean }>) => {
      ch.port1.close();
      resolve(e.data.complete === true);
    };
    worker.postMessage({ type }, [ch.port2]);
  });

export interface OfflineSetup {
  /** `register`가 참이면 등록·업데이트 확인까지, 거짓이면 이미 있는 등록의 상태만 본다. */
  start(register: boolean): Promise<void>;
  refresh(): Promise<void>;
  cancel(): void;
  retry(): Promise<void>;
  applyNow(): void;
  stop(): void;
}

/** 준비 상태를 서비스 워커의 실제 상태에서 읽어 `notify`로 알린다. `wiped`: 준비했던 기기에서 문서 저장소가 사라졌는가. */
export function createOfflineSetup(sw: ServiceWorkerContainer, notify: (s: Readiness | null) => void, wiped: Promise<boolean>, reload: () => void): OfflineSetup {
  let reg: ServiceWorkerRegistration | undefined;
  /** 이번 실행의 결과가 등록 상태보다 우선하는 경우: 실패함 / 취소해 준비된 것이 없음 / 업데이트만 취소해 이전 버전을 씀 */
  let outcome: "failed" | "cancelled" | "previous" | null = null;
  let repairing = false;
  let ignoreWiped = false;
  let ended = false;
  let turn = 0;
  const watched = new WeakSet<ServiceWorker>();

  const read = async (): Promise<Readiness | null> => {
    if (outcome === "failed") return "failed";
    if (outcome === "cancelled") return "notReady";
    if (!reg) return null;
    const { active, waiting, installing } = reg;
    if (outcome === null) {
      if (installing || repairing) return "preparing";
      if (waiting && active) return "updateWaiting";
    }
    if (!active || active.state !== "activated") return "preparing"; // 첫 설치가 끝나고 활성화되는 사이
    if (!ignoreWiped && (await wiped)) return "notReady";
    return (await ask(active, "status")) ? "ready" : "notReady";
  };
  const refresh = async () => {
    const id = ++turn;
    const s = await read();
    if (!ended && id === turn) notify(s);
  };

  const watch = (worker: ServiceWorker | null) => {
    if (!worker || watched.has(worker)) return;
    watched.add(worker);
    let downloading = worker.state === "installing";
    worker.addEventListener("statechange", () => {
      if (worker.state === "redundant" && downloading && outcome === null) outcome = "failed"; // 받는 중에 버려짐 = 실패
      downloading = false;
      void refresh();
    });
  };
  const attach = (r: ServiceWorkerRegistration | undefined) => {
    if (r && r !== reg) {
      r.addEventListener("updatefound", () => {
        if (outcome === "failed") outcome = null;
        // 취소한 실행에서 브라우저가 스스로 업데이트를 다시 확인해(새로 불러올 때마다 함) 시작된 설치도 바로 멈춘다(DEC-411)
        if (outcome === "cancelled" || outcome === "previous") r.installing?.postMessage({ type: "cancel" });
        watch(r.installing);
        void refresh();
      });
    }
    reg = r;
    watch(r?.installing ?? null);
    watch(r?.active ?? null); // 활성화 중이면 끝날 때 다시 읽는다
  };

  const start = async (register: boolean) => {
    // 취소한 실행에서는 다시 로그인하거나 연결이 확인돼도 스스로 다시 받지 않는다(DEC-411). "다시 준비"는 outcome을 비우고 부른다
    if (outcome === "cancelled" || outcome === "previous") return refresh();
    if (register && outcome === "failed") outcome = null;
    const before = await sw.getRegistration().catch(() => undefined);
    attach(before);
    void refresh(); // 등록은 진행 중인 설치가 끝나야 응답한다. 아는 상태를 먼저 보인다
    if (register && !before?.installing) { // 이미 받는 중이면 그것을 지켜본다(등록을 더 줄 세우면 취소한 뒤 다시 시작된다)
      try {
        attach(await sw.register("/sw.js", { scope: "/", updateViaCache: "none" }));
        if (before?.active) void reg?.update().catch(() => {}); // 같은 주소의 재등록은 새 버전을 찾지 않는다
      } catch {
        if (!before?.active) outcome = "failed";
      }
    }
    await refresh();
  };

  return {
    start,
    refresh,
    cancel() {
      const downloading = reg?.installing;
      if (downloading || repairing) {
        (downloading ?? reg?.active)?.postMessage({ type: "cancel" });
        outcome = downloading && reg?.active ? "previous" : "cancelled";
      } // 그 사이 다 받았으면 취소할 것이 없다: 실제 상태를 다시 보인다
      void refresh();
    },
    async retry() {
      outcome = null;
      ignoreWiped = true;
      if (!reg?.active) return start(true);
      try {
        await reg.update();
        if (!reg.installing && !reg.waiting && !(await ask(reg.active, "status"))) {
          repairing = true;
          void refresh();
          if (!(await ask(reg.active, "prepare")) && outcome === null) outcome = "failed";
        }
      } catch {
        outcome = "failed";
      }
      repairing = false;
      await refresh();
    },
    applyNow() {
      sw.addEventListener("controllerchange", reload, { once: true });
      reg?.waiting?.postMessage({ type: "apply" });
    },
    stop() {
      ended = true;
    },
  };
}

/** 준비해 둔 기기(서비스 워커가 이 화면을 맡음)인데 문서 저장소가 없으면 브라우저가 지운 것이다. 저장소를 열기 전에 불러야 한다. */
export async function storageWiped(sw: ServiceWorkerContainer | undefined): Promise<boolean> {
  if (!sw?.controller || typeof indexedDB === "undefined" || typeof indexedDB.databases !== "function") return false;
  try {
    return !(await indexedDB.databases()).some((d) => d.name === DB_NAME);
  } catch {
    return false;
  }
}

/**
 * 오프라인 읽기 준비. `mode`: 인증 확인 전 `none`(카드 없음) → 확인하지 못함 `attach`(이미 준비된 것만 봄) → 인증됨 `register`(DEC-279).
 */
export function useOfflineSetup(sw: ServiceWorkerContainer | undefined, mode: "none" | "attach" | "register") {
  const [state, setState] = useState<Readiness | null>(null);
  const [wiped] = useState(() => storageWiped(sw)); // 첫 렌더에서: 저장소를 여는 effect보다 먼저
  const setup = useRef<OfflineSetup | null>(null);
  useEffect(() => {
    if (!sw) return;
    const s = createOfflineSetup(sw, setState, wiped, () => window.location.reload());
    setup.current = s; // 인증 상태가 바뀌어도 하나를 이어 쓴다(취소한 것을 잊지 않게)
    const onVisible = () => {
      if (document.visibilityState === "visible") void s.refresh();
    };
    document.addEventListener("visibilitychange", onVisible);
    return () => {
      s.stop();
      document.removeEventListener("visibilitychange", onVisible);
    };
  }, [sw, wiped]);
  useEffect(() => {
    if (mode !== "none") void setup.current?.start(mode === "register");
  }, [sw, wiped, mode]);
  return {
    state,
    refresh: useCallback(() => void setup.current?.refresh(), []),
    cancel: useCallback(() => setup.current?.cancel(), []),
    retry: useCallback(() => void setup.current?.retry(), []),
    applyNow: useCallback(() => setup.current?.applyNow(), []),
  };
}
