import { useEffect, useRef, useState } from "react";
import Hls from "hls.js";
import { apiFetch } from "../models/api";

export function usePlayer({ item, episodes, onPlayEpisode }) {
  const videoRef = useRef(null),
    playerBoxRef = useRef(null),
    hlsRef = useRef(null),
    retryRef = useRef(null),
    saveRef = useRef(0),
    progressSaveRef = useRef(() => {}),
    triggerRef = useRef(10),
    skipAutoRef = useRef(false),
    restoreFullscreenRef = useRef(false);
  const [tracks, setTracks] = useState([]),
    [track, setTrack] = useState(0),
    [audioLanguage, setAudioLanguage] = useState(
      item?.playbackLanguage || "fr",
    ),
    [manifestLanguages, setManifestLanguages] = useState([]),
    [countdown, setCountdown] = useState(null),
    [error, setError] = useState(""),
    [settingsOpen, setSettingsOpen] = useState(false),
    [triggerSeconds, setTriggerSeconds] = useState(10),
    [settingValue, setSettingValue] = useState(10),
    [settingSaved, setSettingSaved] = useState(false),
    [fullscreen, setFullscreen] = useState(false);
  useEffect(
    () => setAudioLanguage(item?.playbackLanguage || "fr"),
    [item?.key],
  );
  useEffect(() => {
    const changed = () =>
      setFullscreen(
        Boolean(document.fullscreenElement || document.webkitFullscreenElement),
      );
    document.addEventListener("fullscreenchange", changed);
    document.addEventListener("webkitfullscreenchange", changed);
    return () => {
      document.removeEventListener("fullscreenchange", changed);
      document.removeEventListener("webkitfullscreenchange", changed);
    };
  }, []);
  useEffect(() => {
    const modal = playerBoxRef.current?.closest(".player-modal");
    if (!modal) return;
    let timer;
    const wake = () => {
      modal.classList.remove("controls-idle");
      clearTimeout(timer);
      timer = setTimeout(() => modal.classList.add("controls-idle"), 3000);
    };
    const events = ["pointerdown", "pointermove", "touchstart", "keydown"];
    events.forEach((event) =>
      modal.addEventListener(event, wake, { passive: true }),
    );
    wake();
    return () => {
      clearTimeout(timer);
      modal.classList.remove("controls-idle");
      events.forEach((event) => modal.removeEventListener(event, wake));
    };
  }, []);
  const toggleFullscreen = async () => {
    const box = playerBoxRef.current?.closest(".player-modal");
    if (!box) return;
    const active =
      document.fullscreenElement || document.webkitFullscreenElement;
    try {
      if (active) {
        if (document.exitFullscreen) await document.exitFullscreen();
        else document.webkitExitFullscreen?.();
      } else if (box.requestFullscreen) await box.requestFullscreen();
      else box.webkitRequestFullscreen?.();
    } catch {
      setError(
        "Le plein écran personnalisé n’est pas disponible sur ce navigateur.",
      );
    }
  };
  const restoreFullscreen = async () => {
    if (!restoreFullscreenRef.current) return;
    const active =
      document.fullscreenElement || document.webkitFullscreenElement;
    if (active) {
      restoreFullscreenRef.current = false;
      return;
    }
    const box = playerBoxRef.current?.closest(".player-modal");
    try {
      if (box?.requestFullscreen) await box.requestFullscreen();
      else if (box?.webkitRequestFullscreen)
        await box.webkitRequestFullscreen();
      restoreFullscreenRef.current = false;
    } catch {
      setError("Touchez le bouton plein écran pour revenir en plein écran.");
    }
  };
  useEffect(() => {
    if (!item?.mediaId || !episodes.length) return;
    const profileId = Number(localStorage.getItem("alocine_profile")),
      fallbackValue = Number(
        localStorage.getItem(`alocine_next_${item.mediaId}`) || 10,
      );
    const apply = (value) => {
      const seconds = Math.max(0, Math.min(900, Number(value) || 0));
      triggerRef.current = seconds;
      setTriggerSeconds(seconds);
      setSettingValue(seconds);
    };
    apply(fallbackValue);
    if (profileId)
      apiFetch(`/api/series-settings/${item.mediaId}?profile_id=${profileId}`)
        .then((r) => (r.ok ? r.json() : null))
        .then((value) => {
          if (value) apply(value.trigger_seconds);
        })
        .catch(() => {});
  }, [item?.mediaId]);
  const saveSeriesSetting = async () => {
    const seconds = Math.max(0, Math.min(900, Number(settingValue) || 0)),
      profileId = Number(localStorage.getItem("alocine_profile"));
    triggerRef.current = seconds;
    setTriggerSeconds(seconds);
    setSettingValue(seconds);
    localStorage.setItem(`alocine_next_${item.mediaId}`, seconds);
    if (profileId)
      await apiFetch(`/api/series-settings/${item.mediaId}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          profile_id: profileId,
          trigger_seconds: seconds,
        }),
      }).catch(() => {});
    setSettingSaved(true);
    setTimeout(() => {
      setSettingSaved(false);
      setSettingsOpen(false);
    }, 700);
  };
  useEffect(() => {
    const video = videoRef.current,
      url = item?.sources?.[audioLanguage] || item?.url;
    if (!video || !url) return;
    const languageChoices = Object.entries(item?.sources || {})
      .filter(([, source]) => source)
      .map(([code]) => ({
        name: code === "vo" ? "VO · English" : "VF · Français",
        lang: code,
        playbackLanguage: code,
      }));
    setError("");
    setTracks(languageChoices);
    setTrack(
      Math.max(
        0,
        languageChoices.findIndex(
          (choice) => choice.playbackLanguage === audioLanguage,
        ),
      ),
    );
    setCountdown(null);
    skipAutoRef.current = false;
    const controller = new AbortController();
    let networkRetries = 0;
    const temporaryManifests = [];
    const resolvePlaybackUrl = async () => {
      if (!/\.m3u8(?:\?.*)?$/i.test(url)) return url;
      try {
        const response = await fetch(url, { signal: controller.signal });
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        const lines = (await response.text())
          .split(/\r?\n/)
          .map((line) => line.trim());
        const detectedAudio = lines.filter(
          (line) =>
            line.startsWith("#EXT-X-MEDIA:") && /TYPE=AUDIO/i.test(line),
        );
        const detectedLanguages = [];
        if (
          detectedAudio.some((line) =>
            /LANGUAGE="?(fr|fre|fra)"?|NAME="?Fran/i.test(line),
          )
        )
          detectedLanguages.push("fr");
        if (
          detectedAudio.some((line) =>
            /LANGUAGE="?(en|eng)"?|NAME="?English/i.test(line),
          )
        )
          detectedLanguages.push("vo");
        if (detectedLanguages.length) setManifestLanguages(detectedLanguages);
        if (audioLanguage === "vo") {
          const audioLines = detectedAudio;
          const english = audioLines.find((line) =>
            /LANGUAGE="?(en|eng)"?|NAME="?English/i.test(line),
          );
          if (english) {
            const choices = [];
            for (let i = 0; i < lines.length; i++)
              if (lines[i].startsWith("#EXT-X-STREAM-INF:")) {
                const uri = lines
                  .slice(i + 1)
                  .find((line) => line && !line.startsWith("#"));
                if (uri)
                  choices.push({
                    info: lines[i],
                    uri,
                    height: Number(
                      lines[i].match(/RESOLUTION=\d+x(\d+)/i)?.[1] || 0,
                    ),
                    bandwidth: Number(
                      lines[i].match(/BANDWIDTH=(\d+)/i)?.[1] || 0,
                    ),
                  });
              }
            choices.sort(
              (a, b) => b.height - a.height || b.bandwidth - a.bandwidth,
            );
            const best = choices[0];
            if (!best) throw new Error("Aucune variante vidéo");
            const audio = english
              .replace(/DEFAULT=(YES|NO)/i, "DEFAULT=YES")
              .replace(/AUTOSELECT=(YES|NO)/i, "AUTOSELECT=YES")
              .replace(
                /URI="([^"]+)"/i,
                (_, uri) => `URI="${new URL(uri, url).href}"`,
              );
            const streamInfo = best.info.replace(/,?SUBTITLES="[^"]+"/i, "");
            const rewritten = [
              "#EXTM3U",
              "#EXT-X-VERSION:3",
              audio,
              streamInfo,
              new URL(best.uri, url).href,
            ];
            const manifestUrl = URL.createObjectURL(
              new Blob([`${rewritten.join("\n")}\n`], {
                type: "application/vnd.apple.mpegurl",
              }),
            );
            temporaryManifests.push(manifestUrl);
            return manifestUrl;
          }
        }
        const variants = [];
        for (let i = 0; i < lines.length; i++) {
          if (!lines[i].startsWith("#EXT-X-STREAM-INF:")) continue;
          const uri = lines
            .slice(i + 1)
            .find((line) => line && !line.startsWith("#"));
          if (!uri) continue;
          const height = Number(
            lines[i].match(/RESOLUTION=\d+x(\d+)/i)?.[1] || 0,
          );
          const bandwidth = Number(
            lines[i].match(/BANDWIDTH=(\d+)/i)?.[1] || 0,
          );
          variants.push({ url: new URL(uri, url).href, height, bandwidth });
        }
        variants.sort(
          (a, b) => b.height - a.height || b.bandwidth - a.bandwidth,
        );
        return variants[0]?.url || url;
      } catch (reason) {
        if (reason?.name !== "AbortError")
          setError(
            `Impossible d'analyser le manifeste maître (${reason?.message || "erreur inconnue"}). Tentative directe…`,
          );
        return url;
      }
    };
    const saveProgress = (overrides = {}) => {
      const position = Math.floor(overrides.position ?? video.currentTime ?? 0),
        duration = Math.floor(video.duration || 0);
      localStorage.setItem(`alocine_resume_${item.key}`, String(position));
      const profileId = Number(localStorage.getItem("alocine_profile"));
      if (!profileId || !item.mediaId) return;
      apiFetch(`/api/progress`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          profile_id: profileId,
          media_id: Number(item.mediaId),
          season: Number(item.season || 1),
          episode: Number(item.episodeNumber || 1),
          position,
          duration,
          title: item.mediaTitle || item.title,
          episode_title: item.title || "",
          poster: item.poster || "",
          completed: Boolean(overrides.completed),
          skipped_auto: Boolean(overrides.skipped_auto),
        }),
      }).catch(() => {});
    };
    progressSaveRef.current = saveProgress;
    const onMetadata = () => {
      const saved = Number(
        item.resumePosition ??
          localStorage.getItem(`alocine_resume_${item.key}`) ??
          0,
      );
      if (saved > 0 && saved < video.duration - 10) video.currentTime = saved;
      const nativeTracks = video.audioTracks;
      if (nativeTracks?.length > 1) {
        const wantsVo = audioLanguage === "vo";
        for (let i = 0; i < nativeTracks.length; i++) {
          const label =
            `${nativeTracks[i].language || ""} ${nativeTracks[i].label || ""}`.toLowerCase();
          nativeTracks[i].enabled = wantsVo
            ? /\b(en|eng|english|originale?|vo)\b/.test(label)
            : /\b(fr|fre|fra|french|fran[cç]ais|vf)\b/.test(label);
        }
      }
      restoreFullscreen();
    };
    const onTime = () => {
      if (Date.now() - saveRef.current > 10000) {
        saveRef.current = Date.now();
        saveProgress();
      }
      const next = episodes[item.index + 1],
        remaining = video.duration - video.currentTime;
      if (
        !skipAutoRef.current &&
        triggerRef.current > 0 &&
        next?.url &&
        Number.isFinite(remaining) &&
        remaining <= triggerRef.current
      )
        setCountdown((current) => (current === null ? 10 : current));
    };
    const onPause = () => saveProgress();
    const onEnded = () => {
      saveProgress({ completed: true, position: video.duration });
      if (!skipAutoRef.current && episodes[item.index + 1]?.url)
        setCountdown((current) => (current === null ? 10 : current));
    };
    const onPlaying = () => {
      networkRetries = 0;
      setError("");
    };
    const onVideoError = () => {
      const code = video.error?.code;
      setError(
        `Erreur vidéo${code ? ` (code ${code})` : ""}. Vérifiez les requêtes HLS dans l'onglet Réseau.`,
      );
    };
    const tryPlay = () =>
      video.play().catch((reason) => {
        if (reason?.name !== "NotAllowedError")
          setError(
            `Lecture impossible : ${reason?.message || "erreur inconnue"}`,
          );
      });
    video.addEventListener("loadedmetadata", onMetadata);
    video.addEventListener("timeupdate", onTime);
    video.addEventListener("pause", onPause);
    video.addEventListener("ended", onEnded);
    video.addEventListener("playing", onPlaying);
    video.addEventListener("error", onVideoError);
    if (
      video.canPlayType("application/vnd.apple.mpegurl") &&
      !(audioLanguage === "vo" && Hls.isSupported())
    ) {
      resolvePlaybackUrl().then((playbackUrl) => {
        if (controller.signal.aborted) return;
        video.src = playbackUrl;
        video.load();
        tryPlay();
      });
    } else if (Hls.isSupported()) {
      const hls = new Hls({
        enableWorker: true,
        backBufferLength: 60,
        manifestLoadingMaxRetry: 2,
        levelLoadingMaxRetry: 2,
        fragLoadingMaxRetry: 2,
        fragLoadingRetryDelay: 3000,
        fragLoadingMaxRetryTimeout: 15000,
      });
      hlsRef.current = hls;
      hls.on(Hls.Events.MEDIA_ATTACHED, async () => {
        const playbackUrl = await resolvePlaybackUrl();
        if (!controller.signal.aborted && hlsRef.current === hls)
          hls.loadSource(playbackUrl);
      });
      hls.on(Hls.Events.MANIFEST_PARSED, tryPlay);
      hls.on(Hls.Events.AUDIO_TRACKS_UPDATED, (_, data) => {
        const available = data.audioTracks || [],
          wantsVo = audioLanguage === "vo",
          preferred = available.findIndex((audio) => {
            const label =
              `${audio.lang || ""} ${audio.name || ""}`.toLowerCase();
            return wantsVo
              ? /\b(en|eng|english|originale?|vo)\b/.test(label)
              : /\b(fr|fre|fra|french|fran[cç]ais|vf)\b/.test(label);
          }),
          selected =
            preferred >= 0
              ? preferred
              : hls.audioTrack >= 0
                ? hls.audioTrack
                : 0;
        if (available.length > 1) {
          setTracks(available);
          setTrack(selected);
        }
        hls.audioTrack = selected;
      });
      hls.on(Hls.Events.ERROR, (_, data) => {
        if (!data.fatal) return;
        if (data.type === Hls.ErrorTypes.NETWORK_ERROR) {
          const status = data.response?.code || data.response?.status;
          const limited = Number(status) === 429;
          networkRetries += 1;
          if (networkRetries > 2) {
            clearTimeout(retryRef.current);
            hls.stopLoad();
            setError(
              `Lecture arrêtée après plusieurs échecs${status ? ` HTTP ${status}` : ""} (${data.details}). Recharge la source ou réessaie plus tard.`,
            );
            return;
          }
          setError(
            limited
              ? "Le serveur vidéo limite temporairement les requêtes (429). Nouvelle tentative dans 15 secondes…"
              : `Flux inaccessible : ${data.details}. Nouvelle tentative…`,
          );
          clearTimeout(retryRef.current);
          retryRef.current = setTimeout(
            () => {
              setError("");
              hls.startLoad();
            },
            limited ? 15000 : 3000,
          );
          return;
        }
        if (data.type === Hls.ErrorTypes.MEDIA_ERROR) {
          setError(`Erreur de décodage : ${data.details}. Récupération…`);
          hls.recoverMediaError();
          return;
        }
        setError(`Erreur HLS : ${data.details || data.type}`);
        hls.destroy();
        hlsRef.current = null;
      });
      hls.attachMedia(video);
    } else setError("Votre navigateur ne supporte pas la lecture HLS.");
    return () => {
      saveProgress();
      controller.abort();
      clearTimeout(retryRef.current);
      video.removeEventListener("loadedmetadata", onMetadata);
      video.removeEventListener("timeupdate", onTime);
      video.removeEventListener("pause", onPause);
      video.removeEventListener("ended", onEnded);
      video.removeEventListener("playing", onPlaying);
      video.removeEventListener("error", onVideoError);
      hlsRef.current?.destroy();
      hlsRef.current = null;
      temporaryManifests.forEach((manifest) => URL.revokeObjectURL(manifest));
      video.removeAttribute("src");
      video.load();
    };
  }, [item, audioLanguage]);
  useEffect(() => {
    if (countdown === null) return;
    if (countdown <= 0) {
      const next = episodes[item.index + 1];
      progressSaveRef.current({
        completed: true,
        skipped_auto: true,
        position: videoRef.current?.duration || 0,
      });
      restoreFullscreenRef.current = Boolean(
        document.fullscreenElement ||
          document.webkitFullscreenElement ||
          fullscreen,
      );
      setCountdown(null);
      if (next) onPlayEpisode(next);
      return;
    }
    const timer = setTimeout(() => setCountdown((n) => n - 1), 1000);
    return () => clearTimeout(timer);
  }, [countdown]);
  const changeTrack = (e) => {
    const value = Number(e.target.value),
      selected = tracks[value];
    if (selected?.playbackLanguage) {
      setAudioLanguage(selected.playbackLanguage);
      localStorage.setItem("alocine_language", selected.playbackLanguage);
      return;
    }
    setTrack(value);
    if (hlsRef.current) hlsRef.current.audioTrack = value;
    const lang = selected?.lang || selected?.name;
    if (lang) localStorage.setItem("preferred_audio_lang", lang);
  };
  const availableLanguages = [
    ...new Set([
      ...Object.entries(item?.sources || {})
        .filter(([, source]) => source)
        .map(([code]) => code),
      ...manifestLanguages,
    ]),
  ];
  return {
    playerBoxRef,
    videoRef,
    fullscreen,
    toggleFullscreen,
    availableLanguages,
    setSettingsOpen,
    error,
    settingsOpen,
    audioLanguage,
    setAudioLanguage,
    settingValue,
    setSettingValue,
    saveSeriesSetting,
    settingSaved,
    countdown,
    setCountdown,
    skipAutoRef,
  };
}
