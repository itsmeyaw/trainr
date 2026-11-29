// Vippy – VIP mascot (purple speech bubble with stethoscope)
// Usage: <Mascot state="hi" size={160} />
// States: "hi" (waves), "think" (thinking dots, for loading), "happy" (big smile + wave)

type MascotState = "hi" | "think" | "happy";

interface MascotProps {
  state?: MascotState;
  size?: number;
  className?: string;
}

const MOUTHS: Record<MascotState, string> = {
  hi: "M108 128 Q120 140 132 128",
  think: "M112 132 Q120 130 128 132",
  happy: "M104 124 Q120 148 136 124",
};

const css = `
@keyframes vippy-bob { 0%,100% { transform: translateY(0) } 50% { transform: translateY(-6px) } }
@keyframes vippy-wave { 0%,100% { transform: rotate(0) } 50% { transform: rotate(-25deg) } }
@keyframes vippy-blink { 0%,92%,100% { transform: scaleY(1) } 96% { transform: scaleY(.1) } }
@keyframes vippy-dot { 0%,100% { opacity: .3 } 50% { opacity: 1 } }
.vippy-body { animation: vippy-bob 2.4s ease-in-out infinite; }
.vippy-eye { animation: vippy-blink 4s infinite; transform-box: fill-box; transform-origin: center; }
.vippy-arm.waving { animation: vippy-wave .5s ease-in-out infinite; transform-box: fill-box; transform-origin: 90% 90%; }
.vippy-dot { animation: vippy-dot 1.2s ease-in-out infinite; }
.vippy-dot:nth-child(2) { animation-delay: .2s; }
.vippy-dot:nth-child(3) { animation-delay: .4s; }
.vippy-mouth { transition: d .3s; }
@media (prefers-reduced-motion: reduce) {
  .vippy-body, .vippy-eye, .vippy-arm.waving, .vippy-dot { animation: none; }
}
`;

export default function Mascot({ state = "hi", size = 160, className }: MascotProps) {
  const waving = state === "hi" || state === "happy";

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 240 240"
      role="img"
      aria-label={state === "think" ? "Vippy is thinking" : "Vippy, the VIP mascot"}
      className={className}
    >
      <style>{css}</style>
      <g className="vippy-body">
        {/* body (speech bubble) */}
        <path
          d="M40 110 Q40 40 120 40 Q200 40 200 110 Q200 175 125 178 L100 205 L104 176 Q40 170 40 110 Z"
          fill="#AFA9EC"
        />
        {/* shine */}
        <path d="M60 95 Q66 62 100 54" stroke="#EEEDFE" strokeWidth={8} fill="none" strokeLinecap="round" opacity={0.7} />
        {/* eyes */}
        <ellipse className="vippy-eye" cx={95} cy={105} rx={11} ry={13} fill="#26215C" />
        <ellipse className="vippy-eye" cx={145} cy={105} rx={11} ry={13} fill="#26215C" />
        <circle cx={99} cy={100} r={4} fill="#fff" />
        <circle cx={149} cy={100} r={4} fill="#fff" />
        {/* cheeks */}
        <ellipse cx={78} cy={128} rx={10} ry={6} fill="#ED93B1" opacity={0.7} />
        <ellipse cx={162} cy={128} rx={10} ry={6} fill="#ED93B1" opacity={0.7} />
        {/* mouth */}
        <path className="vippy-mouth" d={MOUTHS[state]} stroke="#26215C" strokeWidth={4} fill="none" strokeLinecap="round" />
        {/* stethoscope */}
        <path d="M88 150 Q120 178 152 150" stroke="#534AB7" strokeWidth={4} fill="none" strokeLinecap="round" />
        <circle cx={120} cy={168} r={9} fill="#5DCAA5" stroke="#0F6E56" strokeWidth={3} />
        {/* arm */}
        <g className={`vippy-arm${waving ? " waving" : ""}`}>
          <path d="M198 120 Q222 104 214 84" stroke="#AFA9EC" strokeWidth={14} fill="none" strokeLinecap="round" />
        </g>
        {/* thinking dots */}
        {state === "think" && (
          <g>
            <circle className="vippy-dot" cx={190} cy={40} r={5} fill="#7F77DD" />
            <circle className="vippy-dot" cx={206} cy={28} r={6} fill="#7F77DD" />
            <circle className="vippy-dot" cx={224} cy={14} r={7} fill="#7F77DD" />
          </g>
        )}
      </g>
    </svg>
  );
}
