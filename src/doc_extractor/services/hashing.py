"""File and image hashing utilities."""

import hashlib

__all__ = ["hash_bytes", "hash_file"]


def hash_bytes(data: bytes) -> str:
    """Compute SHA-256 hex digest of byte data.

    Args:
        data: Raw bytes to hash.

    Returns:
        Lowercase hexadecimal SHA-256 digest.
    """
    return hashlib.sha256(data).hexdigest()


def hash_file(path: str) -> str:
    """Compute SHA-256 hex digest of a file on disk.

    Args:
        path: Path to the file.

    Returns:
        Lowercase hexadecimal SHA-256 digest.
    """
    digest = hashlib.sha256()
    with open(path, "rb") as file_handle:
        for chunk in iter(lambda: file_handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()
