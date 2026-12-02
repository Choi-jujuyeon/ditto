// Ditto 디자인의 index.html 을 옮긴 화면. 마크업과 style 은 디자인 파일 그대로다.
import { useEffect, useRef } from "react";
import { Link, useNavigate } from "react-router";
import { css, img, useTitle } from "@shared/ditto/runtime";

export default function Splash() {
  useTitle("Ditto · 시작 화면");
  // 디자인대로 3.6초 뒤에 로그인 화면으로 넘어간다. 화면 아무 곳이나 누르거나 Enter, Space 를 누르면 바로 넘어간다
  const navigate = useNavigate();
  const gone = useRef(false);
  const go = () => {
    if (gone.current) return;
    gone.current = true;
    navigate("/login");
  };
  useEffect(() => {
    const timer = window.setTimeout(go, 3600);
    const onKey = (e: KeyboardEvent) => {
      if (e.key !== "Enter" && e.key !== " ") return;
      e.preventDefault();
      go();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener("keydown", onKey);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  return (
  <div onClick={go} style={css("position: relative; width: 100%; min-height: max(var(--ditto-vh, 100vh), 1080px); box-sizing: border-box; overflow: hidden; background: #FFFFFF; font-family: 'Gmarket Sans', 'Cafe24 Ssurround air', 'Cafe24SsurroundAir', 'Cafe24 Ssurround Air', '카페24 써라운드 에어', 'Pretendard', 'Apple SD Gothic Neo', 'Malgun Gothic', system-ui, sans-serif; color: #14194D; display: flex; flex-direction: column")}>
   <img src={img("16adc4abd2b09311cefb9a71fe548764")} alt="" aria-hidden="true" className="drop" style={css("--r: -14deg; animation-delay: 0.15s; position: absolute; left: -90px; top: 300px; width: 300px; height: 98px; transform: rotate(-14deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
   <img src={img("7189d9c5d19956bad749ec88b1fa96eb")} alt="" aria-hidden="true" className="drop" style={css("--r: 8deg; animation-delay: 0.35s; position: absolute; left: 60px; bottom: 90px; width: 180px; height: 116px; transform: rotate(8deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
   <img src={img("b6963fac444323f5f32119311f6d460c")} alt="" aria-hidden="true" className="drop" style={css("--r: 12deg; animation-delay: 0.25s; position: absolute; right: -100px; top: 360px; width: 300px; height: 108px; transform: rotate(12deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
   <img src={img("93a96cb1b9621e46e92f4900d5d231ea")} alt="" aria-hidden="true" className="drop" style={css("--r: -8deg; animation-delay: 0.5s; position: absolute; right: 120px; bottom: 120px; width: 110px; height: 133px; transform: rotate(-8deg); filter: drop-shadow(0 18px 22px rgba(20,25,77,0.18));")} />
   <Link data-ref="setLink" to="/login" onClick={(e) => e.preventDefault()} aria-label="Ditto, 로그인 화면으로 이동" className="splash" style={css("position: relative; flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 28px; padding: 56px 24px; text-align: center; color: #14194D; text-decoration: none; cursor: default")}>
    <h1 className="fadein" style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 220px; line-height: 1; font-weight: 400; color: #14194D;")}>
     Ditto
    </h1>
    <p className="fadein2" style={css("margin: 0; font-family: 'Caprasimo', serif; font-size: 52px; line-height: 1.1; font-weight: 400; color: #14194D;")}>
     Meet your personal beauty twin.
    </p>
   </Link>
  </div>
  );
}
