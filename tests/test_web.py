import re


def _public_token(page_text: str) -> str:
    return re.search(r"/p/([A-Za-z0-9_-]+)", page_text).group(1)


def _create_poll(client):
    r = client.post(
        "/create",
        data={
            "title": "Lunch",
            "slot": ["2026-12-20T12:00", "2026-12-21T12:30"],
            "duration": "60",
            "timezone": "Europe/Paris",
        },
        follow_redirects=False,
    )
    assert r.status_code == 303
    admin_token = r.headers["location"].split("/a/")[1].split("?")[0]
    return admin_token


def test_web_create_and_vote(client):
    admin_token = _create_poll(client)
    admin_page = client.get(f"/a/{admin_token}")
    assert admin_page.status_code == 200
    assert "/p/" in admin_page.text

    public_token = _public_token(admin_page.text)
    page = client.get(f"/p/{public_token}")
    assert page.status_code == 200
    assert "Lunch" in page.text

    slot_ids = re.findall(r'name="slot_(\d+)"', page.text)
    assert slot_ids
    data = {"name": "Grace"}
    for sid in set(slot_ids):
        data[f"slot_{sid}"] = "yes"
    r = client.post(f"/p/{public_token}/vote", data=data, follow_redirects=False)
    assert r.status_code == 303
    assert "Grace" in client.get(f"/p/{public_token}").text


def test_admin_token_not_exposed_on_public_page(client):
    admin_token = _create_poll(client)
    admin_page = client.get(f"/a/{admin_token}")
    public_token = _public_token(admin_page.text)
    assert admin_token not in client.get(f"/p/{public_token}").text


def test_request_key_stored(client):
    r = client.post(
        "/request-key", data={"email": "dev@corp.com", "use_case": "panel scheduling"}
    )
    assert r.status_code == 200
    assert "Request received" in r.text
