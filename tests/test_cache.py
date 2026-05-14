from __future__ import annotations

import os
import tempfile
import time
import unittest

from src.storage.cache import Cache


class TestCache(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(fd)
        self.cache = Cache(db_path=self.path, default_ttl=60)

    def tearDown(self):
        try:
            os.remove(self.path)
        except OSError:
            pass

    def test_miss_returns_none(self):
        self.assertIsNone(self.cache.get("missing"))

    def test_set_and_get_roundtrip_dict(self):
        self.cache.set("k", {"a": 1, "b": [1, 2, 3]})
        self.assertEqual(self.cache.get("k"), {"a": 1, "b": [1, 2, 3]})

    def test_set_and_get_roundtrip_string(self):
        self.cache.set("html", "<html>hi</html>")
        self.assertEqual(self.cache.get("html"), "<html>hi</html>")

    def test_expired_returns_none(self):
        self.cache.set("k", "v", ttl=1)
        time.sleep(1.1)
        self.assertIsNone(self.cache.get("k"))

    def test_overwrite(self):
        self.cache.set("k", "first")
        self.cache.set("k", "second")
        self.assertEqual(self.cache.get("k"), "second")

    def test_delete(self):
        self.cache.set("k", "v")
        self.cache.delete("k")
        self.assertIsNone(self.cache.get("k"))

    def test_clear(self):
        self.cache.set("a", 1)
        self.cache.set("b", 2)
        self.cache.clear()
        self.assertEqual(self.cache.size(), 0)

    def test_purge_expired_only(self):
        self.cache.set("fresh", 1, ttl=60)
        self.cache.set("stale", 2, ttl=1)
        time.sleep(1.1)
        purged = self.cache.purge_expired()
        self.assertEqual(purged, 1)
        self.assertEqual(self.cache.get("fresh"), 1)

    def test_make_key_stable_across_dict_order(self):
        k1 = Cache.make_key("ns", {"a": 1, "b": 2})
        k2 = Cache.make_key("ns", {"b": 2, "a": 1})
        self.assertEqual(k1, k2)

    def test_make_key_differs_by_payload(self):
        k1 = Cache.make_key("ns", {"a": 1})
        k2 = Cache.make_key("ns", {"a": 2})
        self.assertNotEqual(k1, k2)


if __name__ == "__main__":
    unittest.main()
