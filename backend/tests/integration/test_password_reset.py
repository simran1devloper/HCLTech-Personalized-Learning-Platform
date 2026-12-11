"""Forgot password: the same flow for learners and administrators."""
from urllib.parse import parse_qs, urlsplit

import pytest

from app.core import password_reset
from app.core.config import get_settings
from app.core.security import reset_limits
from app.infrastructure.database.roles import RoleRepository
from app.infrastructure.database.session import get_database

EMAIL, OLD, NEW = "forgetful@example.com", "old-password-1", "new-password-2"


@pytest.fixture
def outbox(monkeypatch):
    reset_limits()
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(password_reset, "deliver", lambda to, link: sent.append((to, link)))
    return sent


def register(client, email=EMAIL):
    r = client.post("/auth/register", json={"name": "Forgetful", "email": email, "password": OLD})
    assert r.status_code == 201, r.text
    return r.json()


def forgot(client, email=EMAIL):
    return client.post("/auth/forgot-password", json={"email": email})


def token_from(outbox) -> str:
    return parse_qs(urlsplit(outbox[-1][1]).query)["token"][0]


def reset(client, token, password=NEW):
    return client.post("/auth/reset-password", json={"token": token, "password": password})


def login(client, password, email=EMAIL):
    return client.post("/auth/login", json={"email": email, "password": password}).status_code


@pytest.mark.parametrize("role", [None, "admin"])
def test_learner_and_admin_can_reset_and_old_sessions_end(client, outbox, role):
    account = register(client)
    if role:
        RoleRepository(get_database()).grant(account["user"]["id"], role)
    old_session = {"Authorization": f"Bearer {account['access_token']}"}
    assert client.get("/auth/me", headers=old_session).status_code == 200

    assert forgot(client).status_code == 202
    assert outbox[-1][0] == EMAIL and outbox[-1][1].startswith("http://localhost:5173/reset-password?token=")
    assert reset(client, token_from(outbox)).status_code == 200

    assert login(client, OLD) == 401 and login(client, NEW) == 200
    assert client.get("/auth/me", headers=old_session).status_code == 401
    if role:
        assert role in RoleRepository(get_database()).roles_of(account["user"]["id"])


def test_unknown_email_gets_the_same_answer_and_no_email(client, outbox):
    register(client)
    known = forgot(client)
    sent = len(outbox)
    unknown = forgot(client, "nobody@example.com")
    assert (unknown.status_code, unknown.json()) == (known.status_code, known.json()) and len(outbox) == sent


def test_a_link_works_only_once(client, outbox):
    register(client)
    forgot(client)
    token = token_from(outbox)
    assert reset(client, token).status_code == 200
    again = reset(client, token, "third-password-3")
    assert again.status_code == 400 and login(client, NEW) == 200


def test_expired_forged_and_foreign_tokens_are_rejected(client, outbox):
    account = register(client)
    other = register(client, "other@example.com")
    forgot(client)
    from app.infrastructure.database import tables as T
    from sqlalchemy import select
    with get_database().begin() as c:
        hashed = c.execute(select(T.users.c.password_hash).where(T.users.c.id == account["user"]["id"])).scalar_one()
    expired = password_reset.make_token(account["user"]["id"], hashed, minutes=-1)
    foreign = password_reset.make_token(other["user"]["id"], hashed)          # signed with someone else's hash
    for bad in (expired, foreign, account["access_token"], "x" * 40):
        assert reset(client, bad).status_code == 400
    assert login(client, OLD) == 200


def test_a_reset_link_is_not_a_sign_in(client, outbox):
    register(client)
    forgot(client)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {token_from(outbox)}"}).status_code == 401


def test_short_password_is_refused(client, outbox):
    register(client)
    forgot(client)
    assert reset(client, token_from(outbox), "short").status_code == 422


def test_disabled_account_gets_no_link(client, outbox):
    account = register(client)
    from sqlalchemy import update
    from app.infrastructure.database import tables as T
    with get_database().begin() as c:
        c.execute(update(T.users).where(T.users.c.id == account["user"]["id"]).values(status="disabled"))
    assert forgot(client).status_code == 202 and not outbox


def test_requests_are_rate_limited(client, outbox):
    register(client)
    codes = [forgot(client).status_code for _ in range(5)]
    assert codes[:3] == [202, 202, 202] and 429 in codes


def test_email_is_sent_over_encrypted_smtp(monkeypatch):
    calls = []

    class FakeSMTP:
        def __init__(self, host, port, timeout): calls.append(("connect", host, port))
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starttls(self): calls.append(("tls",))
        def login(self, user, password): calls.append(("login", user, password))
        def send_message(self, msg): calls.append(("send", msg["To"], msg.get_content()))

    monkeypatch.setattr(password_reset.smtplib, "SMTP", FakeSMTP)
    s = get_settings().model_copy(update={"SMTP_USER": "app@gmail.com", "SMTP_PASSWORD": "abcd efgh ijkl mnop"})
    monkeypatch.setattr(password_reset, "get_settings", lambda: s)
    password_reset.deliver("someone@example.com", "http://localhost:5173/reset-password?token=t")
    assert [c[0] for c in calls] == ["connect", "tls", "login", "send"]
    assert calls[2][2] == "abcdefghijklmnop" and "reset-password?token=t" in calls[3][2]
