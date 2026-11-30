"""Week 13: estimate_delivery and create_order_draft. No model and no API key are needed.

'Now' is fixed to 30 Nov 2026 10:00, and orders are written to a temporary folder.
"""
import json
import sys
from datetime import datetime
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

import tools
from tools import create_order_draft, estimate_delivery


@pytest.fixture(autouse=True)
def fixed_time_and_orders_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(tools, "_now", lambda: datetime(2026, 11, 30, 10, 0))
    monkeypatch.setenv("SHOPBUDDY_ORDERS_DIR", str(tmp_path))
    return tmp_path


# ---------- estimate_delivery ----------

def test_delivery_same_day_before_cutoff():
    r = estimate_delivery("SHOP-FL1", "Medeu", "2026-11-30")      # 10:00 < cutoff 14:00
    assert r["possible"] is True and r["earliest_date"] == "2026-11-30" and r["cost_kzt"] == 1500


def test_delivery_after_cutoff_moves_to_next_day(monkeypatch):
    monkeypatch.setattr(tools, "_now", lambda: datetime(2026, 11, 30, 15, 0))
    r = estimate_delivery("SHOP-FL1", "Medeu", "2026-11-30")
    assert r["possible"] is False and r["earliest_date"] == "2026-12-01"
    assert estimate_delivery("SHOP-FL1", "Medeu", "2026-12-01")["possible"] is True


def test_delivery_district_not_served_is_answer_not_error():
    r = estimate_delivery("SHOP-FL2", "Zhetysu", "2026-12-02")    # Zhetysu exists, but FL2 does not go there
    assert "error" not in r and r["possible"] is False and "does not deliver" in r["reason"]


def test_delivery_free_from_threshold():
    assert estimate_delivery("SHOP-FL1", "Medeu", "2026-12-01", order_total_kzt=25000)["cost_kzt"] == 0
    assert estimate_delivery("SHOP-FL1", "Medeu", "2026-12-01", order_total_kzt=24999)["cost_kzt"] == 1500


def test_delivery_rejects_bad_input():
    assert "error" in estimate_delivery("SHOP-XX", "Medeu", "2026-12-01")
    assert "error" in estimate_delivery("SHOP-FL1", "Atlantis", "2026-12-01")
    assert "error" in estimate_delivery("SHOP-FL1", "Medeu", "tomorrow")
    assert "error" in estimate_delivery("SHOP-FL1", "Medeu", "2026-02-30")   # not a real date
    assert "error" in estimate_delivery("SHOP-FL1", "Medeu", "2026-11-29")   # past
    assert "error" in estimate_delivery("SHOP-FL1", "Medeu", "2027-06-01")   # too far ahead
    assert "error" in estimate_delivery("SHOP-FL1", "Medeu", "2026-12-01", order_total_kzt=-1)


# ---------- create_order_draft ----------

ITEM = {"shop_id": "SHOP-FL1", "product_id": "F1-103", "quantity": 2}     # tulips, 12 000 each


def test_order_without_confirmation_creates_nothing(fixed_time_and_orders_dir):
    r = create_order_draft("demo-user", [ITEM], "Medeu", "2026-12-01")    # confirmed defaults to False
    assert r["created"] is False
    assert list(fixed_time_and_orders_dir.iterdir()) == []


def test_order_confirmed_writes_file_with_correct_total():
    r = create_order_draft("demo-user", [ITEM], "Medeu", "2026-12-01", confirmed=True)
    assert r["created"] is True
    assert r["items_total_kzt"] == 24000 and r["delivery_total_kzt"] == 1500 and r["total_kzt"] == 25500
    saved = json.loads(Path(r["path"]).read_text(encoding="utf-8"))
    assert saved["user_id"] == "demo-user" and saved["items"][0]["name"].startswith("Mixed tulips")


def test_order_refuses_out_of_stock_and_too_many(fixed_time_and_orders_dir):
    r = create_order_draft("demo-user", [{"shop_id": "SHOP-FL2", "product_id": "F2-201", "quantity": 1}],
                           "Medeu", "2026-12-01", confirmed=True)                       # 0 in stock
    assert r["created"] is False and r["problems"]
    r = create_order_draft("demo-user", [{"shop_id": "SHOP-FL1", "product_id": "F1-104", "quantity": 5}],
                           "Medeu", "2026-12-01", confirmed=True)                       # only 3 left
    assert r["created"] is False and "only 3 available" in r["problems"][0]
    assert list(fixed_time_and_orders_dir.iterdir()) == []


def test_order_refuses_unserved_district_or_early_date():
    r = create_order_draft("demo-user", [ITEM], "Alatau", "2026-12-01", confirmed=True)  # FL1 not in Alatau
    assert r["created"] is False and "does not deliver" in r["problems"][0]
    clothes = {"shop_id": "SHOP-CL1", "product_id": "C1-101", "quantity": 1}
    r = create_order_draft("demo-user", [clothes], "Turksib", "2026-12-01", confirmed=True)  # needs 2 days
    assert r["created"] is False and "earliest" in r["problems"][0]


def test_order_rejects_bad_arguments():
    assert "error" in create_order_draft("demo-user", [], "Medeu", "2026-12-01", confirmed=True)
    assert "error" in create_order_draft("demo-user", "F1-103", "Medeu", "2026-12-01", confirmed=True)
    assert "error" in create_order_draft("demo-user", [{"product_id": "F1-103"}], "Medeu", "2026-12-01",
                                         confirmed=True)
    assert "error" in create_order_draft("../../etc", [ITEM], "Medeu", "2026-12-01", confirmed=True)
    assert create_order_draft("demo-user", [ITEM], "Medeu", "2026-12-01", confirmed="yes")["created"] is False
