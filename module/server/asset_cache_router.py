"""Read-only dashboard endpoints for AssetCache snapshots."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import sqlite3

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse


asset_cache_app = APIRouter(prefix='/tool/asset-cache', tags=['asset-cache'])
WEB_DIRECTORY = Path(__file__).resolve().parent / 'web' / 'asset_cache'
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATABASE_PATH = PROJECT_ROOT / 'data' / 'asset_cache' / 'assets.sqlite3'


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


@asset_cache_app.get('/api/snapshots')
async def asset_cache_snapshots():
    """Group cache rows by script configuration for the chart page."""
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
    }
