from __future__ import annotations

import configparser
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

from ai_usage_tray.core.browser_cookies import BrowserCookie


def _firefox_profile_roots() -> tuple[str, ...]:
    home = os.path.expanduser("~")
    return (
        os.path.join(home, ".mozilla", "firefox"),
        os.path.join(home, "snap", "firefox", "common", ".mozilla", "firefox"),
        os.path.join(home, ".var", "app", "org.mozilla.firefox", ".mozilla", "firefox"),
    )


def discover_firefox_cookie_databases() -> list[str]:
    """Find cookies.sqlite databases for profiles listed in Linux Firefox profiles.ini files."""
    if not sys.platform.startswith("linux"):
        return []

    databases: list[str] = []
    seen: set[str] = set()
    for root in _firefox_profile_roots():
        ini_path = os.path.join(root, "profiles.ini")
        parser = configparser.ConfigParser()
        try:
            with open(ini_path, encoding="utf-8") as ini_file:
                parser.read_file(ini_file)
        except (OSError, configparser.Error):
            continue

        for section in parser.sections():
            if not section.lower().startswith("profile"):
                continue
            profile_path = parser.get(section, "Path", fallback="").strip()
            if not profile_path:
                continue
            is_relative = parser.getboolean(section, "IsRelative", fallback=True)
            profile_dir = profile_path if os.path.isabs(profile_path) else os.path.join(root, profile_path)
            if not is_relative and not os.path.isabs(profile_path):
                profile_dir = profile_path
            database = os.path.realpath(os.path.join(profile_dir, "cookies.sqlite"))
            if database not in seen and os.path.isfile(database):
                seen.add(database)
                databases.append(database)
    return databases


def _host_matches(cookie_host: str, host_filter: str) -> bool:
    cookie_domain = cookie_host.lstrip(".").lower()
    requested_domain = host_filter.lstrip(".").lower()
    return cookie_domain == requested_domain or cookie_domain.endswith(f".{requested_domain}")


def _file_signature(path: str) -> tuple[int, int, int, int] | None:
    try:
        stat = os.stat(path)
    except FileNotFoundError:
        return None
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns


def read_firefox_cookie_records(cookies_db_path: str, host_filter: str) -> list[BrowserCookie]:
    """Read Firefox cookies from a temporary database/WAL snapshot."""
    if not os.path.isfile(cookies_db_path):
        return []

    rows = None
    sidecars = ("-wal", "-journal")
    for _ in range(3):
        source_paths = (cookies_db_path, *(cookies_db_path + suffix for suffix in sidecars))
        before = tuple(_file_signature(path) for path in source_paths)
        if before[0] is None:
            return []

        try:
            with tempfile.TemporaryDirectory(prefix="ai_usage_firefox_cookies_") as temp_dir:
                snapshot_path = os.path.join(temp_dir, "cookies.sqlite")
                for index, source_path in enumerate(source_paths):
                    if before[index] is not None:
                        shutil.copy2(source_path, snapshot_path + source_path[len(cookies_db_path):])

                after = tuple(_file_signature(path) for path in source_paths)
                if before != after:
                    continue

                snapshot_uri = f"{Path(snapshot_path).as_uri()}?mode=ro"
                connection = sqlite3.connect(snapshot_uri, uri=True, timeout=2)
                try:
                    rows = connection.execute(
                        "SELECT host, name, value, path, isSecure FROM moz_cookies"
                    ).fetchall()
                finally:
                    connection.close()
                break
        except (OSError, sqlite3.Error, ValueError):
            continue

    if rows is None:
        return []

    records: list[BrowserCookie] = []
    for host, name, value, path, is_secure in rows:
        if not _host_matches(str(host), host_filter) or not value:
            continue
        records.append(
            BrowserCookie(
                host_key=str(host),
                name=str(name),
                path=str(path or "/"),
                is_secure=bool(is_secure),
                value=str(value),
            )
        )
    return records


def find_firefox_cookie_records(
    host_filter: str,
    required_cookie_names: tuple[str, ...],
) -> tuple[list[BrowserCookie], str | None]:
    """Find the first Firefox profile containing a required cookie for the requested host."""
    for database in discover_firefox_cookie_databases():
        records = read_firefox_cookie_records(database, host_filter)
        names = {record.name for record in records}
        if any(required in names for required in required_cookie_names):
            return records, database
    return [], None