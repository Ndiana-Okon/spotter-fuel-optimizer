from django.core.cache import cache
from django.test import SimpleTestCase


class CacheConfigurationTests(SimpleTestCase):
    def test_default_cache_stores_values(self):
        key = "spotter-cache-configuration-test"
        value = {"ok": True, "source": "locmem"}
        cache.set(key, value, timeout=60)
        self.assertEqual(cache.get(key), value)
        cache.delete(key)
