export interface BalanceData {
  balance: number;
  portfolio_value: number;
  total_pnl: number;
}

export interface TradeRecord {
  id: number;
  market_id: string;
  market_question: string;
  market_url: string;
  action: "BUY" | "SELL";
  outcome: "YES" | "NO" | null;
  amount: number;
  probability_at_trade: number;
  shares: number | null;
  bet_id: string | null;
  pnl: number | null;
  executed_at: string;
}

export interface ThinkingEntry {
  id: number;
  market_id: string;
  market_question: string;
  search_queries: string[];
  search_summary: string;
  reasoning: string;
  decision: "BUY" | "SKIP";
  confidence?: number;
  created_at: string;
}

export interface BotEvent {
  id: number;
  level: "info" | "trade" | "error";
  message: string;
  created_at: string;
}

export interface BotStatus {
  bot_status: "idle" | "running" | "error" | "paused";
  next_run_at: string | null;
}

export interface DashboardState extends BalanceData, BotStatus {
  recent_trades: TradeRecord[];
  recent_thinking: ThinkingEntry[];
  recent_events: BotEvent[];
}

export type WsMessage =
  | { type: "balance"; data: BalanceData }
  | { type: "trade"; data: Partial<TradeRecord> }
  | { type: "thinking"; data: Partial<ThinkingEntry> }
  | { type: "event"; data: Partial<BotEvent> }
  | { type: "status"; data: BotStatus }
  | { type: "ping" };
