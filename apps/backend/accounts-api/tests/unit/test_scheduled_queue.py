import asyncio
from unittest.mock import AsyncMock, patch

from accounts_api.banking_extras import process_due_scheduled_transfers


def test_worker_stops_on_empty_queue():
    async def run():
        with patch("accounts_api.banking_extras.process_one_due_scheduled_transfer",
                   new=AsyncMock(side_effect=[True, True, False])) as claim:
            assert await process_due_scheduled_transfers(object(), batch_size=20) == 2
            assert claim.await_count == 3

    asyncio.run(run())


def test_worker_obeys_batch_budget():
    async def run():
        with patch("accounts_api.banking_extras.process_one_due_scheduled_transfer",
                   new=AsyncMock(return_value=True)) as claim:
            assert await process_due_scheduled_transfers(object(), batch_size=3) == 3
            assert claim.await_count == 3

    asyncio.run(run())
