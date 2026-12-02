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


def _signed_post(client, url, token, headers=None):
    from twilio.request_validator import RequestValidator

    form = {"From": "+12125550101", "Body": "help"}
    sig = RequestValidator(token).compute_signature(url, form)
    return client.post("/sms", data=form, headers={"X-Twilio-Signature": sig, **(headers or {})})


def _app(tmp_path, public_url):
    config = Config(db_path=str(tmp_path / "t.db"), twilio_auth_token="secret", public_url=public_url)
    return create_app(config, sender=FakeSender())


PUBLIC = "https://betty-production.up.railway.app/sms"


def test_signature_with_public_url(tmp_path):
    for public_url in [
        "https://betty-production.up.railway.app",
        "betty-production.up.railway.app",  # no https://
        "https://betty-production.up.railway.app/sms",  # full webhook URL pasted
    ]:
        with TestClient(_app(tmp_path, public_url)) as client:
            assert _signed_post(client, PUBLIC, "secret").status_code == 200, public_url


def test_signature_behind_proxy_without_public_url(tmp_path):
    headers = {"host": "betty-production.up.railway.app", "x-forwarded-proto": "https"}
    with TestClient(_app(tmp_path, "")) as client:
        assert _signed_post(client, PUBLIC, "secret", headers).status_code == 200


def test_signature_with_wrong_token_rejected(tmp_path):
    with TestClient(_app(tmp_path, "https://betty-production.up.railway.app")) as client:
        assert _signed_post(client, PUBLIC, "not-the-token").status_code == 403


def test_privacy_and_terms_pages(tmp_path):
    config = Config(db_path=str(tmp_path / "t.db"), contact_email="hello@example.com")
    with TestClient(create_app(config, sender=FakeSender())) as client:
        privacy = client.get("/privacy")
        terms = client.get("/terms")
    assert privacy.status_code == 200 and "No mobile information will be shared" in privacy.text
    assert terms.status_code == 200 and "Reply HELP for help and STOP to opt out" in terms.text
    assert "hello@example.com" in terms.text


def test_opt_in_page(tmp_path):
    config = Config(db_path=str(tmp_path / "t.db"), twilio_from_number="+15736523889")
    with TestClient(create_app(config, sender=FakeSender())) as client:
        page = client.get("/opt-in")
    assert page.status_code == 200
    assert "(573) 652-3889" in page.text and "sms:+15736523889" in page.text
    assert "If the friend does not reply YES, Betty sends them no further messages." in page.text
    assert "Reply YES to join" in page.text and "Reply STOP to opt out." in page.text
    assert "href='/privacy'" in page.text and "href='/terms'" in page.text


def test_opt_in_page_defaults_to_betty_number(tmp_path):
    with TestClient(create_app(Config(db_path=str(tmp_path / "t.db")), sender=FakeSender())) as client:
        assert "(573) 652-3889" in client.get("/opt-in").text
