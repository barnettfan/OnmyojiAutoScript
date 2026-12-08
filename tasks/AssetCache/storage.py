"""SQLite persistence for asset snapshots.

The task can run in several OAS processes at once.  SQLite's WAL mode and a
short busy timeout make appending those independent snapshots safe without a
separate database service.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from filelock import FileLock


@dataclass(frozen=True)
class AssetSnapshot:
    captured_at: str
    config_name: str
    account_id: str
    player_id: str
    character_name: str
    server_name: str
    platform: str | None
    game_pid: int
    coin: int
    jade: int
    action_point: int
    medal: int
    mystery_amulet: int
    six_star_level_15_souls: int


class AssetSnapshotStore:
    """Append-only snapshot store; callers never need to manage connections."""

    def __init__(self, path: Path | str | None = None):
        self.path = Path(path) if path is not None else (
            Path.cwd() / 'data' / 'asset_cache' / 'assets.sqlite3'
        )

    def _connect(self) -> sqlite3.Connection:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.execute('PRAGMA busy_timeout = 10000')
        connection.execute('PRAGMA journal_mode = WAL')
        connection.execute('PRAGMA synchronous = NORMAL')
        return connection

    def _ensure_schema(self, connection: sqlite3.Connection) -> None:
        connection.execute(
            '''
            CREATE TABLE IF NOT EXISTS asset_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                captured_at TEXT NOT NULL,
                config_name TEXT NOT NULL,
                account_id TEXT NOT NULL,
                player_id TEXT NOT NULL,
                character_name TEXT NOT NULL,
                server_name TEXT NOT NULL,
                platform TEXT,
                game_pid INTEGER NOT NULL,
                coin INTEGER NOT NULL,
                jade INTEGER NOT NULL,
                action_point INTEGER NOT NULL,
                medal INTEGER NOT NULL,
                mystery_amulet INTEGER NOT NULL,
                six_star_level_15_souls INTEGER NOT NULL
            )
            '''
        )
        connection.execute(
            '''
            CREATE INDEX IF NOT EXISTS idx_asset_snapshots_account_time
            ON asset_snapshots (config_name, account_id, captured_at)
            '''
        )

    def record(self, snapshot: AssetSnapshot) -> int:
        """Atomically append one complete, validated snapshot and return its row id."""
        # The application often runs one process per account.  Serializing the
        # very short schema/WAL setup and append avoids an SQLite "locked"
        # race on a fresh database while remaining negligible at daily scale.
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with FileLock(f'{self.path}.lock', timeout=10):
            connection = self._connect()
            try:
                with connection:
                    self._ensure_schema(connection)
                    cursor = connection.execute(
                        '''
                        INSERT INTO asset_snapshots (
                            captured_at, config_name, account_id, player_id,
                            character_name, server_name, platform, game_pid,
                            coin, jade, action_point, medal, mystery_amulet,
                            six_star_level_15_souls
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        ''',
                        (
                            snapshot.captured_at, snapshot.config_name, snapshot.account_id,
                            snapshot.player_id, snapshot.character_name, snapshot.server_name,
                            snapshot.platform, snapshot.game_pid, snapshot.coin, snapshot.jade,
                            snapshot.action_point, snapshot.medal, snapshot.mystery_amulet,
                            snapshot.six_star_level_15_souls,
                        ),
                    )
                    return int(cursor.lastrowid)
            finally:
                # sqlite3.Connection's context manager commits/rolls back but
                # does not close.  Explicit close releases Windows file locks
                # before another OAS process or a future dashboard opens it.
                connection.close()
