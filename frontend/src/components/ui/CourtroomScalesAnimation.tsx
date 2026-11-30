import { motion, useReducedMotion } from "framer-motion";

/**
 * Creative, theme-aligned legal animation representing the Scales of Justice,
 * balanced equity, and judicial authority with metallic brass accents.
 */
export function CourtroomScalesAnimation({
  size = 120,
  className = "",
}: {
  size?: number;
  className?: string;
}) {
  const reduce = useReducedMotion();

  // Proportions scaled to viewBox 0 0 160 160
  return (
    <div
      role="img"
      aria-label="Scales of Justice animated emblem"
      className={`relative grid place-items-center ${className}`}
      style={{ width: size, height: size }}
    >
      {/* Outer ambient radiant legal seal halo */}
      <motion.div
        aria-hidden
        className="absolute inset-0 rounded-full border border-dashed border-brass/35"
        animate={reduce ? undefined : { rotate: 360 }}
        transition={{ duration: 24, ease: "linear", repeat: Infinity }}
      />

      {/* Inner subtle concentric pulse ring */}
      <motion.div
        aria-hidden
        className="absolute inset-2 rounded-full border border-brass/20"
        animate={
          reduce
            ? undefined
            : {
                scale: [0.94, 1.05, 0.94],
                opacity: [0.35, 0.75, 0.35],
              }
        }
        transition={{ duration: 3.2, ease: "easeInOut", repeat: Infinity }}
      />

      {/* Central SVG illustration of the Scales of Justice */}
      <svg
        viewBox="0 0 160 160"
        className="h-full w-full drop-shadow-[0_2px_8px_rgba(180,138,68,0.22)]"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <linearGradient id="brassGrad" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#d8b26e" />
            <stop offset="50%" stopColor="#b48a44" />
            <stop offset="100%" stopColor="#7a5823" />
          </linearGradient>
          <linearGradient id="glowGrad" x1="0%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#f5e6c8" stopOpacity="0.8" />
            <stop offset="100%" stopColor="#b48a44" stopOpacity="0.1" />
          </linearGradient>
        </defs>

        {/* Steady Pedestal Base */}
        <path
          d="M50 142 H110 M58 136 H102 M70 130 H90"
          stroke="url(#brassGrad)"
          strokeWidth="3.5"
          strokeLinecap="round"
        />

        {/* Central Vertical Pillar */}
        <line
          x1="80"
          y1="34"
          x2="80"
          y2="130"
          stroke="url(#brassGrad)"
          strokeWidth="4"
          strokeLinecap="round"
        />

        {/* Decorative Pillar Rings & Finial */}
        <circle cx="80" cy="54" r="3.5" fill="url(#brassGrad)" />
        <circle cx="80" cy="115" r="4" fill="url(#brassGrad)" />
        
        {/* Supreme Finial / Star of Justice at Top */}
        <path
          d="M80 18 L83 26 L91 26 L85 31 L87 39 L80 34 L73 39 L75 31 L69 26 L77 26 Z"
          fill="url(#brassGrad)"
        />

        {/* Animated Pivoting Balance Beam */}
        <motion.g
          animate={reduce ? undefined : { rotate: [-8, 8, -8] }}
          transition={{ duration: 3.8, ease: "easeInOut", repeat: Infinity }}
          style={{ originX: "80px", originY: "44px" }}
        >
          {/* Central Fulcrum Hub */}
          <circle cx="80" cy="44" r="5.5" fill="url(#brassGrad)" stroke="#5c4118" strokeWidth="1" />

          {/* Crossbar Beam */}
          <line
            x1="28"
            y1="44"
            x2="132"
            y2="44"
            stroke="url(#brassGrad)"
            strokeWidth="3.5"
            strokeLinecap="round"
          />

          {/* Left End Ring */}
          <circle cx="28" cy="44" r="3" fill="none" stroke="url(#brassGrad)" strokeWidth="2" />
          {/* Right End Ring */}
          <circle cx="132" cy="44" r="3" fill="none" stroke="url(#brassGrad)" strokeWidth="2" />
        </motion.g>

        {/* Left Scale Pan (Petitioner / Evidence) Counter-balancing */}
        <motion.g
          animate={
            reduce
              ? undefined
              : {
                  y: [-5, 5, -5],
                  x: [1, -1, 1],
                }
          }
          transition={{ duration: 3.8, ease: "easeInOut", repeat: Infinity }}
        >
          {/* Fine Suspension Cords */}
          <line x1="28" y1="46" x2="16" y2="82" stroke="url(#brassGrad)" strokeWidth="1.2" opacity="0.85" />
          <line x1="28" y1="46" x2="40" y2="82" stroke="url(#brassGrad)" strokeWidth="1.2" opacity="0.85" />
          <line x1="28" y1="46" x2="28" y2="82" stroke="url(#brassGrad)" strokeWidth="1" strokeDasharray="2 2" opacity="0.6" />

          {/* Dish Pan */}
          <path
            d="M12 82 Q28 96 44 82 Z"
            fill="url(#glowGrad)"
            stroke="url(#brassGrad)"
            strokeWidth="2.2"
          />
          {/* Glowing Merit Weight in Pan */}
          <circle cx="28" cy="85" r="3" fill="#d8b26e" />
        </motion.g>

        {/* Right Scale Pan (Respondent / Law) Counter-balancing */}
        <motion.g
          animate={
            reduce
              ? undefined
              : {
                  y: [5, -5, 5],
                  x: [-1, 1, -1],
                }
          }
          transition={{ duration: 3.8, ease: "easeInOut", repeat: Infinity }}
        >
          {/* Fine Suspension Cords */}
          <line x1="132" y1="46" x2="120" y2="82" stroke="url(#brassGrad)" strokeWidth="1.2" opacity="0.85" />
          <line x1="132" y1="46" x2="144" y2="82" stroke="url(#brassGrad)" strokeWidth="1.2" opacity="0.85" />
          <line x1="132" y1="46" x2="132" y2="82" stroke="url(#brassGrad)" strokeWidth="1" strokeDasharray="2 2" opacity="0.6" />

          {/* Dish Pan */}
          <path
            d="M116 82 Q132 96 148 82 Z"
            fill="url(#glowGrad)"
            stroke="url(#brassGrad)"
            strokeWidth="2.2"
          />
          {/* Glowing Merit Weight in Pan */}
          <circle cx="132" cy="85" r="3" fill="#d8b26e" />
        </motion.g>

        {/* Floating Law Particles / Stars */}
        <motion.circle
          cx="42"
          cy="32"
          r="1.5"
          fill="#d8b26e"
          animate={reduce ? undefined : { opacity: [0.2, 0.9, 0.2], y: [0, -3, 0] }}
          transition={{ duration: 2.2, repeat: Infinity, ease: "easeInOut" }}
        />
        <motion.circle
          cx="118"
          cy="30"
          r="1.8"
          fill="#d8b26e"
          animate={reduce ? undefined : { opacity: [0.3, 1, 0.3], y: [0, -4, 0] }}
          transition={{ duration: 2.7, repeat: Infinity, ease: "easeInOut", delay: 0.5 }}
        />
      </svg>
    </div>
  );
}
