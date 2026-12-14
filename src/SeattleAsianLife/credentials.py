"""Store an OpenRouter key locally using a separate macOS Keychain wrapping key."""

import getpass
import os
import re
import secrets
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

_PREFIX = "SAL_OPENROUTER_ENCRYPTED="
_ENTRY = ("SeattleAsianLife.local", "envelope-v1")


def _cipher(create: bool):
    if sys.platform != "darwin":
        raise RuntimeError("This encrypted file requires macOS Keychain.")
    from cryptography.fernet import Fernet
    from keyring.backends.macOS import Keyring

    ring = Keyring()
    secret = ring.get_password(*_ENTRY)
    if not secret and create:
        secret = secrets.token_urlsafe(32)
        ring.set_password(*_ENTRY, secret)
    if not secret:
        raise RuntimeError("The matching Keychain item is missing.")
    return Fernet(secret + "=" * (-len(secret) % 4))


def _validate(value: str) -> str:
    if not re.fullmatch(r"sk-or-v1-[a-zA-Z0-9_-]{32,}", value):
        raise ValueError("Invalid OpenRouter key.")
    return value


def save_key(value: str, path: Path) -> None:
    """Encrypt a key and atomically write a private, dedicated environment file.

    Args:
        value: A single OpenRouter credential to protect.
        path: Local destination. Refuse unrelated environment settings and symlinks.

    Returns:
        None. May create a random wrapping key in the user's macOS Keychain.
    """
    raw = _validate(value).encode()
    if path.is_symlink() or (path.exists() and not re.fullmatch(
        _PREFIX + r"[\w=-]+\n?", path.read_text()
    )):
        raise ValueError("Will not replace other environment settings.")
    token = _cipher(True).encrypt(raw).decode()
    with NamedTemporaryFile(mode="w", dir=path.parent, delete=False) as handle:
        handle.write(_PREFIX + token + "\n")
    os.replace(handle.name, path)


def load_key(path: Path) -> str:
    """Read a private Path and return its authenticated key as str without logging it."""
    if path.is_symlink() or path.stat().st_mode & 0o077 or path.stat().st_uid != os.getuid():
        raise ValueError("Require an owner-only environment file.")
    line = path.read_text().strip()
    if not line.startswith(_PREFIX):
        raise ValueError("Expected an encrypted environment file.")
    return _validate(_cipher(False).decrypt(line[len(_PREFIX):].encode()).decode())


def main() -> None:
    """Read one hidden key or piped value and save encrypted .env in this directory."""
    if sys.stdin.isatty():
        import warnings

        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            value = getpass.getpass("OpenRouter key: ")
    else:
        value = sys.stdin.readline()
    save_key(value.strip(), Path(".env"))


if __name__ == "__main__":
    main()
