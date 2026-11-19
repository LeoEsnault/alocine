import { useEffect, useState } from "react";
import { apiFetch } from "../models/api";
import { image, title } from "../models/media";

export function useDetail({ id, profile }) {
  const [detail, setDetail] = useState(null),
    [season, setSeason] = useState(1),
    [language, setLanguage] = useState(
      () =>
        profile?.language || localStorage.getItem("alocine_language") || "fr",
    ),
    [playing, setPlaying] = useState(null),
    [resume, setResume] = useState(null),
    [episodeProgress, setEpisodeProgress] = useState({}),
    [error, setError] = useState("");
  useEffect(() => {
    const profileId = localStorage.getItem("alocine_profile");
    if (!profileId) return;
    apiFetch(`/api/progress/media/${id}?profile_id=${profileId}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((value) => {
        if (value?.item) {
          setResume(value.item);
          setSeason(Number(value.item.season || 1));
        }
      })
      .catch(() => {});
  }, [id]);
  useEffect(() => {
    const profileId = localStorage.getItem("alocine_profile");
    if (!profileId) {
      setEpisodeProgress({});
      return;
    }
    apiFetch(
      `/api/progress/media/${id}/episodes?profile_id=${profileId}&season=${season}`,
    )
      .then((r) => (r.ok ? r.json() : null))
      .then((value) =>
        setEpisodeProgress(
          Object.fromEntries(
            (value?.items || []).map((item) => [Number(item.episode), item]),
          ),
        ),
      )
      .catch(() => setEpisodeProgress({}));
  }, [id, season, playing]);
  useEffect(() => {
    setDetail(null);
    setError("");
    apiFetch(`/api/media/${id}?season=${season}&lang=${language}`)
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(setDetail)
      .catch(() => setError("Cette fiche est momentanément indisponible."));
  }, [id, season]);
  if (!detail)
    return {
      detail,
      season,
      setSeason,
      language,
      setLanguage,
      playing,
      setPlaying,
      resume,
      episodeProgress,
      error,
    };
  const media = detail.media,
    seasonCount = Number(media.seasons || 1),
    categories = media.categories || [];
  const streamFor = (episode) => {
    const seasonKeys = [String(season), String(season).padStart(2, "0")];
    const episodeKeys = [String(episode), String(episode).padStart(2, "0")];
    for (const lang of [language, "fr", "vo"]) {
      for (const seasonKey of seasonKeys) {
        for (const episodeKey of episodeKeys) {
          const stream = detail.streams?.[lang]?.[seasonKey]?.[episodeKey];
          if (stream?.url) return stream;
        }
      }
    }
    return null;
  };
  const exactStreamFor = (episode, lang) => {
    for (const seasonKey of [String(season), String(season).padStart(2, "0")])
      for (const episodeKey of [
        String(episode),
        String(episode).padStart(2, "0"),
      ]) {
        const stream = detail.streams?.[lang]?.[seasonKey]?.[episodeKey];
        if (stream?.url) return stream;
      }
    return null;
  };
  const movieStream =
    detail.streams?.[language]?.movie?.[0] ||
    detail.streams?.fr?.movie?.[0] ||
    detail.streams?.vo?.movie?.[0];
  const playerEpisodes = detail.episodes.map((episode, index) => ({
    index,
    key: `${id}_${season}_${episode.episode}`,
    url: streamFor(episode.episode)?.url,
    sources: {
      fr: exactStreamFor(episode.episode, "fr")?.url,
      vo: exactStreamFor(episode.episode, "vo")?.url,
    },
    title: episode.name || `Épisode ${episode.episode}`,
    episode,
    mediaId: id,
    season,
    episodeNumber: episode.episode,
    mediaTitle: title(media),
    poster: media.posters?.large || image(media),
    playbackLanguage: language,
    resumePosition:
      Number(resume?.season) === season &&
      Number(resume?.episode) === Number(episode.episode)
        ? resume.position
        : undefined,
  }));
  const movieItem = {
    index: 0,
    key: `${id}_movie`,
    url: movieStream?.url,
    sources: {
      fr: detail.streams?.fr?.movie?.[0]?.url,
      vo: detail.streams?.vo?.movie?.[0]?.url,
    },
    title: title(media),
    mediaId: id,
    season: 1,
    episodeNumber: 1,
    mediaTitle: title(media),
    poster: media.posters?.large || image(media),
    playbackLanguage: language,
    resumePosition: resume?.position,
  };
  const resumeItem =
    detail.isSeries && Number(resume?.season) === season
      ? playerEpisodes.find(
          (item) => Number(item.episodeNumber) === Number(resume?.episode),
        )
      : null;
  const play = (item) =>
    item?.url
      ? setPlaying(item)
      : alert("Aucune source vidéo disponible dans cette langue.");
  return {
    detail,
    season,
    setSeason,
    language,
    setLanguage,
    playing,
    setPlaying,
    resume,
    episodeProgress,
    error,
    media,
    seasonCount,
    categories,
    playerEpisodes,
    movieItem,
    resumeItem,
    play,
  };
}
