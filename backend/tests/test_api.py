"""Every REST endpoint gets a test. Uses the demo seed, no real data."""
from urllib.parse import unquote


def customers(client):
    response = client.get("/customers")
    assert response.status_code == 200
    return {row["name"]: row for row in response.json()}


def add_entry(client, customer_id, amount, intent="add_credit", confidence=0.95):
    return client.post(
        "/entries",
        json={
            "intent": intent,
            "customer_id": customer_id,
            "amount": amount,
            "confidence": confidence,
            "transcript": f"{amount} {'udhar' if intent == 'add_credit' else 'jama'}",
            "alternatives": [],
        },
    )


def test_health_and_shop(client):
    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    shop = client.get("/shop")
    assert shop.status_code == 200
    assert shop.json()["name"] == "Chai Corner"


def test_seed_has_five_customers(client):
    rows = customers(client)
    assert len(rows) == 5
    assert {"Sharma", "Ramesh", "Sunita", "Imran", "Lakshmi"} <= set(rows)
    assert all(row["balance"] == 0 for row in rows.values())


def test_parse_save_summary_balance_undo_flow(client):
    rows = customers(client)
    sharma = rows["Sharma"]

    parsed = client.post(
        "/parse",
        json={"transcript": "Sharma ji char so pachas udhar", "confidence": 0.95},
    )
    assert parsed.status_code == 200
    body = parsed.json()
    assert body["intent"] == "add_credit"
    assert body["amount"] == 450
    assert body["customer"]["name"] == "Sharma"
    assert body["should_save"] is True
    assert body["needs_clarification"] is False

    created = add_entry(client, sharma["id"], 450)
    assert created.status_code == 201
    entry = created.json()
    assert entry["type"] == "credit"
    assert entry["balance_after"] == 450

    balance = client.get(f"/customers/{sharma['id']}/balance").json()
    assert balance["balance"] == 450
    assert balance["credit_total"] == 450

    summary = client.get("/summary/today").json()
    assert summary["credit_total"] >= 450
    assert summary["entry_count"] >= 1
    assert any(row["id"] == entry["id"] for row in summary["entries"])

    history = client.get(f"/customers/{sharma['id']}/entries")
    assert history.status_code == 200
    assert history.json()[0]["id"] == entry["id"]

    undone = client.post(f"/entries/{entry['id']}/undo")
    assert undone.status_code == 200
    assert undone.json()["status"] == "undone"
    assert undone.json()["balance_after"] == 0

    assert client.get(f"/customers/{sharma['id']}/balance").json()["balance"] == 0
    again = client.post(f"/entries/{entry['id']}/undo")
    assert again.status_code == 409


def test_payment_reduces_balance(client):
    ramesh = customers(client)["Ramesh"]
    assert add_entry(client, ramesh["id"], 500).status_code == 201
    payment = add_entry(client, ramesh["id"], 200, intent="record_payment")
    assert payment.status_code == 201
    assert payment.json()["balance_after"] == 300

    summary = client.get("/summary/today").json()
    assert summary["payment_total"] == 200
    assert summary["net_change"] == summary["credit_total"] - summary["payment_total"]


def test_entry_validation(client):
    sharma = customers(client)["Sharma"]
    low = add_entry(client, sharma["id"], 100, confidence=0.4)
    assert low.status_code == 422
    assert "Confidence" in low.json()["detail"]

    unknown = add_entry(client, 99999, 100)
    assert unknown.status_code == 404

    zero = add_entry(client, sharma["id"], 0)
    assert zero.status_code == 422

    missing = client.post("/entries", json={"intent": "add_credit"})
    assert missing.status_code == 422


def test_parse_amount_clarification_and_resolution(client):
    ambiguous = client.post(
        "/parse",
        json={
            "transcript": "Sharma ji char so udhar",
            "alternatives": [
                {"transcript": "Sharma ji char so pachas udhar", "confidence": 0.9}
            ],
        },
    )
    assert ambiguous.status_code == 200
    body = ambiguous.json()
    assert body["should_save"] is False
    assert body["needs_clarification"] is True
    assert body["clarification"]["type"] == "amount"
    assert len(body["clarification"]["options"]) >= 2

    resolved = client.post(
        "/parse",
        json={
            "transcript": "Sharma ji char so udhar",
            "alternatives": [
                {"transcript": "Sharma ji char so pachas udhar", "confidence": 0.9}
            ],
            "resolved_amount": 450,
        },
    )
    assert resolved.json()["should_save"] is True
    assert resolved.json()["amount"] == 450


def test_parse_low_confidence_and_new_customer(client):
    low = client.post(
        "/parse", json={"transcript": "Sharma ji 450 udhar", "confidence": 0.5}
    ).json()
    assert low["should_save"] is False
    assert low["clarification"]["type"] == "repeat"

    new = client.post("/parse", json={"transcript": "Vikram ko 200 udhar"}).json()
    assert new["should_save"] is False
    assert new["proposed_customer"] == "Vikram"
    assert new["clarification"]["type"] == "new_customer"

    created = client.post("/customers", json={"name": "Vikram", "language": "hi"})
    assert created.status_code == 201
    vikram_id = created.json()["id"]

    resolved = client.post(
        "/parse",
        json={"transcript": "Vikram ko 200 udhar", "resolved_customer_id": vikram_id},
    ).json()
    assert resolved["should_save"] is True
    assert resolved["customer"]["id"] == vikram_id


def test_balance_query_and_summary_intents_are_enriched(client):
    sharma = customers(client)["Sharma"]
    add_entry(client, sharma["id"], 300)
    balance = client.post("/parse", json={"transcript": "Sharma ka balance kitna hai"}).json()
    assert balance["intent"] == "balance_query"
    assert balance["data"]["balance"] == 300
    assert "300" in balance["reply_text"]

    summary = client.post("/parse", json={"transcript": "aaj ka hisab batao"}).json()
    assert summary["intent"] == "daily_summary"
    assert summary["data"]["credit_total"] == 300


def test_create_customer_and_duplicate(client):
    first = client.post("/customers", json={"name": "Mohan", "language": "hi"})
    assert first.status_code == 201
    assert first.json()["balance"] == 0
    duplicate = client.post("/customers", json={"name": "Mohan"})
    assert duplicate.status_code == 409


def test_reminder_drafts_all_tones_and_languages(client):
    sharma = customers(client)["Sharma"]
    add_entry(client, sharma["id"], 450)
    seen = set()
    for tone in ("gentle", "firm", "festival"):
        for language in ("hi", "en"):
            response = client.post(
                "/reminders/draft",
                json={"customer_id": sharma["id"], "tone": tone, "language": language},
            )
            assert response.status_code == 200
            body = response.json()
            assert body["auto_send"] is False
            assert "₹450" in body["message"]
            assert "Chai Corner" in body["message"]
            assert body["wa_link"].startswith("https://wa.me/")
            assert "text=" in body["wa_link"]
            lowered = body["message"].lower()
            for banned in ("defaulter", "sharam", "last warning", "police"):
                assert banned not in lowered
            seen.add(body["message"])
    assert len(seen) == 6

    no_due = client.post(
        "/reminders/draft", json={"customer_id": customers(client)["Sunita"]["id"]}
    )
    assert no_due.status_code == 400

    unknown = client.post("/reminders/draft", json={"customer_id": 99999})
    assert unknown.status_code == 404


def test_reminder_whatsapp_text_is_prefilled(client):
    sharma = customers(client)["Sharma"]
    add_entry(client, sharma["id"], 100)
    body = client.post(
        "/reminders/draft", json={"customer_id": sharma["id"], "tone": "gentle"}
    ).json()
    text = unquote(body["wa_link"].split("text=", 1)[1])
    assert text == body["message"]


def test_stt_mock_endpoint(client):
    response = client.post(
        "/stt/transcribe", json={"hint": "Ramesh ko 100 udhar", "language": "hi"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["transcript"] == "Ramesh ko 100 udhar"
    assert 0 <= body["confidence"] <= 1
    assert body["alternatives"]


def test_delete_shop_data(client):
    sharma = customers(client)["Sharma"]
    add_entry(client, sharma["id"], 100)
    blocked = client.delete("/shop/data")
    assert blocked.status_code == 400
    deleted = client.delete("/shop/data?confirm=true")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"]["customers"] == 5
    assert client.get("/customers").json() == []
    assert client.get("/summary/today").json()["entry_count"] == 0


def test_cors_headers(client):
    response = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_missing_customer_endpoints_return_404(client):
    assert client.get("/customers/99999/balance").status_code == 404
    assert client.get("/customers/99999/entries").status_code == 404
    assert client.post("/entries/99999/undo").status_code == 404
