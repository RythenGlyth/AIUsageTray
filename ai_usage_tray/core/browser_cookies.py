from dataclasses import dataclass


@dataclass(slots=True)
class BrowserCookie:
    host_key: str
    name: str
    path: str
    is_secure: bool
    value: str