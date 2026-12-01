"use client";

import { useEffect, useRef } from "react";

export function SilkWaveBackground() {
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    if (videoRef.current) {
      videoRef.current.defaultPlaybackRate = 0.75;
      videoRef.current.playbackRate = 0.75;
    }
  }, []);

  return (
    <div
      aria-hidden="true"
      className="pointer-events-none fixed inset-0 overflow-hidden bg-[#050506]"
    >
      <video
        ref={videoRef}
        autoPlay
        loop
        muted
        playsInline
        preload="auto"
        onLoadedMetadata={(e) => {
          e.currentTarget.defaultPlaybackRate = 0.75;
          e.currentTarget.playbackRate = 0.75;
        }}
        className="absolute inset-0 h-full w-full object-cover scale-[1.02]"
        src="/backgrounds/waves-loop.mp4"
      />
      <div className="absolute inset-0 bg-black/45" />
      <div
        className="absolute inset-0"
        style={{
          background:
            "radial-gradient(circle at 50% 45%, transparent 20%, rgba(5,5,6,0.72) 100%)",
        }}
      />
    </div>
  );
}
