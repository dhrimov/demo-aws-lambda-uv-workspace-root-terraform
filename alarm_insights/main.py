from typing import Any

from aws_lambda_powertools.utilities.typing import LambdaContext
from pydantic import BaseModel, Field, ValidationError

from common.logging import get_logger
from common.response import ToolResponse

logger = get_logger()


class GetAlarmStatusRequest(BaseModel):
    alarm_name: str = Field(min_length=1)


def get_alarm_status(request: GetAlarmStatusRequest) -> dict[str, Any]:
    # Fixed values instead of a real CloudWatch API call - this demo is about
    # packaging, not about the tool itself.
    return {
        "alarm_name": request.alarm_name,
        "state": "OK",
        "reason": "Threshold Crossed: 1 datapoint [0.0] was not greater than the threshold (1.0).",
        "updated": "2026-11-26T10:00:00+00:00",
    }


# The event is the tool arguments, as an AgentCore Gateway Lambda target gets them.
@logger.inject_lambda_context
def handler(event: dict[str, Any], context: LambdaContext) -> dict[str, Any]:
    try:
        request = GetAlarmStatusRequest.model_validate(event)
    except ValidationError as exc:
        logger.info("Invalid get_alarm_status request", extra={"error_count": exc.error_count()})
        return ToolResponse.from_validation_error(exc).model_dump()

    data = get_alarm_status(request)
    logger.info("Got alarm status", extra={"alarm_name": request.alarm_name})
    return ToolResponse.success(data).model_dump()
