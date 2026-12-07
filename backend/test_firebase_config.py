from types import SimpleNamespace
import asyncio

from backend.api import auth as auth_api


def test_get_firebase_web_config_unconfigured_and_configured(monkeypatch):
    monkeypatch.setattr(
        auth_api,
        "get_settings",
        lambda: SimpleNamespace(
            firebase_api_key=None,
            firebase_auth_domain=None,
            firebase_project_id=None,
            firebase_admin_project_id=None,
            firebase_storage_bucket=None,
            firebase_messaging_sender_id=None,
            firebase_app_id=None,
            firebase_measurement_id=None,
        ),
    )
    assert asyncio.run(auth_api.get_firebase_web_config()) == {"configured": False, "config": None}

    monkeypatch.setattr(
        auth_api,
        "get_settings",
        lambda: SimpleNamespace(
            firebase_api_key=" test-api-key ",
            firebase_auth_domain=" example.firebaseapp.com ",
            firebase_project_id=None,
            firebase_admin_project_id=" example-proj ",
            firebase_storage_bucket=" example.appspot.com ",
            firebase_messaging_sender_id="123456",
            firebase_app_id="1:123:web:abc",
            firebase_measurement_id=None,
        ),
    )
    res = asyncio.run(auth_api.get_firebase_web_config())
    assert res == {
        "configured": True,
        "config": {
            "apiKey": "test-api-key",
            "authDomain": "example.firebaseapp.com",
            "projectId": "example-proj",
            "storageBucket": "example.appspot.com",
            "messagingSenderId": "123456",
            "appId": "1:123:web:abc",
        },
    }
