"use client";
import { useState, useEffect, useCallback } from "react";
import { BalanceCard } from "@/components/BalanceCard";
import { BotStatus } from "@/components/BotStatus";
import { ThinkingFeed } from "@/components/ThinkingFeed";
import { TradeHistory } from "@/components/TradeHistory";
import { UpdatesFeed } from "@/components/UpdatesFeed";
import { ForceRunButton } from "@/components/ForceRunButton";
import { StopResumeButton } from "@/components/StopResumeButton";
import { useWebSocket } from "@/hooks/useWebSocket";
import { DashboardState, WsMessage } from "@/lib/types";

const EMPTY_STATE: DashboardState = {
  balance: 0,
  portfolio_value: 0,
  total_pnl: 0,
  recent_trades: [],
  recent_thinking: [],
  recent_events: [],
  bot_status: "idle",
  next_run_at: null,
};

export default function Dashboard() {
  const [state, setState] = useState<DashboardState>(EMPTY_STATE);
  const [hydrated, setHydrated] = useState(false);

  useEffect(() => {
    setHydrated(true);
    fetch("/api/dashboard")
      .then((r) => r.json())
      .then((data: DashboardState) => setState(data))
      .catch(() => {});
  }, []);

  const onMessage = useCallback((msg: WsMessage) => {
    setState((prev) => {
      switch (msg.type) {
        case "balance":
          return { ...prev, ...msg.data };
        case "trade":
          return {
            ...prev,
            recent_trades: [msg.data as DashboardState["recent_trades"][0], ...prev.recent_trades].slice(0, 50),
          };
        case "thinking":
          return {
            ...prev,
            recent_thinking: [msg.data as DashboardState["recent_thinking"][0], ...prev.recent_thinking].slice(0, 20),
          };
        case "event":
          return {
            ...prev,
            recent_events: [msg.data as DashboardState["recent_events"][0], ...prev.recent_events].slice(0, 100),
          };
        case "status":
          return { ...prev, ...msg.data };
        default:
          return prev;
      }
    });
  }, []);

  const { connected } = useWebSocket(onMessage);

  const yesCount = state.recent_trades.filter((t) => t.outcome === "YES").length;
  const noCount  = state.recent_trades.filter((t) => t.outcome === "NO").length;

  return (
    <main className="relative z-10 max-w-7xl mx-auto px-5 md:px-10 pt-12 pb-28">

      {/* ── Top nav bar ──────────────────────────────── */}
      <nav className="flex items-center justify-between mb-8">
        {hydrated && (
          <div className="flex items-center gap-2">
            <div className="relative h-1.5 w-1.5">
              {connected && (
                <span className="absolute inset-0 rounded-full bg-lime animate-[blink_1s_infinite]" />
              )}
              <span className={`absolute inset-0 rounded-full ${connected ? "bg-lime" : "bg-white/20"}`} />
            </div>
            <span className="text-xs font-mono uppercase tracking-widest text-white/30 light:text-black/30">
              {connected ? "Live" : "Offline"}
            </span>
          </div>
        )}
      </nav>

      {/* ── Row 1: Balance (2/3) + Status card (1/3) ── */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3 mb-3">
        <div className="md:col-span-2">
          <BalanceCard
            balance={state.balance}
            portfolioValue={state.portfolio_value}
            totalPnl={state.total_pnl}
          />
        </div>

        <div className="flex flex-col gap-3">
          {/* Status + Force run */}
          <div className="flex-1 bg-woodsmoke-light light:bg-athensgray-light shadow-(--shadow-inset) rounded-3xl p-6 border border-white/5 light:border-black/5">
            <BotStatus status={state.bot_status} nextRunAt={state.next_run_at} />
            <ForceRunButton disabled={state.bot_status === "running" || state.bot_status === "paused"} />
            <StopResumeButton
              paused={state.bot_status === "paused"}
              disabled={state.bot_status === "running"}
            />
          </div>

          {/* Quick stats */}
          <div className="bg-woodsmoke-light light:bg-athensgray-light shadow-(--shadow-inset) rounded-3xl p-5 border border-white/5 light:border-black/5">
            <p className="text-xs font-mono uppercase tracking-widest text-white/25 light:text-black/30 mb-4">
              Stats
            </p>
            <div className="space-y-3">
              {[
                { label: "Total trades", value: state.recent_trades.length, color: "text-white light:text-black" },
                { label: "YES bets",     value: yesCount,                   color: "text-lime" },
                { label: "NO bets",      value: noCount,                    color: "text-white/50 light:text-black/50" },
              ].map(({ label, value, color }) => (
                <div key={label} className="flex items-center justify-between">
                  <span className="text-sm text-white/40 light:text-black/40">{label}</span>
                  <span className={`font-clash font-medium text-lg tabular-nums ${color}`}>{value}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* ── Row 2: Thinking (1/2) + Activity (1/2) ───── */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-3">
        <ThinkingFeed entries={state.recent_thinking} />
        <UpdatesFeed  events={state.recent_events} />
      </div>

      {/* ── Row 3: Trade history ──────────────────────── */}
      <TradeHistory trades={state.recent_trades} />
    </main>
  );
}
