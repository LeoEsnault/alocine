import os
import tempfile
import unittest
from unittest.mock import patch

import httpx

with tempfile.TemporaryDirectory() as directory:
    with patch.dict(os.environ, {"DATABASE_PATH": os.path.join(directory, "test.db")}):
        from app.main import app


class ConfigurationTests(unittest.IsolatedAsyncioTestCase):
    async def test_local_frontend_origins_are_allowed(self):
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            for origin in ("http://localhost:9000", "http://127.0.0.1:9000"):
                with self.subTest(origin=origin):
                    response = await client.get("/api/health", headers={"Origin": origin})
                    self.assertEqual(response.headers.get("access-control-allow-origin"), origin)
            response = await client.get(
                "/api/health", headers={"Origin": "http://example.com"}
            )
            self.assertNotIn("access-control-allow-origin", response.headers)
