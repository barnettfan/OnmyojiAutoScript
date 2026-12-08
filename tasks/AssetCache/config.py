from pydantic import Field

from tasks.Component.config_base import ConfigBase
from tasks.Component.config_scheduler import Scheduler


class AssetCache(ConfigBase):
    """财产缓存只保留调度设置，账号由当前桌面实例自动识别。"""

    scheduler: Scheduler = Field(default_factory=Scheduler)
