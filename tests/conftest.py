import os
from pathlib import Path
from urllib.parse import quote
from uuid import uuid4

import psycopg
import pytest
from psycopg import sql

from recon.config import DEFAULT_SETTINGS
from recon.model import BankLine, Event, Order
from recon.parse import read_bank_lines, read_events, read_orders

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="session")
def data_dir() -> Path:
    """The three exports exactly as Harbourline sent them."""
    return DATA_DIR


@pytest.fixture(scope="session")
def exports(data_dir: Path) -> tuple[list[Order], list[Event], list[BankLine]]:
    """The three exports, parsed."""
    return (
        read_orders(data_dir / "orders.csv", DEFAULT_SETTINGS),
        read_events(data_dir / "stripe_events.jsonl"),
        read_bank_lines(data_dir / "bank_settlements.csv", DEFAULT_SETTINGS),
    )


@pytest.fixture
def database_url():
    """DATABASE_URL pointed at a fresh schema that is dropped afterwards."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL is not set")
    schema = f"test_{uuid4().hex[:12]}"
    with psycopg.connect(url, autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        try:
            separator = "&" if "?" in url else "?"
            yield f"{url}{separator}options={quote(f'-c search_path={schema}')}"
        finally:
            admin.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
