"use client";
import { useRef, useEffect } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Radio, Zap, AlertTriangle } from "lucide-react";
import { BotEvent } from "@/lib/types";
import { formatEstTime } from "@/lib/time";

interface Props {
  events: Partial<BotEvent>[];
}

const LEVEL = {
  info:  { Icon: Radio,         color: "text-white/25 light:text-black/25",  dot: "bg-white/20",  rowGlow: "" },
  trade: { Icon: Zap,           color: "text-lime",                          dot: "bg-lime",       rowGlow: "border-l-2 border-lime/30 pl-3 -ml-3" },
  error: { Icon: AlertTriangle, color: "text-red-400",                       dot: "bg-red-400",    rowGlow: "border-l-2 border-red-400/30 pl-3 -ml-3" },
};

export function UpdatesFeed({ events }: Props) {
  const scrollRef = useRef<HTMLDivElement>(null);
  const prevCount = useRef(events.length);

  // Scroll to top whenever a new event is prepended
  useEffect(() => {
    if (events.length > prevCount.current && scrollRef.current) {
      scrollRef.current.scrollTo({ top: 0, behavior: "smooth" });
    }
    prevCount.current = events.length;
  }, [events.length]);

  return (
    <div className="bg-woodsmoke-light light:bg-athensgray-light shadow-(--shadow-inset) rounded-3xl border border-white/5 light:border-black/5 flex flex-col min-h-64">
      <div className="flex items-center gap-2 px-6 pt-5 pb-4 border-b border-white/5 light:border-black/5 shrink-0">
        <Radio size={13} className="text-white/25" />
        <span className="text-xs font-mono uppercase tracking-widest text-white/25 light:text-black/30">
          Activity
        </span>
        {events.length > 0 && (
          <span className="ml-auto text-xs font-mono text-white/15">{events.length}</span>
        )}
      </div>

      <div
        ref={scrollRef}
        className="flex-1 overflow-y-auto max-h-[420px] px-4 py-2 scroll-smooth"
        style={{ scrollbarWidth: "none" }}
      >
        {events.length === 0 ? (
          <p className="py-10 text-center text-sm text-white/20 light:text-black/20">
            No activity yet
          </p>
        ) : (
          <AnimatePresence initial={false}>
            {events.map((event, i) => {
              const level = (event.level ?? "info") as keyof typeof LEVEL;
              const { Icon, color, dot, rowGlow } = LEVEL[level] ?? LEVEL.info;
              return (
                <motion.div
                  key={event.id ?? i}
                  initial={{ opacity: 0, y: -10, scaleY: 0.92 }}
                  animate={{ opacity: 1, y: 0, scaleY: 1 }}
                  exit={{ opacity: 0, height: 0, marginBottom: 0 }}
                  transition={{ duration: 0.22, ease: "easeOut" }}
                  className={`flex items-start gap-3 py-2.5 border-b border-white/[0.04] light:border-black/[0.04] last:border-b-0 ${rowGlow}`}
                >
                  <div className="flex items-center gap-1.5 mt-0.5 shrink-0">
                    <div className={`h-1 w-1 rounded-full ${dot}`} />
                    <Icon size={11} className={color} />
                  </div>
                  <div className="flex-1 min-w-0">
                    <p className={`text-sm leading-snug ${level === "trade" ? "text-white/80 light:text-black/80" : "text-white/60 light:text-black/60"}`}>
                      {event.message}
                    </p>
                    {event.created_at && (
                      <p className="text-[11px] font-mono text-white/18 light:text-black/20 mt-0.5 tabular-nums">
                        {formatEstTime(event.created_at, { includeSeconds: true })}
                      </p>
                    )}
                  </div>
                </motion.div>
              );
            })}
          </AnimatePresence>
        )}
      </div>
    </div>
  );
}
