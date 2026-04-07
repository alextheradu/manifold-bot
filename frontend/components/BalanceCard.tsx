"use client";
import { useRef, useEffect, useState } from "react";
import { motion, AnimatePresence } from "motion/react";
import { TrendingUp, TrendingDown } from "lucide-react";
import { useAnimatedCounter } from "@/hooks/useAnimatedCounter";

interface Props {
  balance: number;
  portfolioValue: number;
  totalPnl: number;
}

const fmtInt = (n: number) =>
  `M${Math.abs(Math.round(n)).toLocaleString("en-US")}`;

const fmtShort = (n: number) =>
  `M${Math.abs(n).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;

export function BalanceCard({ balance, portfolioValue, totalPnl }: Props) {
  const isPositive = totalPnl >= 0;
  const balanceRef = useRef<HTMLSpanElement>(null);
  const prevBalance = useRef(balance);
  const [flashDir, setFlashDir] = useState<"up" | "down" | null>(null);

  // Flash ring + track direction on balance change
  useEffect(() => {
    if (prevBalance.current === balance) return;
    setFlashDir(balance > prevBalance.current ? "up" : "down");
    prevBalance.current = balance;
    const t = setTimeout(() => setFlashDir(null), 900);
    return () => clearTimeout(t);
  }, [balance]);

  useAnimatedCounter(balance, balanceRef, fmtInt, { duration: 0.85, ease: "power3.out" });

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, type: "spring" }}
      className="relative overflow-hidden bg-woodsmoke-light light:bg-athensgray-light shadow-(--shadow-inset) rounded-3xl p-8 border border-white/5 light:border-black/5 h-full"
    >
      {/* Lime glow blob */}
      <div className="absolute -top-16 -right-16 h-48 w-48 rounded-full bg-lime/5 blur-3xl pointer-events-none" />

      {/* Flash halo — green when up, red when down */}
      <AnimatePresence>
        {flashDir && (
          <motion.div
            key={flashDir + Date.now()}
            initial={{ opacity: 0.6, scale: 0.96 }}
            animate={{ opacity: 0, scale: 1.02 }}
            exit={{ opacity: 0 }}
            transition={{ duration: 0.85, ease: "easeOut" }}
            className={`absolute inset-0 rounded-3xl pointer-events-none border ${
              flashDir === "up" ? "border-lime/40" : "border-red-400/40"
            }`}
          />
        )}
      </AnimatePresence>

      <p className="text-xs font-mono uppercase tracking-widest text-white/25 light:text-black/30 mb-5">
        Balance
      </p>

      {/* Main balance — animated by GSAP via ref */}
      <div className="mb-1 flex items-end gap-3">
        <span
          ref={balanceRef}
          className="font-clash font-medium text-[clamp(42px,7vw,80px)] leading-none tracking-tight text-white light:text-black tabular-nums"
        >
          {fmtInt(balance)}
        </span>

        {/* Delta indicator — flashes in when balance moves */}
        <AnimatePresence>
          {flashDir && (
            <motion.span
              key={"delta-" + balance}
              initial={{ opacity: 0, y: flashDir === "up" ? 6 : -6, x: -4 }}
              animate={{ opacity: 1, y: 0, x: 0 }}
              exit={{ opacity: 0, y: flashDir === "up" ? -8 : 8 }}
              transition={{ duration: 0.35, ease: "easeOut" }}
              className={`mb-2 text-sm font-mono font-medium tabular-nums ${
                flashDir === "up" ? "text-lime" : "text-red-400"
              }`}
            >
              {flashDir === "up" ? "↑" : "↓"}
            </motion.span>
          )}
        </AnimatePresence>
      </div>

      <p className="text-sm text-white/30 light:text-black/30 mb-8">mana</p>

      {/* Divider */}
      <div className="h-px bg-white/5 light:bg-black/5 mb-6" />

      {/* Stats row */}
      <div className="grid grid-cols-2 gap-4">
        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-white/25 light:text-black/30 mb-1">
            Portfolio
          </p>
          <p className="font-clash font-medium text-2xl text-white/80 light:text-black/80">
            {fmtShort(portfolioValue)}
          </p>
        </div>

        <div>
          <p className="text-xs font-mono uppercase tracking-widest text-white/25 light:text-black/30 mb-1">
            Net P&amp;L
          </p>
          <div className="flex items-center gap-1.5">
            {isPositive
              ? <TrendingUp size={15} className="text-lime shrink-0" />
              : <TrendingDown size={15} className="text-red-400 shrink-0" />}
            <p className={`font-clash font-medium text-2xl ${isPositive ? "text-lime" : "text-red-400"}`}>
              {isPositive ? "+" : "−"}{fmtShort(totalPnl)}
            </p>
          </div>
        </div>
      </div>

      {/* P&L indicator bar */}
      {portfolioValue > 0 && (
        <div className="mt-6">
          <div className="h-0.5 w-full bg-white/5 light:bg-black/8 rounded-full overflow-hidden">
            <motion.div
              initial={{ width: 0 }}
              animate={{ width: `${Math.min(100, Math.max(0, (balance / portfolioValue) * 100))}%` }}
              transition={{ duration: 1.2, ease: "easeOut", delay: 0.3 }}
              className="h-full bg-lime/60 rounded-full"
            />
          </div>
        </div>
      )}
    </motion.div>
  );
}
