"use client";

import { motion, useReducedMotion } from "motion/react";

const SILK_PATHS = [
  {
    d: "M-120 180 C 220 340, 420 60, 760 260 C 1080 450, 1240 120, 1580 280",
    grad: "url(#silkGrad1)",
    width: 1.8,
    duration: 14,
    yRange: [-14, 14, -14],
    xRange: [-18, 18, -18],
    delay: 0,
  },
  {
    d: "M-140 240 C 200 410, 460 120, 780 320 C 1100 520, 1280 180, 1580 350",
    grad: "url(#silkGrad1)",
    width: 1.4,
    duration: 17,
    yRange: [12, -16, 12],
    xRange: [14, -14, 14],
    delay: 0.6,
  },
  {
    d: "M-100 320 C 260 470, 500 200, 820 390 C 1140 580, 1300 260, 1580 420",
    grad: "url(#silkGrad2)",
    width: 1.2,
    duration: 19,
    yRange: [-10, 16, -10],
    xRange: [-12, 16, -12],
    delay: 1.2,
  },
  {
    d: "M-140 520 C 180 360, 480 620, 820 460 C 1140 310, 1300 560, 1580 440",
    grad: "url(#silkGrad2)",
    width: 1.6,
    duration: 15,
    yRange: [16, -12, 16],
    xRange: [16, -16, 16],
    delay: 0.4,
  },
  {
    d: "M-100 600 C 240 430, 520 690, 860 530 C 1180 380, 1320 630, 1580 520",
    grad: "url(#silkGrad1)",
    width: 1.3,
    duration: 18,
    yRange: [-14, 12, -14],
    xRange: [-16, 12, -16],
    delay: 1.0,
  },
  {
    d: "M-80 690 C 260 520, 560 760, 900 610 C 1200 470, 1340 700, 1580 600",
    grad: "url(#silkGrad2)",
    width: 1.1,
    duration: 21,
    yRange: [10, -14, 10],
    xRange: [12, -12, 12],
    delay: 1.6,
  },
];

export function SilkWaveBackground() {
  const shouldReduceMotion = useReducedMotion();

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 overflow-hidden bg-[#050506]"
    >
      {/* Subtle gold atmospheric light blooms */}
      <div
        className="absolute -top-[20%] left-[15%] h-[70vh] w-[70vw] rounded-full opacity-[0.14] blur-[120px]"
        style={{
          background:
            "radial-gradient(circle, rgba(251,191,36,0.28) 0%, rgba(217,119,6,0.09) 45%, transparent 75%)",
        }}
      />
      <div
        className="absolute -bottom-[25%] right-[10%] h-[65vh] w-[65vw] rounded-full opacity-[0.12] blur-[130px]"
        style={{
          background:
            "radial-gradient(circle, rgba(245,158,11,0.24) 0%, rgba(180,83,9,0.08) 50%, transparent 75%)",
        }}
      />

      {/* Animated gold flowing silk-ridge stripes */}
      <svg
        className="absolute inset-0 h-full w-full opacity-80"
        viewBox="0 0 1440 900"
        preserveAspectRatio="xMidYMid slice"
        fill="none"
      >
        <defs>
          <linearGradient id="silkGrad1" x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#705018" stopOpacity="0.06" />
            <stop offset="45%" stopColor="#D99A28" stopOpacity="0.78" />
            <stop offset="70%" stopColor="#F3CE7D" stopOpacity="0.65" />
            <stop offset="100%" stopColor="#FFE2D4" stopOpacity="0.06" />
          </linearGradient>
          <linearGradient id="silkGrad2" x1="100%" y1="0%" x2="0%" y2="100%">
            <stop offset="0%" stopColor="#705018" stopOpacity="0.04" />
            <stop offset="50%" stopColor="#F3CE7D" stopOpacity="0.62" />
            <stop offset="100%" stopColor="#705018" stopOpacity="0.04" />
          </linearGradient>
          <filter id="silkGlow" x="-10%" y="-10%" width="120%" height="120%">
            <feGaussianBlur stdDeviation="2.5" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>
        <g filter="url(#silkGlow)">
          {SILK_PATHS.map((p, idx) => (
            <motion.path
              key={idx}
              d={p.d}
              stroke={p.grad}
              strokeWidth={p.width}
              animate={
                shouldReduceMotion
                  ? undefined
                  : {
                      y: p.yRange,
                      x: p.xRange,
                      opacity: [0.65, 1, 0.65],
                    }
              }
              transition={
                shouldReduceMotion
                  ? undefined
                  : {
                      duration: p.duration,
                      repeat: Infinity,
                      ease: "easeInOut",
                      delay: p.delay,
                    }
              }
            />
          ))}
        </g>
      </svg>
    </div>
  );
}
