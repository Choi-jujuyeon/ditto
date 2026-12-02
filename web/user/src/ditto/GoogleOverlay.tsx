// 디자인의 구글 버튼 위에 구글이 그리는 버튼을 투명하게 겹친다.
// 구글 로그인은 구글이 그린 버튼을 눌러야 시작되고, 그 버튼의 모양은 바꿀 수 없기 때문이다.
import GoogleButton from "../GoogleButton";

type Props = { clientId: string; onCredential: (credential: string) => void };

export default function GoogleOverlay(props: Props) {
  return (
    <div style={{ position: "absolute", left: 0, top: 0, opacity: 0.01, transform: "scale(4)", transformOrigin: "0 0" }}>
      <GoogleButton {...props} />
    </div>
  );
}
