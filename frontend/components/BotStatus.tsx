"use client";
import { useEffect, useState } from "react";

interface Props {
  status: "idle" | "running" | "error" | "paused";
  nextRunAt: string | null;
}

function useCountdown(target: string | null): string {
  const [display, setDisplay] = useState("—");

  useEffect(() => {
    if (!target) { setDisplay("—"); return; }
    const tick = () => {
      const diff = new Date(target).getTime() - Date.now();
      if (diff <= 0) { setDisplay("now"); return; }
      const m = Math.floor(diff / 60000);
      const s = Math.floor((diff % 60000) / 1000);
      setDisplay(`${m}:${s.toString().padStart(2, "0")}`);
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, [target]);

  return display;
}

const CFG = {
  idle:    { dot: "bg-white/30",   label: "Idle" },
  running: { dot: "bg-lime",       label: "Running" },
  error:   { dot: "bg-red-400",    label: "Error" },
  paused:  { dot: "bg-amber-400",  label: "Paused" },
};

export function BotStatus({ status, nextRunAt }: Props) {
  const countdown = useCountdown(nextRunAt);
  const cfg = CFG[status];

  return (
    <div className="flex items-start justify-between">
      <div className="flex items-center gap-2.5">
        <div className="relative h-2 w-2 mt-0.5 shrink-0">
          {status === "running" && (
            <span className="absolute inset-0 rounded-full bg-lime animate-[blink_1s_infinite]" />
          )}
          <span className={`absolute inset-0 rounded-full ${cfg.dot}`} />
        </div>
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-white/25 light:text-black/30">
            Status
          </p>
          <p className="font-clash font-medium text-white light:text-black leading-tight">
            {cfg.label}
          </p>
        </div>
      </div>

      {status !== "running" && (
        <div className="text-right">
          <p className="text-xs font-mono uppercase tracking-widest text-white/25 light:text-black/30">
            Next
          </p>
          <p className="font-clash font-medium text-white/60 light:text-black/60 leading-tight tabular-nums">
            {countdown}
          </p>
        </div>
      )}
    </div>
  );
}
