"""Read-only dashboard endpoints for AssetCache snapshots."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import sqlite3
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse


asset_cache_app = APIRouter(prefix='/tool/asset-cache', tags=['asset-cache'])
WEB_DIRECTORY = Path(__file__).resolve().parent / 'web' / 'asset_cache'
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = PROJECT_ROOT / 'data' / 'asset_cache' / 'assets.sqlite3'
CHINA_TIMEZONE = ZoneInfo('Asia/Shanghai')
CHANGE_METRICS = (
    ('coin', '金币'),
    ('jade', '勾玉'),
    ('actionPoint', '体力'),
    ('sixStarLevel15Souls', '六星 +15 御魂'),
)


@asset_cache_app.get('')
async def asset_cache_page():
    """Serve the local asset history dashboard."""
    return FileResponse(WEB_DIRECTORY / 'index.html')


def read_snapshots() -> list[dict]:
    """Return the dashboard-safe portion of the local snapshot history.

    The dashboard deliberately excludes player, account, character and process
    information.  It is a read-only connection, so opening the dashboard can
    never create or alter the cache database.
    """
    if not DATABASE_PATH.is_file():
        return []

    database_uri = f'{DATABASE_PATH.resolve().as_uri()}?mode=ro'
    connection = sqlite3.connect(database_uri, uri=True, timeout=3)
    try:
        connection.execute('PRAGMA busy_timeout = 3000')
        rows = connection.execute(
            '''
            SELECT
                id, captured_at, config_name,
                coin, jade, action_point, six_star_level_15_souls
            FROM asset_snapshots
            ORDER BY config_name COLLATE NOCASE ASC, captured_at ASC, id ASC
            '''
        ).fetchall()
    finally:
        connection.close()

    return [
        {
            'id': int(row[0]),
            'capturedAt': row[1],
            'configName': row[2],
            'coin': int(row[3]),
            'jade': int(row[4]),
            'actionPoint': int(row[5]),
            'sixStarLevel15Souls': int(row[6]),
        }
        for row in rows
    ]


def _captured_datetime(snapshot: dict) -> datetime:
    """Parse a stored timestamp as China Standard Time for calendar comparisons."""
    captured_at = datetime.fromisoformat(snapshot['capturedAt'])
    if captured_at.tzinfo is None:
        captured_at = captured_at.replace(tzinfo=CHINA_TIMEZONE)
    return captured_at.astimezone(CHINA_TIMEZONE)


def _latest_on_day(samples: list[dict], target_day: date) -> dict | None:
    """Use the last cache made on the requested local calendar day."""
    candidates = [sample for sample in samples if _captured_datetime(sample).date() == target_day]
    return candidates[-1] if candidates else None


def _comparison(
    account_name: str,
    kind: str,
    label: str,
    before: dict,
    current: dict,
) -> dict:
    """Build one display-safe comparison between two snapshots."""
    return {
        'accountName': account_name,
        'kind': kind,
        'label': label,
        'beforeCapturedAt': before['capturedAt'],
        'currentCapturedAt': current['capturedAt'],
        'changes': [
            {
                'metric': metric,
                'label': metric_label,
                'delta': int(current[metric]) - int(before[metric]),
            }
            for metric, metric_label in CHANGE_METRICS
        ],
    }


def build_change_notifications(grouped: dict[str, list[dict]], today: date | None = None) -> list[dict]:
    """Create yesterday/month-start/last-cache comparisons for every account.

    Daily and monthly comparisons are emitted only when both calendar days are
    present in the cache.  "Last cache" needs only two snapshots and therefore
    keeps working even if an account did not run today.
    """
    today = today or datetime.now(CHINA_TIMEZONE).date()
    notifications: list[dict] = []
    for account_name, samples in grouped.items():
        if not samples:
            continue
        current = _latest_on_day(samples, today)
        if current:
            yesterday = _latest_on_day(samples, today - timedelta(days=1))
            if yesterday:
                notifications.append(_comparison(account_name, 'yesterday', '比昨天', yesterday, current))

            month_start = _latest_on_day(samples, today.replace(day=1))
            if month_start and month_start['id'] != current['id']:
                notifications.append(_comparison(account_name, 'monthStart', '比本月一号', month_start, current))

        if len(samples) >= 2:
            notifications.append(_comparison(account_name, 'lastCache', '比上次统计', samples[-2], samples[-1]))
    return notifications


@asset_cache_app.get('/api/snapshots')
async def asset_cache_snapshots():
    """Group cache rows and return account change comparisons for the dashboard."""
    try:
        snapshots = read_snapshots()
    except sqlite3.Error as error:
        # A running cache task may briefly hold the database on some Windows
        # setups.  Give the browser a useful, retryable response instead of a
        # generic server error.
        raise HTTPException(status_code=503, detail='财产缓存数据库暂时不可读取，请稍后刷新') from error

    grouped: dict[str, list[dict]] = {}
    for snapshot in snapshots:
        config_name = snapshot.pop('configName')
        grouped.setdefault(config_name, []).append(snapshot)

    return {
        'generatedAt': datetime.now(timezone.utc).isoformat(),
        'snapshotCount': len(snapshots),
        'configs': [
            {'configName': config_name, 'samples': samples}
            for config_name, samples in grouped.items()
        ],
        'notifications': build_change_notifications(grouped),
    }
