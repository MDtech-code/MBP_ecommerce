// LoadingScreen.tsx — branded boot screen: a spinning bike wheel on a moving
// road line. Pure code (SVG + CSS), no images, no text. Theme-aware via
// surface/dark tokens and the brand red. Honors prefers-reduced-motion.

interface LoadingScreenProps {
  /** Wheel size in px. */
  size?: number;
}

export default function LoadingScreen({ size = 72 }: LoadingScreenProps) {
  const hub = size / 2;
  const tireR = hub - 4;
  const rimR = tireR * 0.62;
  const spokeDegs = [0, 60, 120, 180, 240, 300];

  return (
    <div
      className="min-h-screen bg-surface dark:bg-dark flex items-center justify-center"
      role="status"
      aria-label="Loading"
    >
      <style>{`
        .ls-wheel { animation: ls-spin 0.9s linear infinite; }
        .ls-road { animation: ls-road 0.55s linear infinite; }
        @keyframes ls-spin { to { transform: rotate(360deg); } }
        @keyframes ls-road { to { stroke-dashoffset: -24; } }
        @media (prefers-reduced-motion: reduce) {
          .ls-wheel, .ls-road { animation: none; }
        }
      `}</style>

      <div className="flex flex-col items-center">
        <svg
          width={size}
          height={size}
          viewBox={`0 0 ${size} ${size}`}
          className="text-gray-800 dark:text-gray-200"
        >
          {/* tire */}
          <circle
            cx={hub}
            cy={hub}
            r={tireR}
            fill="none"
            stroke="currentColor"
            strokeWidth={Math.max(3, size * 0.07)}
          />
          {/* rim — brand red */}
          <circle
            cx={hub}
            cy={hub}
            r={rimR}
            fill="none"
            className="text-primary"
            stroke="currentColor"
            strokeWidth={Math.max(2, size * 0.035)}
          />
          {/* spokes + hub cap — the rotating part */}
          <g
            className="ls-wheel"
            style={{ transformOrigin: `${hub}px ${hub}px` }}
          >
            {spokeDegs.map((deg) => {
              const rad = (deg * Math.PI) / 180;
              return (
                <line
                  key={deg}
                  x1={hub}
                  y1={hub}
                  x2={hub + Math.cos(rad) * rimR}
                  y2={hub + Math.sin(rad) * rimR}
                  stroke="currentColor"
                  strokeWidth={Math.max(1.5, size * 0.02)}
                  strokeLinecap="round"
                />
              );
            })}
            <circle cx={hub} cy={hub} r={Math.max(3, size * 0.05)} fill="currentColor" />
          </g>
        </svg>

        {/* road line under the wheel — dashes travel left = the bike is moving */}
        <svg
          width={size * 2.2}
          height={10}
          viewBox="0 0 158 10"
          className="mt-3 text-gray-400 dark:text-gray-600"
        >
          <line
            x1={0}
            y1={5}
            x2={158}
            y2={5}
            stroke="currentColor"
            strokeWidth={3}
            strokeLinecap="round"
            strokeDasharray="12 12"
            className="ls-road"
          />
        </svg>
      </div>
    </div>
  );
}