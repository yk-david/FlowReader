interface Props {
  text: string;
  testId?: string;
}

/** 구간 요청 대기 표시(DEC-077): 글자 + 장식 막대. 진행률을 알 수 없으므로 퍼센트·progressbar를 쓰지 않고, 알림은 앱 셸 한 곳이다. */
export function PreparingIndicator({ text, testId }: Props) {
  return (
    <div className="preparing" data-testid="preparing-indicator">
      <p data-testid={testId}>{text}</p>
      <div className="preparing-bar" data-testid="preparing-bar" aria-hidden="true">
        <div className="preparing-bar-chunk" data-testid="preparing-bar-chunk" />
      </div>
    </div>
  );
}
