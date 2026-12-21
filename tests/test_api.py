from datetime import date
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient

import api.main as main

ROW = {
    "stock_code": "22197", "forecast_week": date(2011, 12, 5), "data_through": date(2011, 11, 28),
    "forecast_units": Decimal("1998.3"), "model_units": Decimal("1591.4"),
    "baseline_units": Decimal("2405.2"),
}


class FakeDb:
    def __init__(self):
        self.rows, self.calls, self.error = [], [], None

    def __call__(self, sql, params=()):
        self.calls.append((sql, params))
        if self.error:
            raise self.error
        return self.rows


@pytest.fixture
def db(monkeypatch):
    fake = FakeDb()
    monkeypatch.setattr(main, "query", fake)
    return fake


@pytest.fixture
def client(db):
    return TestClient(main.app)


def test_health_ok(client, db):
    db.rows = [{"ok": 1}]
    r = client.get("/health")
    assert r.status_code == 200 and r.json() == {"status": "ok"}


def test_health_is_503_when_the_database_is_down(client, db):
    db.error = RuntimeError("connection refused")
    assert client.get("/health").status_code == 503


def test_model_info_404_when_no_run_exists(client, db):
    assert client.get("/model-info").status_code == 404


def test_unknown_sku_is_404(client, db):
    r = client.get("/forecast/NOTACODE")
    assert r.status_code == 404 and "NOTACODE" in r.json()["detail"]


def test_forecast_converts_values_and_uppercases_the_code(client, db):
    db.rows = [ROW]
    body = client.get("/forecast/abc").json()
    assert db.calls[-1][1] == ("ABC",)
    assert body["forecast_units"] == 1998.3          # Decimal became a plain number
    assert body["forecast_week"] == "2011-12-05"     # date became a string


def test_top_passes_the_limit_to_the_query(client, db):
    db.rows = [ROW]
    r = client.get("/forecast?top=5")
    assert r.status_code == 200 and len(r.json()) == 1
    assert db.calls[-1][1] == (5,)


@pytest.mark.parametrize("top", [0, 101])
def test_top_rejects_out_of_range_values(client, top):
    assert client.get(f"/forecast?top={top}").status_code == 422