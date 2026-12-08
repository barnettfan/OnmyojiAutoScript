from module.exception import TaskEnd
from module.logger import logger
from tasks.AssetCache.reader import AssetCacheReadError, collect_snapshot
from tasks.AssetCache.storage import AssetSnapshotStore


class ScriptTask:
    """Capture the current desktop account's assets once, then reschedule."""

    def __init__(self, config, device):
        self.config = config
        self.device = device

    def run(self):
        desktop = self.config.script.desktop
        if not desktop.enable:
            return self._failure('财产缓存仅支持已启用的桌面客户端模式')
        profile_dir = str(desktop.profile_dir or '').strip()
        if not profile_dir:
            return self._failure('财产缓存需要为该配置设置桌面档案目录 profile_dir')
        game_pid = self.device.desktop_pid()
        if game_pid is None:
            return self._failure('财产缓存未取得本配置绑定的桌面客户端 PID')
        try:
            snapshot = collect_snapshot(self.config.config_name, profile_dir, game_pid)
            row_id = AssetSnapshotStore().record(snapshot)
        except AssetCacheReadError as exc:
            return self._failure(str(exc))
        except Exception as exc:
            logger.exception(exc)
            return self._failure(f'财产缓存发生未预期错误：{exc}')
        logger.info(
            '财产缓存已写入 row=%s，角色=%s，金币=%s，勾玉=%s，体力=%s，勋章=%s，蓝票=%s，六星+15御魂=%s',
            row_id, snapshot.character_name, snapshot.coin, snapshot.jade,
            snapshot.action_point, snapshot.medal, snapshot.mystery_amulet,
            snapshot.six_star_level_15_souls,
        )
        # 财产快照应落在用户配置的固定时间点（例如每天 08:00），
        # 而不是按本次读取完成时间滚动间隔。
        self.config.task_delay('AssetCache', success=True, server=True)
        raise TaskEnd

    def _failure(self, reason: str):
        logger.warning(f'财产缓存未写入：{reason}')
        self.config.task_delay('AssetCache', success=False, server=True)
        raise TaskEnd
