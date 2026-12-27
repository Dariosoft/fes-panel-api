import json
from typing import Any

from common.contracts.account_api import RETURN_TO_PARAM
from identity.navigation import build_panel_return_to

_JSON_MEDIA_TYPE = "application/json"


def with_panel_return_to(
    body: bytes,
    content_type: str | None,
    panel_public_origin: str,
) -> tuple[bytes, str | None]:
    payload = _json_object(body, content_type)
    if payload is None:
        return body, content_type
    payload[RETURN_TO_PARAM] = build_panel_return_to(
        panel_public_origin,
        payload.get(RETURN_TO_PARAM),
    )
    return json.dumps(payload).encode("utf-8"), content_type


def _json_object(body: bytes, content_type: str | None) -> dict[str, Any] | None:
    if not _is_json_content_type(content_type):
        return None
    try:
        payload = json.loads(body)
    except json.JSONDecodeError:
        return None
    except UnicodeDecodeError:
        return None
    if not isinstance(payload, dict):
        return None
    return dict(payload)


def _is_json_content_type(content_type: str | None) -> bool:
    if not content_type:
        return False
    return content_type.split(";", 1)[0].strip().lower() == _JSON_MEDIA_TYPE
