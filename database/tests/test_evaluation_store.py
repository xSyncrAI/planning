import pytest
from database.evaluation_store import register_sealed_dataset


class _Refusing:
    def exec_driver_sql(self, *_):
        raise AssertionError("must validate before touching the database")


@pytest.mark.parametrize("digest", [b"short", "f" * 64, bytes(31), bytes(33)])
def test_register_requires_a_32_byte_digest(digest):
    with pytest.raises(ValueError, match="32-byte SHA-256 digest"):
        register_sealed_dataset(
            _Refusing(), version="v", manifest={}, seed_digest=digest, frozen_at=None
        )
