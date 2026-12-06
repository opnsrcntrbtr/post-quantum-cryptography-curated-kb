export type QubitMood = "curious" | "verified" | "alert" | "celebrating";

export interface QubitMascotProps {
  mood: QubitMood;
  size?: number;
  ariaLabel?: string;
  className?: string;
}

const MOOD_TITLES: Record<QubitMood, string> = {
  curious: "Qubit is scanning lattice parameters",
  verified: "Qubit verified cryptographic integrity",
  alert: "Qubit detected an issue or warning",
  celebrating: "Qubit is celebrating completion",
};

export function QubitMascot({
  mood,
  size = 44,
  ariaLabel,
  className = "",
}: QubitMascotProps) {
  const label = ariaLabel ?? `Qubit the Lattice Owl (${mood})`;

  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      role="img"
      aria-label={label}
      data-mascot="qubit"
      data-mood={mood}
      className={`qubit-mascot qubit-mood-${mood} ${className}`.trim()}
    >
      <title>{MOOD_TITLES[mood]}</title>
      <defs>
        <linearGradient id="qubitBodyGrad" x1="12" y1="8" x2="52" y2="58" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#312e81" />
          <stop offset="55%" stopColor="#1e293b" />
          <stop offset="100%" stopColor="#0f172a" />
        </linearGradient>
        <linearGradient id="qubitBellyGrad" x1="20" y1="30" x2="44" y2="56" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#334155" />
          <stop offset="100%" stopColor="#1e293b" />
        </linearGradient>
        <linearGradient id="qubitAccentGrad" x1="16" y1="8" x2="48" y2="48" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#38bdf8" />
          <stop offset="100%" stopColor="#818cf8" />
        </linearGradient>
      </defs>

      {/* Ambient aura */}
      <circle
        cx="32"
        cy="34"
        r="26"
        className="qubit-aura"
        fill="url(#qubitAccentGrad)"
        fillOpacity="0.12"
      />

      {/* Ear tufts / Lattice crest */}
      <path
        d="M16 20L11 9L24 15Z"
        fill="url(#qubitBodyGrad)"
        stroke="#6366f1"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />
      <path
        d="M48 20L53 9L40 15Z"
        fill="url(#qubitBodyGrad)"
        stroke="#6366f1"
        strokeWidth="1.5"
        strokeLinejoin="round"
      />

      {/* Main owl body */}
      <rect
        x="14"
        y="14"
        width="36"
        height="40"
        rx="18"
        fill="url(#qubitBodyGrad)"
        stroke="#4f46e5"
        strokeWidth="1.6"
      />

      {/* Wings */}
      <path
        d="M14 31C9 33 8 42 13 47C15 44 16 38 15 31Z"
        fill="#1e293b"
        stroke="#4f46e5"
        strokeWidth="1.3"
      />
      <path
        d="M50 31C55 33 56 42 51 47C49 44 48 38 49 31Z"
        fill="#1e293b"
        stroke="#4f46e5"
        strokeWidth="1.3"
      />

      {/* Quantum-lattice forehead crest */}
      <path
        d="M32 10L37 15L32 20L27 15Z"
        fill="#0f172a"
        stroke="#38bdf8"
        strokeWidth="1.4"
      />
      <circle cx="32" cy="15" r="1.8" className="qubit-crest-core" fill="#38bdf8" />

      {/* Belly & lattice grid */}
      <ellipse cx="32" cy="43" rx="11" ry="9" fill="url(#qubitBellyGrad)" />
      <path
        d="M27 40L32 37L37 40M27 45L32 48L37 45M32 37V48"
        stroke="#38bdf8"
        strokeOpacity="0.45"
        strokeWidth="1.1"
        strokeLinecap="round"
      />

      {/* Eye sockets */}
      <circle cx="24" cy="27" r="6.5" fill="#0f172a" stroke="#64748b" strokeWidth="1.2" />
      <circle cx="40" cy="27" r="6.5" fill="#0f172a" stroke="#64748b" strokeWidth="1.2" />

      {/* Mood-specific eyes & expressions */}
      {mood === "curious" && (
        <g className="qubit-eyes-curious">
          <circle cx="24.8" cy="26.5" r="3" fill="#38bdf8" />
          <circle cx="40.8" cy="26.5" r="3" fill="#38bdf8" />
          <circle cx="25.6" cy="25.5" r="1" fill="#ffffff" />
          <circle cx="41.6" cy="25.5" r="1" fill="#ffffff" />
        </g>
      )}

      {mood === "verified" && (
        <g className="qubit-eyes-verified">
          <circle cx="24" cy="27" r="2.8" fill="#22c55e" />
          <circle cx="40" cy="27" r="2.8" fill="#22c55e" />
          <circle cx="25" cy="26" r="1" fill="#ffffff" />
          <circle cx="41" cy="26" r="1" fill="#ffffff" />
          {/* Verified shield badge */}
          <circle cx="49" cy="49" r="7" fill="#052e16" stroke="#22c55e" strokeWidth="1.5" />
          <path
            d="M45.8 49.2L48.1 51.5L52.4 46.8"
            stroke="#22c55e"
            strokeWidth="1.8"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        </g>
      )}

      {mood === "alert" && (
        <g className="qubit-eyes-alert">
          <path d="M19 22L28 24" stroke="#f59e0b" strokeWidth="1.6" strokeLinecap="round" />
          <path d="M45 22L36 24" stroke="#f59e0b" strokeWidth="1.6" strokeLinecap="round" />
          <circle cx="24" cy="27.5" r="2.8" fill="#f59e0b" />
          <circle cx="40" cy="27.5" r="2.8" fill="#f59e0b" />
          <circle cx="24" cy="27.5" r="1.1" fill="#0f172a" />
          <circle cx="40" cy="27.5" r="1.1" fill="#0f172a" />
          {/* Alert badge */}
          <circle cx="49" cy="49" r="7" fill="#451a03" stroke="#f59e0b" strokeWidth="1.5" />
          <path d="M49 45.5V49.5" stroke="#f59e0b" strokeWidth="1.8" strokeLinecap="round" />
          <circle cx="49" cy="52.2" r="1" fill="#f59e0b" />
        </g>
      )}

      {mood === "celebrating" && (
        <g className="qubit-eyes-celebrating">
          <path
            d="M20.5 27.5C21.5 25 26.5 25 27.5 27.5"
            stroke="#a78bfa"
            strokeWidth="2.1"
            strokeLinecap="round"
          />
          <path
            d="M36.5 27.5C37.5 25 42.5 25 43.5 27.5"
            stroke="#a78bfa"
            strokeWidth="2.1"
            strokeLinecap="round"
          />
          {/* Quantum sparkles */}
          <path
            d="M11 16L12.5 19L15.5 20.5L12.5 22L11 25L9.5 22L6.5 20.5L9.5 19Z"
            className="qubit-sparkle"
            fill="#fbbf24"
          />
          <path
            d="M53 14L54 16.5L56.5 17.5L54 18.5L53 21L52 18.5L49.5 17.5L52 16.5Z"
            className="qubit-sparkle"
            fill="#38bdf8"
          />
        </g>
      )}

      {/* Beak */}
      <path d="M29.5 30.5L34.5 30.5L32 34.5Z" fill="#f59e0b" />

      {/* Feet */}
      <path
        d="M25 54V57M23 57H27M39 54V57M37 57H41"
        stroke="#f59e0b"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </svg>
  );
}
