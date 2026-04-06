import pytest
import pytest_asyncio


@pytest_asyncio.fixture
async def db(tmp_path):
    db_path = str(tmp_path / "test.db")
    from bot.database import Database
    database = Database(db_path)
    await database.init()
    yield database
    await database.close()
