import React from "react";

interface AnimatedScalesLogoProps {
  className?: string;
  size?: "sm" | "md" | "lg";
}

export const AnimatedScalesLogo: React.FC<AnimatedScalesLogoProps> = ({
  className = "",
  size = "md",
}) => {
  const sizeClasses = {
    sm: "w-24 h-20",
    md: "w-44 h-36",
    lg: "w-64 h-52",
  }[size];

  return (
    <div className={`relative flex items-center justify-center ${sizeClasses} ${className}`}>
      <style>{`
        @keyframes balanceRock {
          0%, 100% { transform: rotate(0deg); }
          25% { transform: rotate(4.5deg); }
          75% { transform: rotate(-4.5deg); }
        }
        @keyframes panRockLeft {
          0%, 100% { transform: translateY(0px) rotate(0deg); }
          25% { transform: translateY(-7px) rotate(-4.5deg); }
          75% { transform: translateY(7px) rotate(4.5deg); }
        }
        @keyframes panRockRight {
          0%, 100% { transform: translateY(0px) rotate(0deg); }
          25% { transform: translateY(7px) rotate(-4.5deg); }
          75% { transform: translateY(-7px) rotate(4.5deg); }
        }
        .scales-anim-balance {
          animation: balanceRock 5s ease-in-out infinite;
          transform-origin: 100px 42px;
        }
        .scales-anim-pan-left {
          animation: panRockLeft 5s ease-in-out infinite;
          transform-origin: 45px 55px;
        }
        .scales-anim-pan-right {
          animation: panRockRight 5s ease-in-out infinite;
          transform-origin: 155px 55px;
        }
      `}</style>

      <svg
        className="w-full h-full"
        viewBox="0 0 200 160"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        aria-hidden="true"
      >
        {/* Central Pillar & Base (Deep Courtroom Walnut & Brass) */}
        <path
          d="M100 20v115M80 135h40M70 145h60"
          stroke="#493225"
          strokeWidth="4.5"
          strokeLinecap="round"
        />
        <circle cx="100" cy="22" r="6" fill="#A27A4C" stroke="#2F2018" strokeWidth="2" />

        {/* Oscillating Crossbeam */}
        <g className="scales-anim-balance">
          <path d="M45 42h110" stroke="#865436" strokeWidth="4" strokeLinecap="round" />
          <circle cx="45" cy="42" r="4" fill="#A27A4C" />
          <circle cx="155" cy="42" r="4" fill="#A27A4C" />

          {/* Left Pan */}
          <g className="scales-anim-pan-left">
            <path d="M45 42L25 90M45 42L65 90" stroke="#A27A4C" strokeWidth="1.8" />
            <path d="M20 90c0 14 50 14 50 0z" fill="url(#nyayaJudicialGrad)" stroke="#493225" strokeWidth="1.75" />
          </g>

          {/* Right Pan */}
          <g className="scales-anim-pan-right">
            <path d="M155 42L135 90M155 42L175 90" stroke="#A27A4C" strokeWidth="1.8" />
            <path d="M130 90c0 14 50 14 50 0z" fill="url(#nyayaJudicialGrad)" stroke="#493225" strokeWidth="1.75" />
          </g>
        </g>

        <defs>
          <linearGradient id="nyayaJudicialGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FFFDF8" />
            <stop offset="100%" stopColor="#E9DDC8" />
          </linearGradient>
        </defs>
      </svg>
    </div>
  );
};

export default AnimatedScalesLogo;
