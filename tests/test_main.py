from dataclasses import dataclass

from alarm_insights.main import handler


@dataclass
class FakeLambdaContext:
    function_name: str = "alarm-insights"
    memory_limit_in_mb: int = 128
    invoked_function_arn: str = "arn:aws:lambda:eu-central-1:123456789012:function:alarm-insights"
    aws_request_id: str = "00000000-0000-0000-0000-000000000000"


def test_get_alarm_status_returns_fixed_status_for_alarm():
    response = handler({"alarm_name": "high-error-rate"}, FakeLambdaContext())

    assert response == {
        "ok": True,
        "data": {
            "alarm_name": "high-error-rate",
            "state": "OK",
            "reason": "Threshold Crossed: 1 datapoint [0.0] was not greater than the threshold (1.0).",
            "updated": "2026-11-26T10:00:00+00:00",
        },
        "errors": [],
    }


def test_get_alarm_status_rejects_empty_alarm_name():
    response = handler({"alarm_name": ""}, FakeLambdaContext())

    assert response == {
        "ok": False,
        "data": None,
        "errors": ["alarm_name: String should have at least 1 character"],
    }
