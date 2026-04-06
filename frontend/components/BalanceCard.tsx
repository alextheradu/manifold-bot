"use client";
import { motion } from "motion/react";
import { TrendingUp, TrendingDown } from "lucide-react";

interface Props {
  balance: number;
  portfolioValue: number;
  totalPnl: number;
}

const fmt = (n: number) =>
  `M${Math.abs(n).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;

export function BalanceCard({ balance, portfolioValue, totalPnl }: Props) {
  const isPositive = totalPnl >= 0;

  return (
    <motion.div
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.6, type: "spring" }}
      className="relative overflow-hidden bg-woodsmoke-light light:bg-athensgray-light shadow-(--shadow-inset) rounded-3xl p-8 border border-white/5 light:border-black/5 h-full"
    >
      {/* Lime glow blob */}
      <div className="absolute -top-16 -right-16 h-48 w-48 rounded-full bg-lime/5 blur-3xl pointer-events-none" />

      <p className="text-xs font-mono uppercase tracking-widest text-white/25 light:text-black/30 mb-5">
        Balance
      </p>

      {/* Main balance */}
      <div className="mb-1">
        <span className="font-clash font-medium text-[clamp(42px,7vw,80px)] leading-none tracking-tight text-white light:text-black">
          {fmt(balance)}
        </span>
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
            {fmt(portfolioValue)}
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
              {isPositive ? "+" : "−"}{fmt(totalPnl)}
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
