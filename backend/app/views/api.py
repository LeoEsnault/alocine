from fastapi import APIRouter

from ..presenters import catalog, local

router = APIRouter()

router.add_api_route("/api/profiles", local.profiles, methods=["GET"])
router.add_api_route("/api/profiles", local.create_profile, methods=["POST"])
router.add_api_route("/api/profiles/{profile_id}", local.update_profile, methods=["PUT"])
router.add_api_route("/api/progress", local.save_progress, methods=["PUT"])
router.add_api_route("/api/series-settings/{media_id}", local.get_series_setting, methods=["GET"])
router.add_api_route("/api/series-settings/{media_id}", local.save_series_setting, methods=["PUT"])
router.add_api_route("/api/progress", local.history, methods=["GET"])
router.add_api_route("/api/progress/media/{media_id}", local.media_progress, methods=["GET"])
router.add_api_route("/api/progress/media/{media_id}/episodes", local.episode_progress, methods=["GET"])
router.add_api_route("/api/health", catalog.health, methods=["GET"])
router.add_api_route("/api/home", catalog.home, methods=["GET"])
router.add_api_route("/api/catalog", catalog.catalog, methods=["GET"])
router.add_api_route("/api/categories", catalog.categories, methods=["GET"])
router.add_api_route("/api/search", catalog.search, methods=["GET"])
router.add_api_route("/api/media/{media_id}", catalog.media_detail, methods=["GET"])
