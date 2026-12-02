from tests.conftest import register


def test_register_login_me(client):
    c, _ = client
    r = c.post(
        "/api/v1/auth/register",
        json={"email": "u@e.com", "password": "password123", "full_name": "U"},
    )
    assert r.status_code == 201
    tokens = r.json()["tokens"]
    assert tokens["access_token"] and tokens["refresh_token"]

    r = c.post("/api/v1/auth/login", json={"email": "u@e.com", "password": "password123"})
    assert r.status_code == 200
    headers = {"Authorization": f"Bearer {r.json()['tokens']['access_token']}"}

    me = c.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["email"] == "u@e.com"


def test_duplicate_email_rejected(client):
    c, _ = client
    register(c, email="dup@e.com")
    r = c.post("/api/v1/auth/register", json={"email": "dup@e.com", "password": "password123"})
    assert r.status_code == 409


def test_wrong_password_rejected(client):
    c, _ = client
    register(c, email="x@e.com", password="password123")
    r = c.post("/api/v1/auth/login", json={"email": "x@e.com", "password": "wrongpass1"})
    assert r.status_code == 401


def test_protected_route_requires_token(client):
    c, _ = client
    assert c.get("/api/v1/auth/me").status_code == 401
    assert c.get("/api/v1/workspaces").status_code == 401
    assert c.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_refresh_issues_new_access(client):
    c, _ = client
    r = c.post("/api/v1/auth/register", json={"email": "r@e.com", "password": "password123"})
    refresh = r.json()["tokens"]["refresh_token"]
    rr = c.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert rr.status_code == 200
    assert rr.json()["access_token"]
    # an access token cannot be used where a refresh token is expected
    access = r.json()["tokens"]["access_token"]
    assert c.post("/api/v1/auth/refresh", json={"refresh_token": access}).status_code == 401
