POLL = {
    "title": "Team retro",
    "slots": [
        {"starts_at": "2026-12-15T10:00:00"},
        {"starts_at": "2026-12-16T14:00:00", "duration_minutes": 45},
    ],
}


def test_api_requires_key(client):
    assert client.post("/api/v1/polls", json=POLL).status_code == 401
    bad = {"Authorization": "Bearer plk_wrong"}
    assert client.post("/api/v1/polls", json=POLL, headers=bad).status_code == 401


def test_create_vote_finalize_flow(client, auth):
    created = client.post("/api/v1/polls", json=POLL, headers=auth)
    assert created.status_code == 201
    body = created.json()
    assert body["admin_token"] and body["public_url"]
    public_token = body["public_url"].rsplit("/", 1)[-1]
    slot_ids = [s["id"] for s in body["slots"]]

    vote = client.post(
        f"/api/v1/polls/{public_token}/votes",
        json={"name": "Ada", "answers": {str(slot_ids[0]): "yes", str(slot_ids[1]): "ifneedbe"}},
        headers=auth,
    )
    assert vote.status_code == 201
    assert vote.json()["slots"][0]["counts"]["yes"] == 1

    # public token must not work for admin operations
    denied = client.post(
        f"/api/v1/polls/{public_token}/finalize", json={"slot_id": slot_ids[0]}, headers=auth
    )
    assert denied.status_code == 404

    final = client.post(
        f"/api/v1/polls/{body['admin_token']}/finalize",
        json={"slot_id": slot_ids[0]},
        headers=auth,
    )
    assert final.status_code == 200
    assert final.json()["final_slot_id"] == slot_ids[0]


def test_invalid_answer_rejected(client, auth):
    body = client.post("/api/v1/polls", json=POLL, headers=auth).json()
    token = body["public_url"].rsplit("/", 1)[-1]
    slot_id = body["slots"][0]["id"]
    r = client.post(
        f"/api/v1/polls/{token}/votes",
        json={"name": "Mallory", "answers": {str(slot_id): "maybe???"}},
        headers=auth,
    )
    assert r.status_code == 422


def test_delete_requires_admin_token(client, auth):
    body = client.post("/api/v1/polls", json=POLL, headers=auth).json()
    public_token = body["public_url"].rsplit("/", 1)[-1]
    assert client.delete(f"/api/v1/polls/{public_token}", headers=auth).status_code == 404
    assert client.delete(f"/api/v1/polls/{body['admin_token']}", headers=auth).status_code == 204
    assert client.get(f"/api/v1/polls/{public_token}", headers=auth).status_code == 404
