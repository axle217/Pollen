import pytest


@pytest.fixture()
def outbox(monkeypatch):
    sent = []
    monkeypatch.setattr(
        "app.mail.send",
        lambda to, subject, body, ics=None: sent.append(
            {"to": to, "subject": subject, "body": body, "ics": ics}
        ),
    )
    return sent


def test_admin_link_emailed_on_web_create(client, outbox):
    r = client.post(
        "/create",
        data={
            "title": "Standup",
            "slot": ["2026-12-22T09:00"],
            "email": "creator@example.com",
        },
        follow_redirects=False,
    )
    admin_token = r.headers["location"].split("/a/")[1].split("?")[0]
    assert len(outbox) == 1
    assert outbox[0]["to"] == "creator@example.com"
    assert admin_token in outbox[0]["body"]


def test_no_email_no_send(client, outbox):
    client.post(
        "/create",
        data={"title": "Standup", "slot": ["2026-12-22T09:00"]},
        follow_redirects=False,
    )
    assert outbox == []


def test_finalize_emails_ics(client, auth, outbox):
    body = client.post(
        "/api/v1/polls",
        json={
            "title": "Review",
            "notify_email": "creator@example.com",
            "slots": [{"starts_at": "2026-12-22T09:00:00"}],
        },
        headers=auth,
    ).json()
    outbox.clear()  # drop the creation email; we're testing finalize
    client.post(
        f"/api/v1/polls/{body['admin_token']}/finalize",
        json={"slot_id": body["slots"][0]["id"]},
        headers=auth,
    )
    assert len(outbox) == 1
    assert "BEGIN:VCALENDAR" in outbox[0]["ics"]


def test_unconfigured_smtp_logs_instead_of_sending(client):
    # The real send() with no SMTP host must not raise, just report False.
    from app import mail

    assert mail.send("x@example.com", "s", "b") is False
