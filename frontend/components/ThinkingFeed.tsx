"use client";
import { useState, useRef } from "react";
import { motion, AnimatePresence } from "motion/react";
import gsap from "gsap";
import { useGSAP } from "@gsap/react";
import { SplitText } from "gsap/SplitText";
import { Brain, ChevronDown } from "lucide-react";
import { ThinkingEntry } from "@/lib/types";
import { formatEstTime } from "@/lib/time";

gsap.registerPlugin(SplitText);

interface Props {
  entries: Partial<ThinkingEntry>[];
}

function ThinkingRow({ entry, index }: { entry: Partial<ThinkingEntry>; index: number }) {
  const [expanded, setExpanded] = useState(index === 0);
  const reasoningRef = useRef<HTMLParagraphElement>(null);

  useGSAP(() => {
    if (!expanded || !reasoningRef.current || !entry.reasoning) return;
    const split = new SplitText(reasoningRef.current, { type: "words", mask: "words" });
    gsap.from(split.words, {
      yPercent: 120,
      opacity: 0,
      duration: 0.45,
      stagger: 0.015,
      ease: "back.out(1.4)",
      delay: 0.05,
    });
    return () => split.revert();
  }, [expanded]);

  const isSkip = entry.decision === "SKIP";
  const conf   = entry.confidence ?? 0;

  return (
    <div className="border-t border-white/[0.06] light:border-black/[0.06] first:border-t-0">
      <button
        onClick={() => setExpanded((v) => !v)}
        className="w-full text-left py-4 flex items-start gap-3 group"
      >
        <span className={`shrink-0 mt-0.5 rounded-full px-2 py-0.5 text-[10px] font-mono font-medium ${
          isSkip
            ? "bg-white/5 text-white/25 light:text-black/30"
            : "bg-lime/10 text-lime border border-lime/20"
        }`}>
          {entry.decision ?? "…"}
        </span>

        <div className="flex-1 min-w-0">
          <p className="text-sm text-white/70 light:text-black/70 leading-snug line-clamp-2 group-hover:text-white light:group-hover:text-black transition-colors">
            {entry.market_question}
          </p>
          {entry.created_at && (
            <p className="text-[11px] font-mono text-white/20 light:text-black/20 mt-1">
              {formatEstTime(entry.created_at, { includeSeconds: true })}
            </p>
          )}
        </div>

        <ChevronDown
          size={13}
          className={`shrink-0 mt-1 text-white/20 transition-transform duration-200 ${expanded ? "rotate-180" : ""}`}
        />
      </button>

      <AnimatePresence initial={false}>
        {expanded && (
          <motion.div
            key="body"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.28, ease: "easeInOut" }}
            className="overflow-hidden"
          >
            <div className="pb-4 pl-14 pr-1 space-y-3">
              {entry.confidence !== undefined && (
                <div className="flex items-center gap-3">
                  <div className="flex-1 h-0.5 bg-white/8 rounded-full overflow-hidden">
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{ width: `${conf * 100}%` }}
                      transition={{ duration: 0.7, ease: "easeOut" }}
                      className="h-full bg-lime/60 rounded-full"
                    />
                  </div>
                  <span className="text-[11px] font-mono text-white/30 tabular-nums shrink-0">
                    {(conf * 100).toFixed(0)}%
                  </span>
                </div>
              )}
              {entry.reasoning && (
                <p
                  ref={reasoningRef}
                  className="text-[13px] text-white/45 light:text-black/50 leading-relaxed"
                >
                  {entry.reasoning}
                </p>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

export function ThinkingFeed({ entries }: Props) {
  return (
    <div className="bg-woodsmoke-light light:bg-athensgray-light shadow-(--shadow-inset) rounded-3xl border border-white/5 light:border-black/5 flex flex-col min-h-64">
      <div className="flex items-center gap-2 px-6 pt-5 pb-4 border-b border-white/5 light:border-black/5 shrink-0">
        <Brain size={13} className="text-white/25" />
        <span className="text-xs font-mono uppercase tracking-widest text-white/25 light:text-black/30">
          Thinking
        </span>
        {entries.length > 0 && (
          <span className="ml-auto text-xs font-mono text-white/15">{entries.length}</span>
        )}
      </div>

      <div className="px-6 overflow-y-auto max-h-[420px]">
        {entries.length === 0 ? (
          <p className="py-10 text-center text-sm text-white/20 light:text-black/20">
            Waiting for first cycle…
          </p>
        ) : (
          <AnimatePresence initial={false}>
            {entries.map((e, i) => (
              <motion.div
                key={e.id ?? `${e.market_id}-${i}`}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ duration: 0.25 }}
              >
                <ThinkingRow entry={e} index={i} />
              </motion.div>
            ))}
          </AnimatePresence>
        )}
      </div>
    </div>
  );
}
