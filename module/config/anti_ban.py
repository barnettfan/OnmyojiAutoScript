# This Python file uses the following encoding: utf-8
"""防风控作息看守器，供 Android 调度器维护运行时活跃时长。"""
from datetime import datetime, timedelta


class AntiBanGuard:
    """根据防风控配置计算下次可运行时间，并记录每日活跃时长。"""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """清空当前日期的活跃时长和强制休息状态。"""
        self._active_date = None
        self._active_seconds_today = 0.0
        self._rest_until = None

    @staticmethod
    def _in_sleep_window(t, start, end) -> bool:
        """判断时间是否落入配置的睡眠窗口，支持跨午夜。"""
        if start == end:
            return False
        if start < end:
            return start <= t < end
        return t >= start or t < end

    @staticmethod
    def _next_time_point(now: datetime, end) -> datetime:
        """返回下一个指定时刻；当天已过则落在次日。"""
        candidate = now.replace(hour=end.hour, minute=end.minute, second=end.second, microsecond=0)
        if candidate <= now:
            candidate += timedelta(days=1)
        return candidate

    def _roll_day(self, today) -> None:
        """进入新日期时重置每日活跃时长。"""
        if self._active_date != today:
            self._active_date = today
            self._active_seconds_today = 0.0

    def record_active(self, seconds: float) -> None:
        """累计本次任务的活跃秒数。"""
        self._roll_day(datetime.now().date())
        self._active_seconds_today += seconds

    def wake_time(self, now: datetime, config):
        """按睡眠窗口和活跃时长上限返回下次允许运行的时间。"""
        if not config.enable:
            return None
        wake = None
        if self._in_sleep_window(now.time(), config.sleep_start, config.sleep_end):
            wake = self._next_time_point(now, config.sleep_end)
        limit = config.daily_active_limit.total_seconds()
        if limit > 0:
            self._roll_day(now.date())
            if self._rest_until and now < self._rest_until:
                wake = max(wake, self._rest_until) if wake else self._rest_until
            elif self._active_seconds_today >= limit:
                self._rest_until = now + config.long_rest_duration
                self._active_seconds_today = 0.0
                wake = max(wake, self._rest_until) if wake else self._rest_until
        return wake
