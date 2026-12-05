from pathlib import Path

import pytest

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
