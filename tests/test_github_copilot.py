from decimal import Decimal
from types import SimpleNamespace

from ai_usage_tray.providers.github_copilot import GitHubCopilotProvider, parse_copilot_user_response


def test_parse_copilot_user_response():
    payload = {
        "copilot_plan": "individual",
        "quota_reset_date_utc": "2026-12-01T00:00:00.000Z",
        "quota_snapshots": {
            "premium_interactions": {
                "entitlement": 300,
                "remaining": 245,
                "percent_remaining": 81.6666,
                "unlimited": False,
            },
            "chat": {"unlimited": True},
        },
    }
    snap = parse_copilot_user_response(payload, source_label="gh CLI")
    assert snap.provider_id == "github_copilot"
    assert snap.plan_name == "Individual"
    assert "Chat: Unlimited" in snap.badges
    buckets = snap.all_buckets
    assert len(buckets) == 1
    assert buckets[0].remaining_fraction == Decimal("245") / Decimal("300")


def test_device_code_is_reported_before_browser_and_polling(monkeypatch):
    events = []
    responses = iter([
        {"user_code": "ABCD-1234", "device_code": "device-secret", "verification_uri": "https://github.com/login/device"},
        {"access_token": "token"},
    ])

    def post(url, **kwargs):
        events.append(("post", url))
        return SimpleNamespace(status_code=200, json=lambda: next(responses))

    monkeypatch.setattr("ai_usage_tray.providers.github_copilot.requests.post", post)
    monkeypatch.setattr("ai_usage_tray.providers.github_copilot.webbrowser.open", lambda uri: events.append(("browser", uri)))
    monkeypatch.setattr("ai_usage_tray.providers.github_copilot.time.sleep", lambda seconds: None)
    monkeypatch.setattr("ai_usage_tray.providers.github_copilot.save_keyring_tokens", lambda *args: None)
    provider = GitHubCopilotProvider(SimpleNamespace(config=SimpleNamespace(github_copilot=SimpleNamespace(oauth_client_id=""))))

    ok, _ = provider.start_oauth_login_with_device_code(lambda code, uri: events.append(("code", code, uri)))

    assert ok
    assert [event[0] for event in events] == ["post", "code", "browser", "post"]
    assert events[1] == ("code", "ABCD-1234", "https://github.com/login/device")


def test_missing_device_code_does_not_open_browser(monkeypatch):
    response = SimpleNamespace(status_code=200, json=lambda: {"error": "invalid_client"})
    monkeypatch.setattr("ai_usage_tray.providers.github_copilot.requests.post", lambda *args, **kwargs: response)
    browser_calls = []
    monkeypatch.setattr("ai_usage_tray.providers.github_copilot.webbrowser.open", browser_calls.append)
    provider = GitHubCopilotProvider(SimpleNamespace(config=SimpleNamespace(github_copilot=SimpleNamespace(oauth_client_id=""))))

    ok, message = provider.start_oauth_login_with_device_code(lambda code, uri: None)

    assert not ok
    assert message == "invalid_client"
    assert browser_calls == []
