"""Workspace isolation: one user cannot see or query another user's resources."""

from tests.conftest import make_workspace, register, upload_sample, wire_happy_path


def test_user_cannot_access_foreign_workspace(client):
    c, _ = client
    alice = register(c, email="alice@e.com")
    bob = register(c, email="bob@e.com")

    ws_a = make_workspace(c, alice, name="Alice WS")

    # Bob is not a member -> 404 (no existence leak)
    assert c.get(f"/api/v1/workspaces/{ws_a}", headers=bob).status_code == 404
    assert c.get(f"/api/v1/workspaces/{ws_a}/datasets", headers=bob).status_code == 404

    # Bob's listing does not include Alice's workspace
    mine = c.get("/api/v1/workspaces", headers=bob).json()
    assert all(w["id"] != ws_a for w in mine)


def test_user_cannot_read_foreign_dataset(client):
    c, provider = client
    wire_happy_path(provider)
    alice = register(c, email="alice2@e.com")
    bob = register(c, email="bob2@e.com")

    ws_a = make_workspace(c, alice)
    ds_a = upload_sample(c, alice, ws_a)

    # Bob tries to read Alice's dataset via his (nonexistent) access to her workspace
    assert c.get(f"/api/v1/workspaces/{ws_a}/datasets/{ds_a}", headers=bob).status_code == 404
