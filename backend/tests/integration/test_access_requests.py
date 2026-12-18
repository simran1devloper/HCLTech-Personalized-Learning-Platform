"""Reviewer access: asking grants nothing until an administrator approves."""
from __future__ import annotations

ASK, ADMIN = "/api/v1/reviewer-access-request", "/api/v1/admin"


def test_a_request_reaches_the_admin_and_access_starts_only_after_approval(client, account):
    admin, person, other = account("Admin A", "admin"), account("Review Me"), account("Nope N")
    assert client.post(ASK, headers=person.headers).json() == {"status": "pending"}
    client.post(ASK, headers=person.headers)                                                   # asking twice is one request
    items = client.get(f"{ADMIN}/access-requests", headers=admin.headers).json()["items"]
    assert [(i["email"], i["name"]) for i in items] == [(person.email, "Review Me")] and items[0]["requested_at"]
    assert client.get(f"{ADMIN}/submissions", headers=person.headers).status_code == 403
    assert client.post(f"{ADMIN}/access-requests/{person.id}/approve", headers=person.headers).status_code == 403   # no self-approval
    assert client.post(f"{ADMIN}/access-requests/{person.id}/approve", headers=admin.headers).status_code == 204
    assert client.get(f"{ADMIN}/submissions", headers=person.headers).status_code == 200
    assert client.get(f"{ADMIN}/access-requests", headers=admin.headers).json()["items"] == []
    client.post(ASK, headers=other.headers)
    assert client.post(f"{ADMIN}/access-requests/{other.id}/decline", headers=admin.headers).status_code == 204
    assert client.get(f"{ADMIN}/submissions", headers=other.headers).status_code == 403
    assert client.post(f"{ADMIN}/access-requests/{other.id}/approve", headers=admin.headers).status_code == 404
    assert client.post(ASK, headers=other.headers).json() == {"status": "pending"}              # may ask again
