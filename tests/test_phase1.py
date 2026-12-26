from sqlalchemy import select
from app.models import User, AuditLog
from app.security import hash_password, verify_password
from app.audit import verify_audit_chain

def create_user(Session, username, role):
    with Session() as db:
        user = User(username=username, password_hash=hash_password("CorrectHorseBattery12!"), role=role)
        db.add(user)
        db.commit()

def login(client, username):
    return client.post("/auth/login", json={"username": username, "password": "CorrectHorseBattery12!"})

def test_argon2_password_hashing():
    hashed = hash_password("CorrectHorseBattery12!")
    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, "CorrectHorseBattery12!")
    assert not verify_password(hashed, "wrong-password")

def test_password_minimum_length():
    try:
        hash_password("short")
        assert False, "Expected ValueError"
    except ValueError:
        assert True

def test_login_and_me(client):
    c, Session = client
    create_user(Session, "officer1", "investigating_officer")
    response = login(c, "officer1")
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert c.get("/auth/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200

def test_role_boundaries_are_backend_enforced(client):
    c, Session = client
    create_user(Session, "officer2", "investigating_officer")
    create_user(Session, "admin1", "administrator")
    officer_token = login(c, "officer2").json()["access_token"]
    admin_token = login(c, "admin1").json()["access_token"]
    officer_headers = {"Authorization": f"Bearer {officer_token}"}
    admin_headers = {"Authorization": f"Bearer {admin_token}"}
    assert c.get("/admin/users", headers=officer_headers).status_code == 403
    assert c.get("/officer/workspace", headers=officer_headers).status_code == 200
    assert c.get("/admin/users", headers=admin_headers).status_code == 200
    assert c.get("/officer/workspace", headers=admin_headers).status_code == 403

def test_logout_revokes_session(client):
    c, Session = client
    create_user(Session, "officer3", "investigating_officer")
    token = login(c, "officer3").json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert c.post("/auth/logout", headers=headers).status_code == 200
    assert c.get("/auth/me", headers=headers).status_code == 401

def test_session_token_is_not_stored_in_plaintext(client):
    c, Session = client
    create_user(Session, "officer4", "investigating_officer")
    token = login(c, "officer4").json()["access_token"]
    from app.security import hash_session_token
    with Session() as db:
        from app.models import Session as DbSession
        session = db.execute(select(DbSession)).scalar_one()
        assert session.token_hash == hash_session_token(token)
        assert session.token_hash != token

def test_audit_chain_verifies(client):
    c, Session = client
    create_user(Session, "officer5", "investigating_officer")
    login(c, "officer5")
    with Session() as db:
        valid, bad_id = verify_audit_chain(db)
        assert valid is True
        assert bad_id is None
        rows = db.execute(select(AuditLog)).scalars().all()
        assert len(rows) >= 1

def test_admin_can_create_and_deactivate_officer(client):
    c, Session = client
    create_user(Session, "rootadmin", "administrator")
    admin_token = login(c, "rootadmin").json()["access_token"]
    headers = {"Authorization": f"Bearer {admin_token}"}
    created = c.post("/admin/users", headers=headers, json={
        "username": "new_officer", "password": "OfficerPassword123!", "role": "investigating_officer"
    })
    assert created.status_code == 201
    user_id = created.json()["id"]
    assert c.post(f"/admin/users/{user_id}/deactivate", headers=headers).status_code == 200
    officer_login = c.post("/auth/login", json={"username": "new_officer", "password": "OfficerPassword123!"})
    assert officer_login.status_code == 401

def test_admin_audit_endpoint_verifies_chain(client):
    c, Session = client
    create_user(Session, "auditadmin", "administrator")
    token = login(c, "auditadmin").json()["access_token"]
    response = c.get("/admin/audit", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    assert response.json()["chain_valid"] is True
