"""Unit tests with an in-memory fake SDK, not a live storage integration."""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.ingestion.storage import PrivateStorage, StorageError


class FakeStorage:
    def __init__(self, *, public=False):
        self.public = public
        self.files = {}

    def get_bucket(self, name):
        return SimpleNamespace(public=self.public)

    def from_(self, name):
        return self

    def upload(self, key, data, file_options):
        assert file_options["upsert"] == "true"
        self.files[key] = data

    def download(self, key):
        return self.files[key]

    def remove(self, keys):
        for key in keys:
            self.files.pop(key, None)


def test_private_upload_download_and_idempotent_delete():
    fake = FakeStorage()
    store = PrivateStorage(SimpleNamespace(storage=fake), "documents")
    owner, document = uuid4(), uuid4()
    key = store.upload(owner, document, "data.txt", b"synthetic evidence")
    assert store.upload(owner, document, "data.txt", b"synthetic evidence") == key
    assert store.download(owner, document, key) == b"synthetic evidence"
    with pytest.raises(ValueError, match="Invalid document object key"):
        store.download(uuid4(), document, key)
    store.delete(owner, document, key)
    store.delete(owner, document, key)
    assert not fake.files


def test_public_bucket_and_corrupt_object_fail_closed():
    owner, document = uuid4(), uuid4()
    fake = FakeStorage(public=True)
    store = PrivateStorage(SimpleNamespace(storage=fake), "documents")
    with pytest.raises(StorageError, match="not private"):
        store.upload(owner, document, "data.txt", b"test")
    fake.public = False
    key = store.upload(owner, document, "data.txt", b"test")
    fake.files[key] = b"changed"
    with pytest.raises(StorageError, match="integrity check"):
        store.download(owner, document, key)
