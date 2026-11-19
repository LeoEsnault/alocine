import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

with tempfile.TemporaryDirectory() as directory:
    with patch.dict(os.environ, {"DATABASE_PATH": os.path.join(directory, "test.db")}):
        from app.main import app
        from app.models import database


class APIContractTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        db_patch = patch.object(database, "DB_PATH", Path(self.directory.name) / "test.db")
        db_patch.start()
        self.addCleanup(db_patch.stop)
        database.init_db()
        self.client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        )
        self.addAsyncCleanup(self.client.aclose)

    async def test_profile_progress_and_settings_routes(self):
        response = await self.client.get("/api/profiles")
        self.assertEqual(response.status_code, 200)
        profile_id = response.json()["items"][0]["id"]

        created = await self.client.post("/api/profiles", json={"name": "Test"})
        self.assertEqual(created.status_code, 200)
        second_id = created.json()["profile"]["id"]
        updated = await self.client.put(
            f"/api/profiles/{second_id}",
            json={"name": "Modifié", "language": "vo", "auto_next_seconds": 30},
        )
        self.assertEqual(updated.json()["profile"]["language"], "vo")

        progress = {
            "profile_id": profile_id, "media_id": 42, "season": 2, "episode": 3,
            "position": 60, "duration": 120, "title": "Titre",
        }
        self.assertEqual((await self.client.put("/api/progress", json=progress)).json(), {"status": "saved"})
        history = await self.client.get("/api/progress", params={"profile_id": profile_id})
        self.assertEqual(history.json()["items"][0]["media_id"], 42)
        other_history = await self.client.get("/api/progress", params={"profile_id": second_id})
        self.assertEqual(other_history.json(), {"items": []})
        media = await self.client.get("/api/progress/media/42", params={"profile_id": profile_id})
        self.assertEqual(media.json()["item"]["position"], 60)
        episodes = await self.client.get(
            "/api/progress/media/42/episodes", params={"profile_id": profile_id, "season": 2}
        )
        self.assertEqual(episodes.json()["items"][0]["episode"], 3)
        settings = await self.client.put(
            "/api/series-settings/42", json={"profile_id": profile_id, "trigger_seconds": 20}
        )
        self.assertEqual(settings.json(), {"trigger_seconds": 20})
        settings = await self.client.get("/api/series-settings/42", params={"profile_id": profile_id})
        self.assertEqual(settings.json(), {"trigger_seconds": 20, "is_override": True})
        self.assertEqual((await self.client.get("/api/progress")).status_code, 422)
        missing = await self.client.get("/api/progress", params={"profile_id": 999})
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json(), {"detail": "Profil introuvable"})
        for index in range(3):
            self.assertEqual((await self.client.post("/api/profiles", json={"name": f"Profil {index}"})).status_code, 200)
        limit = await self.client.post("/api/profiles", json={"name": "Trop"})
        self.assertEqual(limit.status_code, 409)
        self.assertEqual(limit.json(), {"detail": "Vous pouvez créer au maximum 5 profils"})

    async def test_upstream_error_is_reported_as_502(self):
        from app.models import purstream
        original_client = httpx.AsyncClient

        async def handler(request):
            return httpx.Response(503)

        def upstream_client(**kwargs):
            return original_client(transport=httpx.MockTransport(handler), **kwargs)

        with patch.object(purstream, "purstream_api_url", None), patch.object(
            purstream.httpx, "AsyncClient", side_effect=upstream_client
        ):
            response = await self.client.get("/api/home")
        self.assertEqual(response.status_code, 502)
        self.assertEqual(response.json(), {"detail": "Impossible de récupérer l'adresse Purstream depuis le wiki"})

    async def test_catalog_routes_keep_parameters_and_response_shapes(self):
        async def handler(request):
            if request.url.path == "/api/server-status":
                return httpx.Response(200, json={"servers": [{"id": "main", "url": "https://purstream.example/"}]})
            if request.url.path.endswith("/catalog/movies"):
                return httpx.Response(200, json={"data": {"items": {"data": [{"id": 42, "title": "Titre"}]}}})
            if request.url.path.endswith("/catalog/categories"):
                return httpx.Response(200, json={"data": {"items": [{"id": 1, "name": "Action"}]}})
            if "/search-bar/search/" in request.url.path:
                return httpx.Response(200, json={"data": {"items": {"movies": {"items": [{"id": 42, "title": "Titre"}]}}}})
            if request.url.path.endswith("/sheet"):
                return httpx.Response(200, json={"data": {"items": {"id": 42, "type": "tv", "urls": [
                    {"name": "VF", "url": "https://example.com/S2/E3"}
                ]}}})
            if request.url.path.endswith("/season/2"):
                return httpx.Response(200, json={"data": {"items": {"episodes": [{"episode": 3}]}}})
            return httpx.Response(404)

        from app.models import purstream
        original_client = httpx.AsyncClient

        def upstream_client(**kwargs):
            return original_client(transport=httpx.MockTransport(handler), **kwargs)

        with patch.object(purstream, "purstream_api_url", None), patch.object(
            purstream.httpx, "AsyncClient", side_effect=upstream_client
        ):
            home = await self.client.get("/api/home")
            self.assertEqual(home.status_code, 200)
            self.assertEqual(home.json()["series"][0]["type"], "tv")
            catalog = await self.client.get("/api/catalog", params={"type": "movie", "perPage": 1})
            self.assertEqual(catalog.json()["items"][0]["type"], "movie")
            categories = await self.client.get("/api/categories")
            self.assertEqual(categories.json()["items"][0]["name"], "Action")
            search = await self.client.get("/api/search", params={"q": "Titre"})
            self.assertEqual(search.json()["count"], 1)
            detail = await self.client.get("/api/media/42", params={"season": 2, "lang": "vo"})
            self.assertEqual(detail.json()["episodes"], [{"episode": 3}])
            self.assertIn("3", detail.json()["streams"]["fr"]["2"])
            self.assertEqual(detail.json()["language"], "vo")
            self.assertEqual((await self.client.get("/api/catalog", params={"perPage": 201})).status_code, 422)
