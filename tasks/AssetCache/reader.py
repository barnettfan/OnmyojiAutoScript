"""Read one desktop-client asset snapshot without ever choosing a global PID.

The static cache is selected from the configuration's own profile directory.
Currency is read from the PID already bound by OAS to that same desktop
instance.  Both identities are compared before a row is allowed into SQLite,
which is important when several clients are running at once.
"""

from __future__ import annotations

import ctypes
import json
import os
import queue
import re
import struct
import threading
import time
import uuid
from ctypes import wintypes
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator
from zoneinfo import ZoneInfo

from tasks.AssetCache.storage import AssetSnapshot


ACCOUNT_ID_RE = re.compile(r'^[0-9a-fA-F]{24}$')
ASSET_CACHE_BRIDGE_DLL = (
    Path.cwd() / 'bin' / 'desktop-memory-bridge' / 'yys_desktop_bridge_agent.dll'
)

# The agent's item-only response uses this order.  Its player identity is
# [short_id, server_id, name, level, server_name].
CURRENCY_INDEX = {
    'coin': 0,
    'jade': 1,
    'action_point': 2,
    'medal': 5,
    'mystery_amulet': 12,
}


class AssetCacheReadError(RuntimeError):
    """Expected input/reader failure; ScriptTask will reschedule rather than crash."""


@dataclass(frozen=True)
class CurrentAccount:
    account_id: str
    player_id: str
    character_name: str
    server_id: str
    server_name: str
    platform: str | None


@dataclass(frozen=True)
class RuntimeCurrency:
    player_id: str
    server_id: str
    character_name: str
    coin: int
    jade: int
    action_point: int
    medal: int
    mystery_amulet: int


def _as_text(value: Any) -> str | None:
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (str, int)):
        value = str(value).strip()
        return value or None
    return None


def _decode_hex_json(path: Path, label: str) -> Any:
    try:
        text = path.read_bytes().decode('ascii').strip()
    except OSError as exc:
        raise AssetCacheReadError(f'无法读取{label}：{path}') from exc
    except UnicodeDecodeError as exc:
        raise AssetCacheReadError(f'{label}不是 ASCII 十六进制缓存：{path}') from exc
    if not text or len(text) % 2 or not re.fullmatch(r'[0-9a-fA-F]+', text):
        raise AssetCacheReadError(f'{label}十六进制格式不正确：{path}')
    try:
        return json.loads(bytes.fromhex(text).decode('utf-8'))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise AssetCacheReadError(f'{label}内容无法解码：{path}') from exc


def _current_account_id(document: Any) -> str:
    if not isinstance(document, dict):
        raise AssetCacheReadError('clientconfig 解码结果不是对象')
    value = _as_text(document.get('last_login_avatar_id'))
    if value is None or not ACCOUNT_ID_RE.fullmatch(value):
        raise AssetCacheReadError('clientconfig 缺少有效的 last_login_avatar_id')
    return value.lower()


def _iter_login_records(
        value: Any, server_context: str | None = None,
        platform_context: str | None = None) -> Iterator[tuple[dict[str, Any], str | None, str | None]]:
    """Walk the version-dependent login-history nesting without guessing IDs."""
    if isinstance(value, dict):
        if '_id' in value and 'player_name' in value:
            yield value, server_context, platform_context
        for key, child in value.items():
            inherited_server = server_context
            if isinstance(child, list) and any(
                    isinstance(item, dict) and ACCOUNT_ID_RE.fullmatch(
                        str(item.get('_id', '')).strip()) for item in child):
                inherited_server = str(key)
            key_lower = key.lower()
            inherited_platform = platform_context
            if '@ios.netease.win' in key_lower:
                inherited_platform = 'ios'
            elif '@ad.netease.win' in key_lower:
                inherited_platform = 'android'
            yield from _iter_login_records(child, inherited_server, inherited_platform)
    elif isinstance(value, list):
        for item in value:
            yield from _iter_login_records(item, server_context, platform_context)


def _account_records(document: dict[str, Any], account_id: str) -> list[CurrentAccount]:
    """Return every remembered character record for one current account ID.

    A NetEase account can have a character on more than one server.  The cache
    directory is keyed by account ID, while the active character must be
    selected with the PID-bound runtime identity later in the read flow.
    """
    history = document.get('local_all_login_record')
    if history is None:
        raise AssetCacheReadError('clientconfig 缺少 local_all_login_record')
    records: list[CurrentAccount] = []
    for record, context_server, context_platform in _iter_login_records(history):
        record_id = _as_text(record.get('_id'))
        if record_id is None or record_id.lower() != account_id:
            continue
        player_id = _as_text(record.get('player_id'))
        character_name = _as_text(record.get('player_name'))
        server_id = _as_text(record.get('server_id')) or context_server
        server_name = _as_text(record.get('server_name')) or _as_text(record.get('serverName'))
        if server_name is None and server_id:
            server_name = f'区服 {server_id}'
        platform = _as_text(record.get('plat_form')) or _as_text(record.get('platform')) or context_platform
        if not all((player_id, character_name, server_id, server_name)):
            continue
        candidate = CurrentAccount(
            account_id=account_id,
            player_id=player_id,
            character_name=character_name,
            server_id=server_id,
            server_name=server_name,
            platform=platform,
        )
        if candidate not in records:
            records.append(candidate)
    if not records:
        raise AssetCacheReadError(f'登录记录未找到当前账号 {account_id}')
    return records


def resolve_current_account_id(profile_dir: Path | str) -> str:
    """Read only the profile's active cache account ID."""
    documents = Path(profile_dir) / 'Documents'
    document = _decode_hex_json(documents / 'clientconfig', '登录记录 clientconfig')
    return _current_account_id(document)


def resolve_current_account(
        profile_dir: Path | str, runtime: RuntimeCurrency | None = None) -> CurrentAccount:
    """Resolve the active profile account, optionally its live server character."""
    documents = Path(profile_dir) / 'Documents'
    document = _decode_hex_json(documents / 'clientconfig', '登录记录 clientconfig')
    if not isinstance(document, dict):
        raise AssetCacheReadError('clientconfig 解码结果不是对象')
    account_id = _current_account_id(document)
    candidates = _account_records(document, account_id)
    if runtime is None:
        # Kept for static-only callers.  The task itself always calls this
        # method with a PID-bound runtime identity before writing a snapshot.
        return candidates[0]
    for candidate in candidates:
        if (candidate.player_id == runtime.player_id
                and candidate.server_id == runtime.server_id
                and candidate.character_name.strip() == runtime.character_name.strip()):
            return candidate
    raise AssetCacheReadError(
        '当前游戏角色不属于该配置档案的登录账号，已拒绝写入以避免多开串号'
    )


def _stable_inventory_document(path: Path, retries: int = 3) -> dict[str, Any]:
    for attempt in range(retries):
        try:
            before = path.stat()
            document = _decode_hex_json(path, '御魂库存 inventory')
            after = path.stat()
        except OSError as exc:
            raise AssetCacheReadError(f'无法读取御魂库存：{path}') from exc
        if before.st_size == after.st_size and before.st_mtime_ns == after.st_mtime_ns:
            if not isinstance(document, dict):
                raise AssetCacheReadError('御魂库存解码结果不是对象')
            return document
        if attempt + 1 < retries:
            time.sleep(0.2)
    raise AssetCacheReadError('御魂库存正在更新，连续读取未获得稳定快照')


def count_six_star_level_15_souls(profile_dir: Path | str, account_id: str) -> int:
    """Count cached six-star +15 souls, not all qualities or partially written data."""
    path = Path(profile_dir) / 'Documents' / 'cache_server_data' / account_id / 'inventory'
    inventory = _stable_inventory_document(path)
    count = 0
    for record in inventory.values():
        if not isinstance(record, dict):
            continue
        raw_others = record.get('others')
        try:
            others = int(raw_others)
        except (TypeError, ValueError):
            continue
        is_six_star = ((others >> 45) & 1) == 0
        level = (others >> 48) & 0xF
        if is_six_star and level == 15:
            count += 1
    return count


# Windows remote-reading bridge -------------------------------------------------
# The reader deliberately addresses only the PID that OAS has already bound to
# this configuration.  It never enumerates onmyoji.exe, so a multi-instance
# setup cannot quietly cache a different account.
PROCESS_QUERY_INFORMATION = 0x0400
PROCESS_VM_OPERATION = 0x0008
PROCESS_VM_WRITE = 0x0020
PROCESS_VM_READ = 0x0010
PROCESS_CREATE_THREAD = 0x0002
PROCESS_RIGHTS = (PROCESS_QUERY_INFORMATION | PROCESS_VM_OPERATION | PROCESS_VM_WRITE |
                  PROCESS_VM_READ | PROCESS_CREATE_THREAD)
MEM_COMMIT = 0x1000
MEM_RESERVE = 0x2000
MEM_RELEASE = 0x8000
PAGE_READWRITE = 0x04
TH32CS_SNAPMODULE = 0x00000008
TH32CS_SNAPMODULE32 = 0x00000010
GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT = 0x00000002
GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS = 0x00000004
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258
PIPE_ACCESS_DUPLEX = 0x00000003
PIPE_TYPE_BYTE = 0
PIPE_READMODE_BYTE = 0
PIPE_WAIT = 0
FILE_FLAG_OVERLAPPED = 0x40000000
ERROR_IO_PENDING = 997
ERROR_PIPE_CONNECTED = 535
ERROR_BROKEN_PIPE = 109
INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value


class _MODULEENTRY32W(ctypes.Structure):
    _fields_ = [
        ('dwSize', wintypes.DWORD),
        ('th32ModuleID', wintypes.DWORD),
        ('th32ProcessID', wintypes.DWORD),
        ('GlblcntUsage', wintypes.DWORD),
        ('ProccntUsage', wintypes.DWORD),
        ('modBaseAddr', ctypes.POINTER(ctypes.c_byte)),
        ('modBaseSize', wintypes.DWORD),
        ('hModule', wintypes.HMODULE),
        ('szModule', wintypes.WCHAR * 256),
        ('szExePath', wintypes.WCHAR * 260),
    ]


class _OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ('Internal', ctypes.c_size_t),
        ('InternalHigh', ctypes.c_size_t),
        ('Offset', wintypes.DWORD),
        ('OffsetHigh', wintypes.DWORD),
        ('hEvent', wintypes.HANDLE),
    ]


def _windows_api():
    if os.name != 'nt':
        raise AssetCacheReadError('财产缓存的实时货币读取仅支持 Windows 桌面客户端')
    kernel32 = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.VirtualAllocEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t,
                                        wintypes.DWORD, wintypes.DWORD]
    kernel32.VirtualAllocEx.restype = wintypes.LPVOID
    kernel32.VirtualFreeEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t, wintypes.DWORD]
    kernel32.VirtualFreeEx.restype = wintypes.BOOL
    kernel32.WriteProcessMemory.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.LPCVOID,
                                             ctypes.c_size_t, ctypes.POINTER(ctypes.c_size_t)]
    kernel32.WriteProcessMemory.restype = wintypes.BOOL
    kernel32.CreateRemoteThread.argtypes = [wintypes.HANDLE, wintypes.LPVOID, ctypes.c_size_t,
                                             wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD,
                                             ctypes.POINTER(wintypes.DWORD)]
    kernel32.CreateRemoteThread.restype = wintypes.HANDLE
    kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    kernel32.WaitForSingleObject.restype = wintypes.DWORD
    kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
    kernel32.GetModuleHandleW.restype = wintypes.HMODULE
    kernel32.GetModuleHandleExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR,
                                            ctypes.POINTER(wintypes.HMODULE)]
    kernel32.GetModuleHandleExW.restype = wintypes.BOOL
    kernel32.GetModuleFileNameW.argtypes = [wintypes.HMODULE, wintypes.LPWSTR, wintypes.DWORD]
    kernel32.GetModuleFileNameW.restype = wintypes.DWORD
    kernel32.GetProcAddress.argtypes = [wintypes.HMODULE, ctypes.c_char_p]
    kernel32.GetProcAddress.restype = wintypes.LPVOID
    kernel32.LoadLibraryW.argtypes = [wintypes.LPCWSTR]
    kernel32.LoadLibraryW.restype = wintypes.HMODULE
    kernel32.FreeLibrary.argtypes = [wintypes.HMODULE]
    kernel32.FreeLibrary.restype = wintypes.BOOL
    kernel32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    kernel32.Module32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MODULEENTRY32W)]
    kernel32.Module32FirstW.restype = wintypes.BOOL
    kernel32.Module32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MODULEENTRY32W)]
    kernel32.Module32NextW.restype = wintypes.BOOL
    kernel32.CreateNamedPipeW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                                          wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
                                          wintypes.DWORD, wintypes.LPVOID]
    kernel32.CreateNamedPipeW.restype = wintypes.HANDLE
    kernel32.ConnectNamedPipe.argtypes = [wintypes.HANDLE, ctypes.POINTER(_OVERLAPPED)]
    kernel32.ConnectNamedPipe.restype = wintypes.BOOL
    kernel32.DisconnectNamedPipe.argtypes = [wintypes.HANDLE]
    kernel32.DisconnectNamedPipe.restype = wintypes.BOOL
    kernel32.ReadFile.argtypes = [wintypes.HANDLE, wintypes.LPVOID, wintypes.DWORD,
                                  wintypes.LPVOID, ctypes.POINTER(_OVERLAPPED)]
    kernel32.ReadFile.restype = wintypes.BOOL
    kernel32.GetOverlappedResult.argtypes = [wintypes.HANDLE, ctypes.POINTER(_OVERLAPPED),
                                              ctypes.POINTER(wintypes.DWORD), wintypes.BOOL]
    kernel32.GetOverlappedResult.restype = wintypes.BOOL
    kernel32.CancelIoEx.argtypes = [wintypes.HANDLE, wintypes.LPVOID]
    kernel32.CancelIoEx.restype = wintypes.BOOL
    kernel32.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    kernel32.CreateEventW.restype = wintypes.HANDLE
    kernel32.ResetEvent.argtypes = [wintypes.HANDLE]
    kernel32.ResetEvent.restype = wintypes.BOOL
    kernel32.IsWow64Process.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.BOOL)]
    kernel32.IsWow64Process.restype = wintypes.BOOL
    return kernel32


def _last_error(context: str) -> AssetCacheReadError:
    return AssetCacheReadError(f'{context}（Windows 错误码 {ctypes.get_last_error()}）')


def _pointer_value(value: Any) -> int:
    """Normalize ctypes handles/pointers, whose runtime representation varies."""
    if isinstance(value, int):
        return value
    pointer = ctypes.cast(value, ctypes.c_void_p).value
    if not pointer:
        raise AssetCacheReadError('Windows API 返回了空地址')
    return int(pointer)


def _module_base(kernel32, pid: int, module_name: str) -> int:
    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPMODULE | TH32CS_SNAPMODULE32, pid)
    if snapshot in (None, 0, INVALID_HANDLE_VALUE):
        raise _last_error('无法枚举游戏进程模块')
    try:
        entry = _MODULEENTRY32W()
        entry.dwSize = ctypes.sizeof(entry)
        found = kernel32.Module32FirstW(snapshot, ctypes.byref(entry))
        while found:
            if entry.szModule.lower() == module_name.lower():
                return _pointer_value(entry.modBaseAddr)
            entry.dwSize = ctypes.sizeof(entry)
            found = kernel32.Module32NextW(snapshot, ctypes.byref(entry))
    finally:
        kernel32.CloseHandle(snapshot)
    raise AssetCacheReadError(f'目标游戏进程未加载模块 {module_name}')


def _remote_function_address(kernel32, pid: int, module: int, function: bytes) -> int:
    """Resolve an exported Windows API in the target process by true module.

    Some Kernel32 exports are forwarded to KernelBase.  Calculating an offset
    from Kernel32 unconditionally can therefore point at the wrong address.
    Ask Windows which local module owns the resolved address, then apply that
    module-relative offset to the same module in the selected target process.
    """
    local_function = kernel32.GetProcAddress(module, function)
    if not local_function:
        raise AssetCacheReadError(f'本机 Windows 缺少 API {function.decode("ascii")}')
    local_function_address = _pointer_value(local_function)
    owner = wintypes.HMODULE()
    address_as_text_pointer = ctypes.cast(
        ctypes.c_void_p(local_function_address), wintypes.LPCWSTR)
    flags = (GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT |
             GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS)
    if not kernel32.GetModuleHandleExW(flags, address_as_text_pointer, ctypes.byref(owner)):
        raise _last_error('无法定位 Windows API 所在模块')
    module_path = ctypes.create_unicode_buffer(32768)
    length = kernel32.GetModuleFileNameW(owner, module_path, len(module_path))
    if not length:
        raise _last_error('无法读取 Windows API 所在模块路径')
    local_base = _pointer_value(owner)
    remote_base = _module_base(kernel32, pid, Path(module_path.value).name)
    return remote_base + (local_function_address - local_base)


def _write_remote(kernel32, process, payload: bytes) -> int:
    address = kernel32.VirtualAllocEx(
        process, None, len(payload), MEM_COMMIT | MEM_RESERVE, PAGE_READWRITE)
    if not address:
        raise _last_error('无法在游戏进程分配内存')
    written = ctypes.c_size_t()
    buffer = ctypes.create_string_buffer(payload)
    if not kernel32.WriteProcessMemory(
            process, address, buffer, len(payload), ctypes.byref(written)) or written.value != len(payload):
        kernel32.VirtualFreeEx(process, address, 0, MEM_RELEASE)
        raise _last_error('无法向游戏进程写入读取参数')
    return _pointer_value(address)


class _PipeReader:
    """One short-lived, overlapped named-pipe receiver with an actual timeout."""

    def __init__(self, kernel32, pid: int, timeout_seconds: float):
        self.kernel32 = kernel32
        self.timeout_ms = max(1, int(timeout_seconds * 1000))
        self.name = rf'\\.\pipe\oas-asset-cache-{pid}-{uuid.uuid4().hex}'
        self.pipe = kernel32.CreateNamedPipeW(
            self.name,
            PIPE_ACCESS_DUPLEX | FILE_FLAG_OVERLAPPED,
            PIPE_TYPE_BYTE | PIPE_READMODE_BYTE | PIPE_WAIT,
            1, 64 * 1024, 64 * 1024, 0, None,
        )
        if self.pipe in (None, 0, INVALID_HANDLE_VALUE):
            raise _last_error('无法创建本次读取的命名管道')
        self.results: queue.Queue[bytes | Exception] = queue.Queue(maxsize=1)
        self.thread = threading.Thread(target=self._receive, name='asset-cache-pipe', daemon=True)

    def start(self) -> None:
        self.thread.start()

    def _wait(self, overlapped: _OVERLAPPED, operation: str) -> int:
        status = self.kernel32.WaitForSingleObject(overlapped.hEvent, self.timeout_ms)
        if status == WAIT_TIMEOUT:
            self.kernel32.CancelIoEx(self.pipe, ctypes.byref(overlapped))
            raise AssetCacheReadError(f'{operation}超时')
        if status != WAIT_OBJECT_0:
            raise _last_error(f'{operation}等待失败')
        read = wintypes.DWORD()
        if not self.kernel32.GetOverlappedResult(self.pipe, ctypes.byref(overlapped), ctypes.byref(read), False):
            error = ctypes.get_last_error()
            if error == ERROR_BROKEN_PIPE:
                return -1
            raise AssetCacheReadError(f'{operation}失败（Windows 错误码 {error}）')
        return int(read.value)

    def _overlapped(self) -> _OVERLAPPED:
        event = self.kernel32.CreateEventW(None, True, False, None)
        if not event:
            raise _last_error('无法创建管道读取事件')
        return _OVERLAPPED(0, 0, 0, 0, event)

    def _receive(self) -> None:
        try:
            connect = self._overlapped()
            try:
                connected = self.kernel32.ConnectNamedPipe(self.pipe, ctypes.byref(connect))
                if not connected:
                    error = ctypes.get_last_error()
                    if error == ERROR_IO_PENDING:
                        self._wait(connect, '等待游戏客户端连接')
                    elif error != ERROR_PIPE_CONNECTED:
                        raise AssetCacheReadError(f'游戏客户端未连接命名管道（Windows 错误码 {error}）')
            finally:
                self.kernel32.CloseHandle(connect.hEvent)
            chunks: list[bytes] = []
            while True:
                read_op = self._overlapped()
                buffer = ctypes.create_string_buffer(64 * 1024)
                try:
                    ok = self.kernel32.ReadFile(
                        self.pipe, buffer, len(buffer), None, ctypes.byref(read_op))
                    if ok:
                        read = wintypes.DWORD()
                        if not self.kernel32.GetOverlappedResult(
                                self.pipe, ctypes.byref(read_op), ctypes.byref(read), False):
                            raise _last_error('读取游戏数据失败')
                        size = int(read.value)
                    else:
                        error = ctypes.get_last_error()
                        if error == ERROR_IO_PENDING:
                            size = self._wait(read_op, '读取游戏数据')
                        elif error == ERROR_BROKEN_PIPE:
                            break
                        else:
                            raise AssetCacheReadError(f'读取游戏数据失败（Windows 错误码 {error}）')
                    if size == -1 or size == 0:
                        break
                    chunks.append(buffer.raw[:size])
                finally:
                    self.kernel32.CloseHandle(read_op.hEvent)
            payload = b''.join(chunks)
            if not payload:
                raise AssetCacheReadError('游戏客户端没有返回任何资产数据')
            self.results.put(payload)
        except Exception as exc:
            self.results.put(exc)

    def result(self, timeout_seconds: float) -> bytes:
        try:
            result = self.results.get(timeout=timeout_seconds)
        except queue.Empty as exc:
            raise AssetCacheReadError('等待游戏客户端返回资产数据超时') from exc
        if isinstance(result, Exception):
            raise result
        return result

    def close(self) -> None:
        if self.pipe not in (None, 0, INVALID_HANDLE_VALUE):
            self.kernel32.CancelIoEx(self.pipe, None)
            self.kernel32.DisconnectNamedPipe(self.pipe)
            self.kernel32.CloseHandle(self.pipe)
            self.pipe = None


class DesktopMemoryCurrencyReader:
    """Use the bundled open-source bridge to request only runtime currencies."""

    def __init__(self, agent_dll: Path | str | None = None, timeout_seconds: float = 30):
        self.agent_dll = Path(agent_dll) if agent_dll is not None else ASSET_CACHE_BRIDGE_DLL
        self.timeout_seconds = timeout_seconds

    def read(self, pid: int) -> RuntimeCurrency:
        if ctypes.sizeof(ctypes.c_void_p) != 8:
            raise AssetCacheReadError('财产缓存需要 64 位 OAS 来读取 64 位桌面客户端')
        if not self.agent_dll.is_file():
            raise AssetCacheReadError(f'缺少实时货币读取组件：{self.agent_dll}')
        kernel32 = _windows_api()
        process = kernel32.OpenProcess(PROCESS_RIGHTS, False, pid)
        if not process:
            error = ctypes.get_last_error()
            if error == 5:
                raise AssetCacheReadError('无法打开当前游戏进程（权限不足）；请让 OAS 与游戏使用相同权限运行')
            raise AssetCacheReadError(f'无法打开当前游戏进程（Windows 错误码 {error}）')
        pipe: _PipeReader | None = None
        local_agent = None
        remote_dll = None
        remote_params = None
        try:
            wow64 = wintypes.BOOL()
            if kernel32.IsWow64Process(process, ctypes.byref(wow64)) and wow64.value:
                raise AssetCacheReadError('当前游戏进程是 32 位，不能使用 64 位实时货币读取组件')
            pipe = _PipeReader(kernel32, pid, self.timeout_seconds)
            pipe.start()
            # Load the agent into the target.  The local load is only used to
            # calculate the exported function's module-relative offset.
            dll_bytes = str(self.agent_dll.resolve()).encode('utf-16-le') + b'\0\0'
            remote_dll = _write_remote(kernel32, process, dll_bytes)
            kernel_module = kernel32.GetModuleHandleW('kernel32.dll')
            if not kernel_module:
                raise _last_error('无法定位本机 kernel32')
            remote_load = _remote_function_address(kernel32, pid, kernel_module, b'LoadLibraryW')
            loader_thread = kernel32.CreateRemoteThread(
                process, None, 0, ctypes.c_void_p(remote_load), ctypes.c_void_p(remote_dll), 0, None)
            if not loader_thread:
                raise _last_error('无法创建加载实时货币读取组件的远程线程')
            try:
                if kernel32.WaitForSingleObject(loader_thread, 10_000) != WAIT_OBJECT_0:
                    raise AssetCacheReadError('加载实时货币读取组件超时')
            finally:
                kernel32.CloseHandle(loader_thread)
            local_agent = kernel32.LoadLibraryW(str(self.agent_dll.resolve()))
            if not local_agent:
                raise _last_error('无法加载实时货币读取组件')
            local_entry = kernel32.GetProcAddress(local_agent, b'agent_run')
            if not local_entry:
                raise AssetCacheReadError('实时货币读取组件缺少 agent_run 入口')
            remote_agent = _module_base(kernel32, pid, self.agent_dll.name)
            agent_entry = remote_agent + (_pointer_value(local_entry) - _pointer_value(local_agent))
            # flag 0x04 asks the agent for player + currency only.  It neither
            # reads full memory inventory nor writes game state.
            parameters = struct.pack('<I', 0x04) + pipe.name.encode('utf-16-le') + b'\0\0'
            remote_params = _write_remote(kernel32, process, parameters)
            reader_thread = kernel32.CreateRemoteThread(
                process, None, 0, ctypes.c_void_p(agent_entry), ctypes.c_void_p(remote_params), 0, None)
            if not reader_thread:
                raise _last_error('无法创建读取实时货币的远程线程')
            try:
                if kernel32.WaitForSingleObject(reader_thread, int(self.timeout_seconds * 1000)) != WAIT_OBJECT_0:
                    raise AssetCacheReadError('读取实时货币超时')
            finally:
                kernel32.CloseHandle(reader_thread)
            document = self._parse_document(pipe.result(2))
            return self._currency_from_document(document)
        finally:
            if local_agent:
                kernel32.FreeLibrary(local_agent)
            if remote_params:
                kernel32.VirtualFreeEx(process, remote_params, 0, MEM_RELEASE)
            if remote_dll:
                kernel32.VirtualFreeEx(process, remote_dll, 0, MEM_RELEASE)
            if pipe:
                pipe.close()
            kernel32.CloseHandle(process)

    @staticmethod
    def _parse_document(raw: bytes) -> Any:
        try:
            document = json.loads(raw.decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AssetCacheReadError('游戏客户端返回的实时货币数据不是有效 JSON') from exc
        if isinstance(document, dict):
            message = _as_text(document.get('error')) or '游戏内读取脚本失败'
            raise AssetCacheReadError(message)
        if not isinstance(document, list) or len(document) < 2:
            raise AssetCacheReadError('游戏客户端返回的实时货币数据结构不完整')
        return document

    @staticmethod
    def _currency_from_document(document: Any) -> RuntimeCurrency:
        player, currencies = document[0], document[1]
        if not isinstance(player, list) or len(player) < 3 or not isinstance(currencies, list):
            raise AssetCacheReadError('游戏客户端返回的玩家或货币数据结构不正确')
        player_id = _as_text(player[0])
        server_id = _as_text(player[1])
        character_name = _as_text(player[2])
        if not all((player_id, server_id, character_name)):
            raise AssetCacheReadError('游戏客户端返回的玩家身份不完整')
        values: dict[str, int] = {}
        for name, index in CURRENCY_INDEX.items():
            try:
                value = int(currencies[index])
            except (IndexError, TypeError, ValueError) as exc:
                raise AssetCacheReadError(f'游戏客户端未返回有效的{name}数据') from exc
            if value < 0:
                raise AssetCacheReadError(f'游戏客户端返回了非法的{name}数值')
            values[name] = value
        return RuntimeCurrency(player_id, server_id, character_name, **values)


def collect_snapshot(
        config_name: str, profile_dir: Path | str, game_pid: int,
        currency_reader: Any | None = None) -> AssetSnapshot:
    """Collect only a complete, identity-verified snapshot ready for insertion."""
    profile = Path(profile_dir)
    before_account_id = resolve_current_account_id(profile)
    reader = currency_reader or DesktopMemoryCurrencyReader()
    runtime = reader.read(game_pid)
    # Account switches can update clientconfig while the in-process request is
    # in flight.  Read it again and require the cache ID to remain unchanged;
    # use the runtime identity to choose among a single account's multi-server
    # character records instead of blindly taking the first historical entry.
    after = resolve_current_account(profile, runtime)
    if before_account_id != after.account_id:
        raise AssetCacheReadError('读取期间当前账号发生切换，已放弃本次财产缓存')
    souls = count_six_star_level_15_souls(profile, after.account_id)
    captured_at = datetime.now(ZoneInfo('Asia/Shanghai')).isoformat(timespec='milliseconds')
    return AssetSnapshot(
        captured_at=captured_at,
        config_name=config_name,
        account_id=after.account_id,
        player_id=after.player_id,
        character_name=after.character_name,
        server_name=after.server_name,
        platform=after.platform,
        game_pid=int(game_pid),
        coin=runtime.coin,
        jade=runtime.jade,
        action_point=runtime.action_point,
        medal=runtime.medal,
        mystery_amulet=runtime.mystery_amulet,
        six_star_level_15_souls=souls,
    )
