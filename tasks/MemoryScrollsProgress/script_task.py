import re

from module.base.timer import Timer
from module.exception import TaskEnd
from module.logger import logger
from tasks.GameUi.game_ui import GameUi
from tasks.GameUi.page import page_summon
from tasks.MemoryScrolls.assets import MemoryScrollsAssets
from tasks.MemoryScrolls.config import DoubleScrolls
from tasks.MemoryScrollsProgress.assets import MemoryScrollsProgressAssets
from tasks.MemoryScrollsProgress.callback import send_progress_callback


_PERCENT_REPLACEMENTS = str.maketrans({
    "O": "0",
    "o": "0",
    "D": "0",
    "I": "1",
    "l": "1",
    "|": "1",
    "，": ".",
    ",": ".",
    "。": ".",
    "％": "%",
})
_PERCENT_PATTERN = re.compile(r"(\d{1,3}(?:\.\d{1,2})?)%?")


def parse_scroll_percent(raw: object) -> float | None:
    """Convert a percentage read by OCR into a safe 0–100 value."""
    normalized = "".join(str(raw or "").translate(_PERCENT_REPLACEMENTS).split())
    match = _PERCENT_PATTERN.search(normalized)
    if not match:
        return None
    try:
        value = float(match.group(1))
    except ValueError:
        return None
    return value if 0 <= value <= 100 else None


class ScriptTask(GameUi, MemoryScrollsAssets, MemoryScrollsProgressAssets):
    """Open the Memory Scrolls overview and OCR all six progress values at once."""

    _PROGRESS_RULES = (
        ("卷一", "O_MS_PROGRESS_1"),
        ("卷二", "O_MS_PROGRESS_2"),
        ("卷三", "O_MS_PROGRESS_3"),
        ("卷四", "O_MS_PROGRESS_4"),
        ("卷五", "O_MS_PROGRESS_5"),
        ("卷六", "O_MS_PROGRESS_6"),
    )

    def run(self):
        self.goto_page(page_summon)
        success = self._enter_memory_scrolls_main()
        progress = self._read_progress() if success else {}
        success = success and len(progress) == len(self._PROGRESS_RULES)

        if success:
            formatted = "，".join(
                f"{name} {progress[name]:.2f}%" for name, _ in self._PROGRESS_RULES
            )
            logger.info(f"绘卷进度：{formatted}")
            settings = self.config.memory_scrolls_progress.memory_scrolls_progress_config
            send_progress_callback(
                settings.callback_url,
                settings.api_key,
                settings.server_name,
                progress,
            )
        else:
            logger.warning("绘卷进度读取不完整，本次结果未作为成功任务处理")

        self.finish_task_navigation()
        self.config.task_delay("MemoryScrollsProgress", success=success, server=True)
        raise TaskEnd

    def _enter_memory_scrolls_main(self) -> bool:
        if not self.wait_until_appear(self.I_MS_ENTER, wait_time=30):
            logger.error("未找到绘卷入口")
            return False

        timeout = Timer(30).start()
        while not timeout.reached():
            self.screenshot()
            if self.appear(self.I_MS_MAIN) or self.appear(self.I_MS_FRAGMENT_S):
                logger.info("已进入绘卷总览页面")
                return True

            if self.appear(self.I_MS_DOUBLE_SCROLLS_ENTER):
                settings = self.config.memory_scrolls_progress.memory_scrolls_progress_config
                if settings.double_scrolls == DoubleScrolls.TWO:
                    logger.info("选择双绘卷之二")
                    self.click(self.C_MS_DOUBLE_SCROLLS_2, interval=1)
                else:
                    logger.info("选择默认绘卷一")
                self.appear_then_click(self.I_MS_DOUBLE_SCROLLS_ENTER, interval=1)
                continue

            self.appear_then_click(self.I_MS_ENTER, interval=1)

        logger.error("进入绘卷总览页面超时")
        return False

    def _read_progress(self) -> dict[str, float]:
        self.screenshot()
        result: dict[str, float] = {}
        for name, rule_name in self._PROGRESS_RULES:
            raw = getattr(self, rule_name).ocr(self.device.image)
            value = parse_scroll_percent(raw)
            if value is None:
                logger.warning(f"{name}进度 OCR 失败，原始结果：{raw!r}")
                continue
            result[name] = value
        return result
