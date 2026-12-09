"""HTTP callback support for the Memory Scrolls progress reader."""

import json
from datetime import datetime
from typing import Mapping
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from module.logger import logger


CALLBACK_KEY = "绘卷进度"
_READ_TIMEOUT_SECONDS = 10
_PROGRESS_NAMES = ("卷一", "卷二", "卷三", "卷四", "卷五", "卷六")


def format_progress_callback_value(
    server_name: str,
    progress: Mapping[str, float],
    updated_at: datetime | None = None,
) -> str:
    """Build the user-facing value required by the configured callback."""
    updated_at = updated_at or datetime.now()
    entries = " ".join(
        f"绘卷{index}：{progress[name]:.2f}%"
        for index, name in enumerate(_PROGRESS_NAMES, start=1)
    )
    timestamp = (
        f"{updated_at.year}/{updated_at.month}/{updated_at.day} "
        f"{updated_at:%H:%M:%S}"
    )
    return f"【{server_name.strip()}】 {entries}（最后更新：{timestamp}）"


def send_progress_callback(
    callback_url: str,
    api_key: str,
    server_name: str,
    progress: Mapping[str, float],
    *,
    updated_at: datetime | None = None,
) -> bool:
    """POST the six progress values to the configured key-value callback.

    A delivery issue is intentionally isolated from game reading: callers receive
    ``False`` and can still complete the read-only task normally.
    """
    callback_url = callback_url.strip()
    api_key = api_key.strip()
    server_name = server_name.strip()
    if not callback_url and not api_key and not server_name:
        return False
    if not callback_url or not api_key or not server_name:
        logger.warning("绘卷进度回调未发送：请填写回调地址、apiKey 和对应区服")
        return False

    payload = {
        "key": CALLBACK_KEY,
        "value": format_progress_callback_value(server_name, progress, updated_at),
    }
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    try:
        request = Request(
            callback_url,
            data=body,
            method="POST",
            headers={
                "Authorization": api_key,
                "Content-Type": "application/json",
            },
        )
        with urlopen(request, timeout=_READ_TIMEOUT_SECONDS) as response:
            status = response.getcode()
        if 200 <= status < 300:
            logger.info(f"绘卷进度回调成功（HTTP {status}）")
            return True
        logger.warning(f"绘卷进度回调失败（HTTP {status}）")
    except HTTPError as exc:
        logger.warning(f"绘卷进度回调失败（HTTP {exc.code}）")
    except (URLError, OSError, ValueError) as exc:
        logger.warning(f"绘卷进度回调请求异常：{exc}")
    return False
