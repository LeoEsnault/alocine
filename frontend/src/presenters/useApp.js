import { useEffect, useRef, useState } from "react";
import { apiFetch } from "../models/api";

const loadingSpells = [
  "Un peu de poudre de cheminette…",
  "La carte révèle peu à peu ses secrets…",
  "Les hiboux apportent votre sélection…",
  "Le Choixpeau cherche quoi regarder…",
  "Quelques sortilèges sont encore nécessaires…",
  "Votre malle magique est presque prête…",
  "Les portraits se mettent en mouvement…",
  "Une potion de cinéma est en préparation…",
  "Les chandelles s’allument dans la grande salle…",
  "La bibliothèque interdite ouvre ses portes…",
];

export function useApp() {
  const loadingSpell = useRef(
    loadingSpells[Math.floor(Math.random() * loadingSpells.length)],
  ).current;
  const initialMatch = location.pathname.match(/^\/media\/(\d+)/);
  const [mediaId, setMediaId] = useState(initialMatch?.[1] || null),
    [exploreOpen, setExploreOpen] = useState(location.pathname === "/explore"),
    [historyOpen, setHistoryOpen] = useState(location.pathname === "/history");
  const [data, setData] = useState(null);
  const [hero, setHero] = useState(null);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [searchLoading, setSearchLoading] = useState(false);
  const [searchError, setSearchError] = useState("");
  const [profiles, setProfiles] = useState([]),
    [profile, setProfile] = useState(null),
    [profileError, setProfileError] = useState(""),
    [profileOpen, setProfileOpen] = useState(false),
    [watchOpen, setWatchOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  useEffect(() => {
    apiFetch(`/api/home`)
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((value) => {
        setData(value);
        setHero(value.hero);
      })
      .catch(() => setError("Impossible de charger le catalogue."))
      .finally(() => setLoading(false));
  }, []);
  useEffect(() => {
    apiFetch(`/api/profiles`)
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((value) => {
        const list = value.items || [];
        setProfiles(list);
        const saved = Number(localStorage.getItem("alocine_profile"));
        const active = list.find((item) => item.id === saved) || list[0];
        if (!active) throw Error();
        selectProfile(active);
      })
      .catch(() => setProfileError("Impossible de charger votre profil."));
  }, []);
  useEffect(() => {
    const value = query.trim();
    if (value.length < 2) {
      setResults([]);
      setSearchLoading(false);
      setSearchError("");
      return;
    }
    const controller = new AbortController();
    setSearchLoading(true);
    setSearchError("");
    const timer = setTimeout(async () => {
      try {
        const response = await apiFetch(
          `/api/search?q=${encodeURIComponent(value)}`,
          { signal: controller.signal },
        );
        if (!response.ok) throw new Error("La recherche est indisponible");
        const payload = await response.json();
        setResults(payload.items || []);
      } catch (reason) {
        if (reason?.name !== "AbortError") {
          setResults([]);
          setSearchError("Impossible d’effectuer la recherche pour le moment.");
        }
      } finally {
        if (!controller.signal.aborted) setSearchLoading(false);
      }
    }, 600);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query]);
  useEffect(() => {
    if (!query) return;
    const close = (event) => {
      if (event.key === "Escape") setQuery("");
    };
    addEventListener("keydown", close);
    return () => removeEventListener("keydown", close);
  }, [query]);
  useEffect(() => {
    const pop = () => {
      setMediaId(location.pathname.match(/^\/media\/(\d+)/)?.[1] || null);
      setExploreOpen(location.pathname === "/explore");
      setHistoryOpen(location.pathname === "/history");
    };
    addEventListener("popstate", pop);
    return () => removeEventListener("popstate", pop);
  }, []);
  const navigate = (path) => {
    history.pushState({}, "", path);
    setMediaId(null);
    setExploreOpen(path === "/explore");
    setHistoryOpen(path === "/history");
    setQuery("");
    scrollTo(0, 0);
  };
  const openDetail = (item) => {
    if (!item?.id) return;
    setQuery("");
    const from = ["/history", "/explore"].includes(location.pathname)
      ? location.pathname
      : "/";
    history.pushState({ from }, "", `/media/${item.id}`);
    setExploreOpen(false);
    setHistoryOpen(false);
    setMediaId(String(item.id));
    scrollTo(0, 0);
  };
  const openExplore = () => navigate("/explore");
  const openHistory = () => navigate("/history");
  const closeDetail = () =>
    navigate(
      ["/history", "/explore"].includes(history.state?.from)
        ? history.state.from
        : "/",
    );
  const selectProfile = (selected) => {
    localStorage.setItem("alocine_profile", selected.id);
    localStorage.setItem("alocine_language", selected.language || "fr");
    setProfile(selected);
    setWatchOpen(false);
    setProfileOpen(false);
  };
  const addProfile = async (body) => {
    const response = await apiFetch(`/api/profiles`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const value = await response.json();
    if (response.ok) setProfiles((items) => [...items, value.profile]);
  };
  const updateProfile = async (updated) => {
    const response = await apiFetch(`/api/profiles/${updated.id}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        name: updated.name,
        avatar: updated.avatar,
        language: updated.language,
        auto_next_seconds: updated.auto_next_seconds,
      }),
    });
    const value = await response.json();
    if (response.ok) {
      setProfiles((items) =>
        items.map((item) => (item.id === updated.id ? value.profile : item)),
      );
      selectProfile(value.profile);
    }
  };
  return {
    loadingSpell,
    mediaId,
    exploreOpen,
    historyOpen,
    data,
    hero,
    query,
    setQuery,
    results,
    searchLoading,
    searchError,
    profiles,
    profile,
    profileError,
    profileOpen,
    setProfileOpen,
    watchOpen,
    setWatchOpen,
    loading,
    error,
    navigate,
    openDetail,
    openExplore,
    openHistory,
    closeDetail,
    selectProfile,
    addProfile,
    updateProfile,
  };
}
