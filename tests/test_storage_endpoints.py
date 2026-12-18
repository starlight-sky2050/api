import unittest
from unittest.mock import patch
from urllib.parse import urlparse

from app.services import storage


class StorageEndpointTests(unittest.TestCase):
    def tearDown(self):
        storage._internal_client.cache_clear()
        storage._public_client.cache_clear()

    def test_internal_operations_and_presigned_urls_use_separate_endpoints(self):
        storage._internal_client.cache_clear()
        storage._public_client.cache_clear()
        with patch.object(storage.settings, "S3_ENDPOINT_URL", "http://rustfs:9000"), \
             patch.object(storage.settings, "S3_PUBLIC_ENDPOINT_URL", "http://localhost:9000"), \
             patch.object(storage.settings, "S3_ACCESS_KEY", "test-access"), \
             patch.object(storage.settings, "S3_SECRET_KEY", "test-secret"):
            self.assertEqual(storage._internal_client().meta.endpoint_url, "http://rustfs:9000")
            signed_url = storage.generate_presigned_preview_url("example.glb")
            self.assertEqual(urlparse(signed_url).netloc, "localhost:9000")
            self.assertIn("X-Amz-Signature=", signed_url)

    def test_presigned_url_falls_back_to_internal_endpoint(self):
        storage._public_client.cache_clear()
        with patch.object(storage.settings, "S3_ENDPOINT_URL", "http://127.0.0.1:9000"), \
             patch.object(storage.settings, "S3_PUBLIC_ENDPOINT_URL", None), \
             patch.object(storage.settings, "S3_ACCESS_KEY", "test-access"), \
             patch.object(storage.settings, "S3_SECRET_KEY", "test-secret"):
            signed_url = storage.generate_presigned_preview_url("example.glb")
            self.assertEqual(urlparse(signed_url).netloc, "127.0.0.1:9000")


if __name__ == "__main__":
    unittest.main()
