import pytest

from backend.database.models import Case


@pytest.fixture
def case_payload():
    return {"title": "Test Case", "description": "A test case"}


def test_user_a_creates_case(client, user_a, auth_headers, case_payload):
    resp = client.post(
        "/api/v1/cases",
        json=case_payload,
        headers=auth_headers(user_a),
    )
    assert resp.status_code == 201, resp.text

    data = resp.json()
    assert data["title"] == "Test Case"
    assert data["owner_id"] == str(user_a.id)
