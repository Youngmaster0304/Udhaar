from datetime import datetime, timedelta, timezone

from app.db import SessionLocal
from app.models import Customer, Entry


def _add_credit(customer_id: int, amount: int = 500, days_old: int = 40) -> None:
    with SessionLocal() as db:
        customer = db.query(Customer).filter(Customer.id == customer_id).one()
        db.add(
            Entry(
                shop_id=customer.shop_id,
                customer_id=customer.id,
                kind="credit",
                amount=amount,
                created_at=datetime.now(timezone.utc).replace(tzinfo=None)
                - timedelta(days=days_old),
            )
        )
        db.commit()


def _create_customer(client, name: str, phone: str, opt_in: bool) -> int:
    response = client.post(
        "/customers",
        json={
            "name": name,
            "phone": phone,
            "language": "hi",
            "whatsapp_opt_in": opt_in,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_auto_reminder_is_monthly_and_mock_only(client):
    customer_id = _create_customer(client, "Old Due", "9000000099", True)
    _add_credit(customer_id, 500, 40)

    status = client.get("/reminders/auto").json()
    assert status["mode"] == "mock"
    due = [row for row in status["customers"] if row["customer_id"] == customer_id]
    assert due and due[0]["sendable"] is True

    first = client.post("/reminders/auto/run?confirm=true").json()
    assert first["sent"] == 1

    second = client.post("/reminders/auto/run?confirm=true").json()
    assert second["sent"] == 0
    assert second["skipped"] == 1

    logs = client.get("/reminders/logs").json()
    assert len(logs) == 1
    assert logs[0]["status"] == "sent"
    assert logs[0]["provider"] == "mock"


def test_recent_credit_is_not_due(client):
    customer_id = _create_customer(client, "Fresh Due", "9000000098", True)
    _add_credit(customer_id, 200, 2)

    status = client.get("/reminders/auto").json()
    assert all(row["customer_id"] != customer_id for row in status["customers"])


def test_consent_can_be_toggled_and_blocks_send(client):
    customer_id = _create_customer(client, "No Consent", "9000000097", False)
    _add_credit(customer_id, 300, 45)

    status = client.get("/reminders/auto").json()
    row = next(item for item in status["customers"] if item["customer_id"] == customer_id)
    assert row["opted_in"] is False
    assert row["sendable"] is False

    consent = client.post(
        f"/customers/{customer_id}/consent", json={"whatsapp_opt_in": True}
    )
    assert consent.status_code == 200
    assert consent.json()["whatsapp_opt_in"] is True
