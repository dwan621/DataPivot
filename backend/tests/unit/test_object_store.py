import pytest

from app.integrations.object_store import LocalObjectStore
from app.security.secrets import decrypt_secret, encrypt_secret


def test_secret_roundtrip():
    token = encrypt_secret("mysql-password")
    assert token != "mysql-password"
    assert decrypt_secret(token) == "mysql-password"


def test_local_object_store_roundtrip(tmp_path):
    store = LocalObjectStore(tmp_path)
    key = store.put("a/b.csv", b"x,y\n1,2\n", "text/csv")
    assert store.exists(key)
    assert store.get(key) == b"x,y\n1,2\n"
    store.delete(key)
    assert not store.exists(key)


def test_local_store_rejects_path_traversal(tmp_path):
    store = LocalObjectStore(tmp_path)
    with pytest.raises(ValueError):
        store.get("../outside.txt")
