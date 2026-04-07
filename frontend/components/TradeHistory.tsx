"use client";
import { motion, AnimatePresence } from "motion/react";
import { ArrowUpRight, TrendingUp, TrendingDown } from "lucide-react";
import { TradeRecord } from "@/lib/types";
import { formatEstTime } from "@/lib/time";

interface Props {
  trades: Partial<TradeRecord>[];
}

function tradeColors(trade: Partial<TradeRecord>) {
  const isSell = trade.action === "SELL";

  if (isSell) {
    const pnl = trade.pnl ?? 0;
    const profitable = pnl >= 0;
    return {
      pill: profitable
        ? "bg-lime/10 text-lime border border-lime/20"
        : "bg-amber-400/10 text-amber-400 border border-amber-400/20",
      label: `SELL ${trade.outcome ?? ""}`,
      amountColor: profitable ? "text-lime" : "text-amber-400",
      PnLIcon: profitable ? TrendingUp : TrendingDown,
      pnlColor: profitable ? "text-lime" : "text-amber-400",
      rowAccent: profitable ? "hover:bg-lime/[0.03]" : "hover:bg-amber-400/[0.03]",
    };
  }

  const isYes = trade.outcome === "YES";
  return {
    pill: isYes
      ? "bg-lime/10 text-lime border border-lime/15"
      : "bg-red-400/10 text-red-400 border border-red-400/15",
    label: trade.outcome ?? "—",
    amountColor: isYes ? "text-white/50 light:text-black/50" : "text-white/40 light:text-black/40",
    PnLIcon: null,
    pnlColor: "",
    rowAccent: isYes ? "hover:bg-lime/[0.02]" : "hover:bg-red-400/[0.02]",
  };
}

export function TradeHistory({ trades }: Props) {
  const buys  = trades.filter((t) => t.action !== "SELL").length;
  const sells = trades.filter((t) => t.action === "SELL").length;

  return (
    <div className="bg-woodsmoke-light light:bg-athensgray-light shadow-(--shadow-inset) rounded-3xl border border-white/5 light:border-black/5">
      {/* Header */}
      <div className="flex items-center justify-between px-6 pt-5 pb-4 border-b border-white/5 light:border-black/5">
        <span className="text-xs font-mono uppercase tracking-widest text-white/25 light:text-black/30">
          Trade History
        </span>
        <div className="flex items-center gap-3">
          {sells > 0 && (
            <span className="text-[11px] font-mono text-amber-400/50">
              {sells} sold
            </span>
          )}
          {buys > 0 && (
            <span className="text-[11px] font-mono text-lime/50">
              {buys} bought
            </span>
          )}
          <span className="text-xs font-mono text-white/15 light:text-black/20">
            {trades.length}
          </span>
        </div>
      </div>

      {trades.length === 0 ? (
        <p className="py-10 text-center text-sm text-white/20 light:text-black/20 px-6">
          No trades yet
        </p>
      ) : (
        <div className="px-4">
          <AnimatePresence initial={false}>
            {trades.map((trade, i) => {
              const colors = tradeColors(trade);
              const { PnLIcon } = colors;
              const isSell = trade.action === "SELL";

              return (
                <motion.div
                  key={trade.id ?? i}
                  initial={{ opacity: 0, x: -8, backgroundColor: isSell ? "rgba(251,191,36,0.06)" : "rgba(74,222,128,0.06)" }}
                  animate={{ opacity: 1, x: 0, backgroundColor: "rgba(0,0,0,0)" }}
                  transition={{ duration: 0.3, delay: Math.min(i * 0.03, 0.3) }}
                  className={`flex items-center gap-3 py-3.5 border-b border-white/[0.05] light:border-black/[0.05] last:border-b-0 group -mx-2 px-2 rounded-xl transition-colors ${colors.rowAccent}`}
                >
                  {/* Action + outcome pill */}
                  <span className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-mono font-medium tabular-nums ${colors.pill}`}>
                    {colors.label}
                  </span>

                  {/* Market question */}
                  <p className="flex-1 min-w-0 text-sm text-white/65 light:text-black/65 truncate">
                    {trade.market_question}
                  </p>

                  {/* Amount + probability + PnL */}
                  <div className="shrink-0 text-right hidden sm:block">
                    <p className={`text-sm font-mono tabular-nums ${colors.amountColor}`}>
                      {isSell ? "+" : "−"}M{trade.amount?.toFixed(0)}
                    </p>
                    <div className="flex items-center justify-end gap-1 mt-0.5">
                      {isSell && PnLIcon && trade.pnl != null ? (
                        <>
                          <PnLIcon size={10} className={colors.pnlColor} />
                          <p className={`text-[11px] font-mono tabular-nums ${colors.pnlColor}`}>
                            {trade.pnl >= 0 ? "+" : ""}M{trade.pnl.toFixed(1)}
                          </p>
                        </>
                      ) : (
                        <p className="text-[11px] font-mono text-white/20 light:text-black/20">
                          @ {((trade.probability_at_trade ?? 0) * 100).toFixed(0)}%
                        </p>
                      )}
                    </div>
                  </div>

                  {/* Time */}
                  {trade.executed_at && (
                    <p className="shrink-0 text-[11px] font-mono text-white/20 light:text-black/20 hidden md:block w-24 text-right tabular-nums">
                      {formatEstTime(trade.executed_at)}
                    </p>
                  )}

                  {/* Link */}
                  {trade.market_url && (
                    <a
                      href={trade.market_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      onClick={(e) => e.stopPropagation()}
                      className="shrink-0 text-white/15 group-hover:text-lime/70 transition-colors"
                    >
                      <ArrowUpRight
                        size={14}
                        className="group-hover:translate-x-0.5 group-hover:-translate-y-0.5 transition-transform duration-150"
                      />
                    </a>
                  )}
                </motion.div>
              );
            })}
          </AnimatePresence>
        </div>
      )}
    </div>
  );
}
