from pydantic import Field

from tasks.Component.config_base import ConfigBase
from tasks.Component.config_scheduler import Scheduler
from tasks.MemoryScrolls.config import DoubleScrolls


class MemoryScrollsProgressConfig(ConfigBase):
    """Settings for selecting the active Memory Scrolls overview."""

    double_scrolls: DoubleScrolls = Field(
        default=DoubleScrolls.ONE,
        description="double_scrolls_help",
    )
    callback_url: str = Field(default="", description="memory_scrolls_progress_callback_url_help")
    api_key: str = Field(
        default="",
        description="memory_scrolls_progress_api_key_help",
        repr=False,
    )
    server_name: str = Field(default="", description="memory_scrolls_progress_server_name_help")


class MemoryScrollsProgress(ConfigBase):
    """Configuration for the read-only Memory Scrolls progress task."""

    scheduler: Scheduler = Field(default_factory=Scheduler)
    memory_scrolls_progress_config: MemoryScrollsProgressConfig = Field(
        default_factory=MemoryScrollsProgressConfig,
    )
