import asyncio
import os
import secrets
from contextlib import asynccontextmanager
from fastapi import BackgroundTasks, FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from bot.config import Settings
from bot.database import Database
from bot.manifold import ManifoldClient
from bot.brave_search import BraveSearchClient
from bot.llm import LLMClient
from bot.trader import Trader
from bot.ws_manager import WebSocketManager
from bot.scheduler import TradingScheduler


def create_app(settings: Settings | None = None) -> FastAPI:
    if settings is None:
        from bot.config import settings as _settings
        settings = _settings

    db = Database(settings.database_path)
    ws_manager = WebSocketManager()

    manifold = ManifoldClient(api_key=settings.manifold_api_key)
    brave = BraveSearchClient(
        api_key=settings.brave_search_api_key,
        base_url=settings.brave_search_base_url,
    )
    llm = LLMClient(
        api_key=settings.openrouter_api_key,
        model=settings.openrouter_model,
    )
    trader = Trader(
        manifold=manifold,
        brave=brave,
        llm=llm,
        db=db,
        ws_manager=ws_manager,
        max_bet=settings.max_bet_amount,
        max_turn_bet=settings.max_turn_bet_amount,
        min_edge=settings.min_edge_threshold,
        low_mana_threshold=settings.low_mana_threshold,
        low_mana_beg_cooldown_minutes=settings.low_mana_beg_cooldown_minutes,
    )
    scheduler = TradingScheduler(
        trader=trader,
        ws_manager=ws_manager,
        interval_minutes=settings.scheduler_interval_minutes,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await db.init()
        scheduler.start()
        yield
        scheduler.stop()
        await manifold.close()
        await brave.close()
        await db.close()

    app = FastAPI(title="Manifold Trading Bot", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/api/dashboard")
    async def dashboard():
        balance = await db.get_latest_balance() or {
            "balance": 0.0, "portfolio_value": 0.0, "total_pnl": 0.0
        }
        trades = await db.get_recent_trades(limit=20)
        thinking = await db.get_recent_thinking(limit=10)
        events = await db.get_recent_events(limit=30)
        return {
            "balance": balance["balance"],
            "portfolio_value": balance["portfolio_value"],
            "total_pnl": balance["total_pnl"],
            "recent_trades": trades,
            "recent_thinking": thinking,
            "recent_events": events,
            "bot_status": "paused" if scheduler._paused else ws_manager._bot_status,
            "next_run_at": None if scheduler._paused else ws_manager._next_run_at,
        }

    @app.get("/api/trades")
    async def get_trades(limit: int = 50):
        return await db.get_recent_trades(limit=limit)

    @app.get("/api/thinking")
    async def get_thinking(limit: int = 20):
        return await db.get_recent_thinking(limit=limit)

    @app.get("/api/events")
    async def get_events(limit: int = 50):
        return await db.get_recent_events(limit=limit)

    @app.get("/api/balance-history")
    async def get_balance_history():
        return await db.get_balance_history(limit=100)

    class RunNowRequest(BaseModel):
        password: str

    @app.post("/api/run-now")
    async def run_now(body: RunNowRequest, background_tasks: BackgroundTasks):
        if not settings.admin_password:
            raise HTTPException(403, "Admin password not configured")
        if not secrets.compare_digest(body.password, settings.admin_password):
            raise HTTPException(401, "Invalid password")
        if scheduler._running:
            raise HTTPException(409, "Cycle already running")
        background_tasks.add_task(scheduler._execute)
        return {"status": "started"}

    @app.post("/api/pause")
    async def pause_scheduler(body: RunNowRequest):
        if not settings.admin_password:
            raise HTTPException(403, "Admin password not configured")
        if not secrets.compare_digest(body.password, settings.admin_password):
            raise HTTPException(401, "Invalid password")
        if scheduler._paused:
            raise HTTPException(409, "Already paused")
        await scheduler.pause()
        return {"status": "paused"}

    @app.post("/api/resume")
    async def resume_scheduler(body: RunNowRequest):
        if not settings.admin_password:
            raise HTTPException(403, "Admin password not configured")
        if not secrets.compare_digest(body.password, settings.admin_password):
            raise HTTPException(401, "Invalid password")
        if not scheduler._paused:
            raise HTTPException(409, "Not paused")
        await scheduler.resume()
        return {"status": "resumed"}

    @app.websocket("/ws")
    async def websocket_endpoint(ws: WebSocket):
        await ws_manager.connect(ws)
        # Send current state on connect
        balance = await db.get_latest_balance()
        if balance:
            await ws.send_json({"type": "balance", "data": balance})
        try:
            while True:
                await asyncio.sleep(30)  # keep-alive ping
                await ws.send_json({"type": "ping"})
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            await ws_manager.disconnect(ws)

    # Serve the Next.js static export — must be mounted AFTER all API routes
    frontend_out = os.path.normpath(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "frontend", "out")
    )
    if os.path.isdir(frontend_out):
        app.mount("/", StaticFiles(directory=frontend_out, html=True), name="frontend")

    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("bot.main:app", host="0.0.0.0", port=8000, reload=True)
