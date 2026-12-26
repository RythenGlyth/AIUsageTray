import configparser
import sqlite3

from ai_usage_tray.core import firefox_cookies
from ai_usage_tray.core.chromium_crypto import find_browser_cookie_records


def _create_cookie_db(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(path) as connection:
        connection.execute(
            "CREATE TABLE moz_cookies (host TEXT, name TEXT, value TEXT, path TEXT, isSecure INTEGER)"
        )
        connection.executemany("INSERT INTO moz_cookies VALUES (?, ?, ?, ?, ?)", rows)


def _write_profiles(root, profiles):
    root.mkdir(parents=True, exist_ok=True)
    parser = configparser.ConfigParser()
    for index, (profile_path, relative) in enumerate(profiles):
        section = f"Profile{index}"
        parser[section] = {"Path": profile_path, "IsRelative": "1" if relative else "0"}
    with (root / "profiles.ini").open("w", encoding="utf-8") as ini_file:
        parser.write(ini_file)


def test_read_firefox_cookie_records_filters_domains_and_preserves_fields(tmp_path):
    database = tmp_path / "cookies.sqlite"
    _create_cookie_db(
        database,
        [
            (".google.com", "SID", "session-value", "/", 1),
            ("gemini.google.com", "__Secure-OSID", "gemini-value", "/", 1),
            ("accounts.google.com", "OTHER", "other-value", "/login", 0),
            ("notgoogle.com", "SID", "wrong-host", "/", 1),
            (".google.com", "EMPTY", "", "/", 0),
        ],
    )

    records = firefox_cookies.read_firefox_cookie_records(str(database), "google.com")

    assert [(record.host_key, record.name, record.path, record.is_secure) for record in records] == [
        (".google.com", "SID", "/", True),
        ("gemini.google.com", "__Secure-OSID", "/", True),
        ("accounts.google.com", "OTHER", "/login", False),
    ]
    assert [record.value for record in records] == ["session-value", "gemini-value", "other-value"]


def test_discover_firefox_profiles_resolves_relative_absolute_and_packaged_roots(tmp_path, monkeypatch):
    home = tmp_path / "home"
    native_root = home / ".mozilla" / "firefox"
    snap_root = home / "snap" / "firefox" / "common" / ".mozilla" / "firefox"
    flatpak_root = home / ".var" / "app" / "org.mozilla.firefox" / ".mozilla" / "firefox"
    external_profile = tmp_path / "external-profile"
    profiles = [
        (native_root, [("Profiles/default-release", True), (str(external_profile), False)]),
        (snap_root, [("Profiles/snap-profile", True)]),
        (flatpak_root, [("Profiles/flatpak-profile", True)]),
    ]
    expected = []
    for root, entries in profiles:
        _write_profiles(root, entries)
        for profile_path, relative in entries:
            profile_dir = (root / profile_path) if relative else (tmp_path / profile_path)
            database = profile_dir / "cookies.sqlite"
            _create_cookie_db(database, [])
            expected.append(str(database.resolve()))

    monkeypatch.setattr(firefox_cookies.os.path, "expanduser", lambda path: path)
    monkeypatch.setattr(firefox_cookies, "_firefox_profile_roots", lambda: tuple(str(root) for root, _ in profiles))

    assert firefox_cookies.discover_firefox_cookie_databases() == expected


def test_find_browser_cookie_records_falls_back_to_firefox(tmp_path, monkeypatch):
    profile_root = tmp_path / ".mozilla" / "firefox"
    database = profile_root / "Profiles" / "default" / "cookies.sqlite"
    _write_profiles(profile_root, [("Profiles/default", True)])
    _create_cookie_db(database, [(".gemini.google.com", "SID", "hidden-session", "/", 1)])
    monkeypatch.setattr("ai_usage_tray.core.chromium_crypto.sys.platform", "linux")
    monkeypatch.setattr("ai_usage_tray.core.chromium_crypto._browser_cookie_patterns", lambda: ())
    monkeypatch.setattr(firefox_cookies, "_firefox_profile_roots", lambda: (str(profile_root),))

    records, found_path = find_browser_cookie_records("google.com", ("SID",))

    assert found_path == str(database.resolve())
    assert [(record.name, record.host_key, record.is_secure) for record in records] == [
        ("SID", ".gemini.google.com", True)
    ]
    assert records[0].value == "hidden-session"


def test_find_firefox_cookie_records_skips_profiles_without_required_cookie(tmp_path, monkeypatch):
    profile_root = tmp_path / "firefox"
    missing_profile = profile_root / "Profiles" / "missing-cookie"
    matching_profile = profile_root / "Profiles" / "matching-cookie"
    _write_profiles(
        profile_root,
        [("Profiles/missing-cookie", True), ("Profiles/matching-cookie", True)],
    )
    _create_cookie_db(
        missing_profile / "cookies.sqlite",
        [(".google.com", "OTHER", "not-required", "/", 1)],
    )
    _create_cookie_db(
        matching_profile / "cookies.sqlite",
        [(".google.com", "SID", "required-session", "/", 1)],
    )
    monkeypatch.setattr(firefox_cookies, "_firefox_profile_roots", lambda: (str(profile_root),))

    records, found_path = firefox_cookies.find_firefox_cookie_records("google.com", ("SID",))

    assert found_path == str((matching_profile / "cookies.sqlite").resolve())
    assert [record.name for record in records] == ["SID"]


def test_firefox_reader_handles_missing_corrupt_and_wal_databases(tmp_path):
    assert firefox_cookies.read_firefox_cookie_records(str(tmp_path / "missing.sqlite"), "google.com") == []

    corrupt_database = tmp_path / "corrupt.sqlite"
    corrupt_database.write_text("not a database", encoding="utf-8")
    assert firefox_cookies.read_firefox_cookie_records(str(corrupt_database), "google.com") == []

    wal_database = tmp_path / "wal.sqlite"
    connection = sqlite3.connect(wal_database)
    try:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("CREATE TABLE moz_cookies (host TEXT, name TEXT, value TEXT, path TEXT, isSecure INTEGER)")
        connection.execute("INSERT INTO moz_cookies VALUES (?, ?, ?, ?, ?)", (".google.com", "SID", "wal-value", "/", 1))
        connection.commit()
        assert firefox_cookies.read_firefox_cookie_records(str(wal_database), "google.com")[0].value == "wal-value"
    finally:
        connection.close()
    with sqlite3.connect(wal_database) as verification_connection:
        assert verification_connection.execute(
            "SELECT 1 FROM moz_cookies WHERE name='SID'"
        ).fetchone() == (1,)


def test_firefox_reader_can_read_database_held_with_exclusive_lock(tmp_path):
    database = tmp_path / "locked.sqlite"
    _create_cookie_db(database, [(".google.com", "SID", "locked-value", "/", 1)])
    connection = sqlite3.connect(database)
    try:
        connection.execute("PRAGMA locking_mode=EXCLUSIVE")
        connection.execute("BEGIN EXCLUSIVE")

        records = firefox_cookies.read_firefox_cookie_records(str(database), "google.com")

        assert [(record.name, record.value) for record in records] == [("SID", "locked-value")]
    finally:
        connection.rollback()
        connection.close()