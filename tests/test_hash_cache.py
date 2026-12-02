import os

import pytest

from negpy.kernel.image import hash_cache
from negpy.kernel.image.logic import file_hashes


@pytest.fixture
def cache(tmp_path):
    hash_cache.enable(str(tmp_path / "hash_cache.db"))
    yield
    hash_cache.disable()


def _scan(path, content: bytes, mtime: float) -> None:
    path.write_bytes(content)
    os.utime(path, (mtime, mtime))


def test_a_known_file_is_not_read_again_until_its_size_or_mtime_changes(cache, tmp_path):
    path = tmp_path / "frame.nef"
    _scan(path, os.urandom(3 * 1024 * 1024), 1_700_000_000)
    first = file_hashes(str(path))

    # Same size and mtime, other bytes: only a cache hit returns the old fingerprint.
    _scan(path, os.urandom(3 * 1024 * 1024), 1_700_000_000)
    assert file_hashes(str(path)) == first

    os.utime(path, (1_700_000_100, 1_700_000_100))
    assert file_hashes(str(path)) != first


def test_a_file_written_just_now_is_not_remembered(cache, tmp_path):
    path = tmp_path / "capture.tif"
    path.write_bytes(b"a" * 4096)
    first = file_hashes(str(path))
    stat = os.stat(path)
    path.write_bytes(b"b" * 4096)
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    assert file_hashes(str(path)) != first


def test_the_cache_is_off_unless_enabled(tmp_path):
    path = tmp_path / "frame.nef"
    _scan(path, b"a" * 4096, 1_700_000_000)
    first = file_hashes(str(path))
    _scan(path, b"b" * 4096, 1_700_000_000)
    assert file_hashes(str(path)) != first
