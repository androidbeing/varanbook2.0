"""The scheduled erase job shares the Lambda function with the web API."""

import lambda_handler


def test_scheduled_event_runs_the_erase_job(monkeypatch):
    async def fake_job():
        return 3

    monkeypatch.setattr(lambda_handler, "erase_job", fake_job)

    assert lambda_handler.handler(
        {"varanbook_task": "erase_deleted_accounts"}, None
    ) == {"erased": 3}


def test_other_events_go_to_the_web_api(monkeypatch):
    monkeypatch.setattr(lambda_handler, "_web", lambda event, context: "web")

    assert lambda_handler.handler({"version": "2.0"}, None) == "web"
