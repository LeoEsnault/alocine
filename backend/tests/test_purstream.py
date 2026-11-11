import asyncio
import os
import tempfile
import unittest
from unittest.mock import patch

import httpx
from fastapi import HTTPException

with tempfile.TemporaryDirectory() as directory:
    with patch.dict(os.environ, {"DATABASE_PATH": os.path.join(directory, "test.db")}):
        from app import main


class PurstreamTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        main.purstream_api_url = None
        main.purstream_url_lock = asyncio.Lock()
        self.domain = "purstream.gg"
        self.requests = []
        self.client_class = httpx.AsyncClient

    def client(self, **kwargs):
        async def handler(request):
            self.requests.append(str(request.url))
            if str(request.url) == main.PURSTREAM_STATUS_URL:
                return httpx.Response(200, json={
                    "servers": [
                        {"id": "sources", "url": "https://other.example/"},
                        {"id": "main", "url": f"https://{self.domain}/"},
                    ]
                })
            if request.url.path.endswith("/catalog/movies"):
                return httpx.Response(200, json={"data": {"items": {"data": []}}})
            if request.url.path.endswith("/catalog/categories"):
                return httpx.Response(200, json={"data": {"items": []}})
            if "/search-bar/search/" in request.url.path:
                return httpx.Response(200, json={
                    "data": {"items": {"movies": {"items": []}}}
                })
            return httpx.Response(200, json={"data": {}})

        return self.client_class(transport=httpx.MockTransport(handler), **kwargs)

    async def test_all_purstream_calls_share_discovered_api(self):
        with patch.object(main.httpx, "AsyncClient", side_effect=self.client):
            await main.fetch_catalog("tv")
            await main.fetch_media("/media/1/sheet")
            await main.categories()
            await main.search(q="test")
        self.assertEqual(self.requests.count(main.PURSTREAM_STATUS_URL), 1)
        self.assertEqual(
            [httpx.URL(url).path for url in self.requests[1:]],
            [
                "/api/v1/catalog/movies",
                "/api/v1/media/1/sheet",
                "/api/v1/catalog/categories",
                "/api/v1/search-bar/search/test",
            ],
        )
        self.assertTrue(all(httpx.URL(url).host == "api.purstream.gg" for url in self.requests[1:]))

    async def test_home_refreshes_domain_on_each_load(self):
        with patch.object(main.httpx, "AsyncClient", side_effect=self.client):
            await main.home()
            self.domain = "purstream.example"
            await main.home()
        self.assertEqual(self.requests.count(main.PURSTREAM_STATUS_URL), 2)
        self.assertEqual(httpx.URL(self.requests[-1]).host, "api.purstream.example")

    async def test_concurrent_requests_resolve_only_once(self):
        with patch.object(main.httpx, "AsyncClient", side_effect=self.client):
            urls = await asyncio.gather(*(main.resolve_purstream_api_url() for _ in range(5)))
        self.assertEqual(urls, ["https://api.purstream.gg/api/v1"] * 5)
        self.assertEqual(self.requests.count(main.PURSTREAM_STATUS_URL), 1)

    async def test_invalid_address_returns_error(self):
        for domain in ("localhost", "127.0.0.1", "user@example.com", "example.com/path"):
            with self.subTest(domain=domain):
                self.domain = domain
                with patch.object(main.httpx, "AsyncClient", side_effect=self.client):
                    with self.assertRaises(HTTPException) as error:
                        await main.resolve_purstream_api_url()
                self.assertEqual(error.exception.status_code, 502)
                self.assertIsNone(main.purstream_api_url)

    async def test_missing_or_malformed_status_returns_error(self):
        for payload in ({}, {"servers": []}, {"servers": [{"id": "main"}]}, []):
            with self.subTest(payload=payload):
                async def handler(request):
                    return httpx.Response(200, json=payload)

                def client(**kwargs):
                    return self.client_class(transport=httpx.MockTransport(handler), **kwargs)

                with patch.object(main.httpx, "AsyncClient", side_effect=client):
                    with self.assertRaises(HTTPException) as error:
                        await main.resolve_purstream_api_url()
                self.assertEqual(error.exception.status_code, 502)

    async def test_wiki_failure_returns_error_instead_of_old_address(self):
        async def unavailable(request):
            return httpx.Response(503)

        def client(**kwargs):
            return self.client_class(transport=httpx.MockTransport(unavailable), **kwargs)

        main.purstream_api_url = "https://api.old.example/api/v1"
        with patch.object(main.httpx, "AsyncClient", side_effect=client):
            with self.assertRaises(HTTPException) as error:
                await main.resolve_purstream_api_url(refresh=True)
        self.assertEqual(error.exception.status_code, 502)
        self.assertIn("wiki", error.exception.detail)


if __name__ == "__main__":
    unittest.main()
