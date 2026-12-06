"""Session-string helpers: accept Telethon *or* Pyrogram string sessions.

Pyrogram string layouts (urlsafe base64, padding stripped):
  v2     >BI?256sQ?  (dc_id, api_id, test_mode, auth_key, user_id, is_bot) = 271 bytes
  v1 64  >B?256sQ?   (dc_id, test_mode, auth_key, user_id, is_bot)         = 267 bytes
  v1 old >B?256sI?   (same, 32-bit user_id)                                = 263 bytes
Telethon StringSession is "1" + base64(>B4sH256s) and is returned unchanged.
"""
import base64
import re
import struct

from telethon.crypto import AuthKey
from telethon.sessions import StringSession

_PYRO_FORMATS = {
    271: (">BI?256sQ?", "v2"),
    267: (">B?256sQ?", "v1_64"),
    263: (">B?256sI?", "v1_old"),
}

# Telethon's default production DC addresses
_DC_IPS = {
    1: "149.154.175.53",
    2: "149.154.167.51",
    3: "149.154.175.100",
    4: "149.154.167.91",
    5: "91.108.56.130",
}


class SessionFormatError(ValueError):
    pass


def _clean(s: str) -> str:
    # strip whitespace/newlines/quotes/backticks that often come with copy-paste
    return re.sub(r"[\s`'\"]+", "", (s or ""))


def pyrogram_to_telethon(session_string: str) -> str:
    s = _clean(session_string)
    try:
        raw = base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
    except Exception as e:
        raise SessionFormatError("not valid base64") from e
    fmt = _PYRO_FORMATS.get(len(raw))
    if not fmt:
        raise SessionFormatError(f"unknown session length ({len(raw)} bytes)")
    values = struct.unpack(fmt[0], raw)
    if fmt[1] == "v2":
        dc_id, _api_id, test_mode, auth_key, _uid, _is_bot = values
    else:
        dc_id, test_mode, auth_key, _uid, _is_bot = values
    if test_mode:
        raise SessionFormatError("test-mode sessions are not supported")
    if dc_id not in _DC_IPS:
        raise SessionFormatError(f"unknown DC {dc_id}")
    sess = StringSession()
    sess.set_dc(dc_id, _DC_IPS[dc_id], 443)
    sess.auth_key = AuthKey(data=auth_key)
    return sess.save()


def normalize_session_string(session_string: str) -> str:
    """Return a Telethon StringSession for either Telethon or Pyrogram input."""
    s = _clean(session_string)
    if not s:
        raise SessionFormatError("empty session")
    if s.startswith("1"):
        try:
            StringSession(s)  # valid Telethon string
            return s
        except Exception:
            pass
    return pyrogram_to_telethon(s)


def detect_format(session_string: str) -> str:
    s = _clean(session_string)
    if s.startswith("1"):
        return "telethon"
    try:
        raw = base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
        return "pyrogram" if len(raw) in _PYRO_FORMATS else "unknown"
    except Exception:
        return "unknown"
