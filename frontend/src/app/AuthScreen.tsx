import { useId, useState, type CSSProperties, type FormEvent } from "react";
import { errorKey } from "../api/client";
import { useT } from "../i18n";
import { ArrowIcon } from "../ui/icons";
import { isStandalone } from "./webapp";

interface Props {
  /** 비밀번호 확인. 결과(성공·실패 코드)는 상위가 상태로 들고 있다. */
  onSubmit: (password: string) => Promise<void>;
  /** 직전 실패 코드(화면 글자 안내). 없으면 null. */
  errorCode: string | null;
}

// DEC-160: 새 디자인 라운드 없이 기존 토큰(--surface·--fg·--border-strong·--accent·--sel-bg)과 기존 규칙의 값만 쓴다.
// 입력은 `.segment-panel select`, 오류 상자는 `[data-testid="open-error"]`와 같은 값이다(styles.css는 이 작업의 담당 파일이 아님).
const LABEL: CSSProperties = { display: "block", margin: "0 0 6px", fontSize: 14 };
const INPUT: CSSProperties = {
  display: "block",
  width: "100%",
  boxSizing: "border-box",
  minHeight: 44,
  padding: "0 12px",
  fontFamily: "var(--ui)",
  fontSize: 16,
  background: "var(--surface)",
  color: "var(--fg)",
  border: "1px solid var(--border-strong)",
  borderRadius: 8,
};
const ERROR: CSSProperties = { margin: "12px 0 0", border: "2px solid var(--accent)", borderRadius: 8, padding: 8, background: "var(--sel-bg)" };

/** T25 비밀번호 화면(DEC-155): 배포본에서 비밀번호가 설정됐고 인증되지 않았을 때만 문서 열기 화면 자리에 보인다. */
export function AuthScreen({ onSubmit, errorCode }: Props) {
  const t = useT();
  const id = useId();
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [standalone] = useState(isStandalone);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (busy || password === "") return;
    setBusy(true);
    try {
      await onSubmit(password);
    } finally {
      setBusy(false);
    }
  };

  return (
    <form data-testid="auth-form" onSubmit={submit} noValidate>
      <p className="open-desc" data-testid="auth-desc">
        {t("auth.required")}
      </p>
      {/* T32: 홈 화면 앱(standalone)으로 열렸을 때만 로그인 분리 안내(DEC-218 (6)). 설명 문단과 같은 클래스(DEC-160), 알림 영역 아님 */}
      {standalone && (
        <p className="open-desc" data-testid="auth-homescreen-notice">
          {t("auth.notice.homeScreen")}
        </p>
      )}
      <label htmlFor={id} style={LABEL}>
        {t("auth.label")}
      </label>
      <input
        id={id}
        type="password"
        name="password"
        autoComplete="current-password"
        data-testid="auth-password"
        value={password}
        onChange={(e) => setPassword(e.target.value)}
        style={INPUT}
      />
      <button type="submit" className="btn-primary btn-wide" data-testid="auth-submit" disabled={busy} style={{ marginTop: 12 }}>
        <span>{t("auth.submit")}</span>
        <ArrowIcon />
      </button>
      {errorCode && (
        <p data-testid="auth-error" data-code={errorCode} style={ERROR}>
          {t(errorKey(errorCode))}
        </p>
      )}
    </form>
  );
}
