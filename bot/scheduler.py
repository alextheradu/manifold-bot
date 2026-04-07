from datetime import datetime, timedelta, timezone
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.interval import IntervalTrigger
from bot.trader import Trader
from bot.ws_manager import WebSocketManager


class TradingScheduler:
    def __init__(
        self,
        trader: Trader,
        ws_manager: WebSocketManager,
        interval_minutes: int = 10,
    ):
        self.trader = trader
        self.ws = ws_manager
        self.interval = interval_minutes
        self._scheduler = AsyncIOScheduler(timezone="UTC")
        self._running = False
        self._paused = False

    def _next_run(self) -> datetime:
        return datetime.now(timezone.utc) + timedelta(minutes=self.interval)

    async def _execute(self):
        self._running = True
        next_run = self._next_run()
        self.ws.set_status("running", next_run.isoformat())
        await self.ws.broadcast({"type": "status", "data": {
            "bot_status": "running",
            "next_run_at": next_run.isoformat(),
        }})
        try:
            await self.trader.run_cycle()
        except Exception as e:
            await self.ws.broadcast({"type": "status", "data": {
                "bot_status": "error",
                "error": str(e),
            }})
        finally:
            self._running = False
            next_run = self._next_run()
            self.ws.set_status("idle", next_run.isoformat())
            await self.ws.broadcast({"type": "status", "data": {
                "bot_status": "idle",
                "next_run_at": next_run.isoformat(),
            }})

    def start(self):
        self._scheduler.add_job(
            self._execute,
            trigger=IntervalTrigger(minutes=self.interval),
            id="trading_cycle",
            replace_existing=True,
        )
        # Fire immediately on boot, then every N minutes
        self._scheduler.add_job(
            self._execute,
            id="trading_cycle_boot",
            replace_existing=True,
        )
        self._scheduler.start()

    async def pause(self):
        self._paused = True
        self._scheduler.pause_job("trading_cycle")
        self.ws.set_status("paused", None)
        await self.ws.broadcast({"type": "status", "data": {
            "bot_status": "paused",
            "next_run_at": None,
        }})

    async def resume(self):
        self._paused = False
        self._scheduler.resume_job("trading_cycle")
        next_run = self._next_run()
        self.ws.set_status("idle", next_run.isoformat())
        await self.ws.broadcast({"type": "status", "data": {
            "bot_status": "idle",
            "next_run_at": next_run.isoformat(),
        }})

    def stop(self):
        self._scheduler.shutdown(wait=False)
