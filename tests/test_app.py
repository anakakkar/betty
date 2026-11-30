from fastapi.testclient import TestClient

from betty.app import create_app
from betty.config import Config
from betty.sms import FakeSender


def test_sms_webhook_replies(tmp_path):
    sender = FakeSender()
    app = create_app(Config(db_path=str(tmp_path / "t.db")), sender=sender)
    with TestClient(app) as client:
        r = client.post("/sms", data={"From": "+12125550101", "Body": "help"})
        assert r.status_code == 200
        assert "<Response>" in r.text
    assert "Text BET to start" in sender.to("+12125550101")[0]


def test_bad_signature_rejected(tmp_path):
    config = Config(db_path=str(tmp_path / "t.db"), twilio_auth_token="secret")
    app = create_app(config, sender=FakeSender())
    with TestClient(app) as client:
        r = client.post("/sms", data={"From": "+12125550101", "Body": "help"})
        assert r.status_code == 403
