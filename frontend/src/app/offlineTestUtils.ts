// M: 가짜 서비스 워커 묶음(T42 단위 테스트용). 실제 서비스 워커·Cache Storage는 e2e/test_t42_offline.py(R)가 판정한다.
export class FakeWorker extends EventTarget {
  state: ServiceWorkerState = "installing";
  sent: string[] = [];
  /** `status`에 답할 값: 필요한 파일이 모두 있는가 */
  complete = true;
  /** `prepare`에 답할 값 */
  repaired = true;
  postMessage(msg: { type: string }, ports: MessagePort[] = []) {
    this.sent.push(msg.type);
    if (msg.type === "status") ports[0].postMessage({ complete: this.complete });
    if (msg.type === "prepare") {
      this.complete = this.repaired;
      ports[0].postMessage({ complete: this.repaired });
    }
  }
  become(s: ServiceWorkerState) {
    this.state = s;
    this.dispatchEvent(new Event("statechange"));
  }
}

export class FakeRegistration extends EventTarget {
  installing: FakeWorker | null = null;
  waiting: FakeWorker | null = null;
  active: FakeWorker | null = null;
  updates = 0;
  update = async () => {
    this.updates++;
  };
  /** 브라우저가 새 버전을 찾아 설치를 시작함 */
  find(): FakeWorker {
    const w = new FakeWorker();
    this.installing = w;
    this.dispatchEvent(new Event("updatefound"));
    return w;
  }
  /** 모두 받음: 이전 버전이 없으면 바로 활성, 있으면 대기 */
  finish() {
    const w = this.installing!;
    this.installing = null;
    if (this.active) {
      this.waiting = w;
      w.become("installed");
    } else {
      this.active = w;
      w.become("installed");
      w.become("activating");
      w.become("activated");
    }
  }
  drop() {
    const w = this.installing!;
    this.installing = null;
    w.become("redundant");
  }
}

export class FakeContainer extends EventTarget {
  reg: FakeRegistration | undefined;
  controller: object | null = null;
  registered: [string, RegistrationOptions | undefined][] = [];
  rejects = false;
  getRegistration = async () => this.reg;
  register = async (url: string, options?: RegistrationOptions) => {
    this.registered.push([url, options]);
    if (this.rejects) throw new TypeError("no script");
    if (!this.reg || !(this.reg.installing || this.reg.waiting || this.reg.active)) {
      this.reg = new FakeRegistration();
      this.reg.installing = new FakeWorker();
    }
    return this.reg;
  };
  /** 이미 끝까지 준비해 둔 기기 */
  prepared() {
    this.reg = new FakeRegistration();
    this.reg.active = new FakeWorker();
    this.reg.active.state = "activated";
    return this;
  }
  get asContainer() {
    return this as unknown as ServiceWorkerContainer;
  }
}
