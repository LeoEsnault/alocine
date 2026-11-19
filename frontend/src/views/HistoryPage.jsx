import React from "react";
import { Compass, History, Home, Play, Search, Sparkles } from "lucide-react";
import { fallback } from "../models/media";
import { useHistory } from "../presenters/useHistory";
import { ProfileAvatar } from "./Profiles";

export function HistoryPage({
  profile,
  profileError,
  onHome,
  onExplore,
  onSelect,
  onProfile,
  query,
  onQuery,
}) {
  const { items, loading, error, setAttempt } = useHistory(profile);
  return (
    <div className="explore-page history-page">
      <header>
        <button className="brand explore-brand" onClick={onHome}>
          <i>K</i>
          <span>
            Knockturn<small>Alley</small>
          </span>
        </button>
        <nav>
          <button onClick={onHome}>
            <Home />
            Accueil
          </button>
          <button onClick={onExplore}>
            <Compass />
            Explorer
          </button>
          <button className="active" aria-current="page">
            <History />
            Historique
          </button>
        </nav>
        <label className="search">
          <Search />
          <input
            value={query}
            onChange={(event) => onQuery(event.target.value)}
            placeholder="Rechercher un titre…"
          />
        </label>
        <button className="mobile-explore" title="Explorer" onClick={onExplore}>
          <Compass />
        </button>
        <button
          className="mobile-history active"
          title="Historique"
          aria-current="page"
        >
          <History />
        </button>
        <button
          className="avatar"
          title={profile?.name || "Profil local"}
          onClick={onProfile}
        >
          {profile ? <ProfileAvatar avatar={profile.avatar} /> : "?"}
        </button>
      </header>
      <main className="explore-content history-content">
        <div className="explore-heading history-heading">
          <span>VOTRE CINÉMATHÈQUE</span>
          <h1>Votre historique</h1>
          <p>
            Retrouvez vos dernières séances et reprenez votre voyage là où vous
            l’avez laissé.
          </p>
          {profile && (
            <div className="history-profile">
              <ProfileAvatar avatar={profile.avatar} />
              <span>
                Historique de <strong>{profile.name}</strong>
              </span>
            </div>
          )}
        </div>
        {profileError ? (
          <div className="history-state error" role="alert">
            {profileError}
            <button onClick={() => location.reload()}>Réessayer</button>
          </div>
        ) : !profile || loading ? (
          <div className="history-state" role="status">
            <Sparkles className="spin" /> Chargement de votre historique…
          </div>
        ) : error ? (
          <div className="history-state error" role="alert">
            {error}
            <button onClick={() => setAttempt((value) => value + 1)}>
              Réessayer
            </button>
          </div>
        ) : items.length ? (
          <>
            <div className="history-section-title">
              <h2>Vos dernières séances</h2>
              <span>
                {items.length} titre{items.length > 1 ? "s" : ""}
              </span>
            </div>
            <div className="history-grid">
              {items.map((item) => {
                const percent = item.completed
                  ? 100
                  : item.duration > 0
                    ? Math.max(
                        0,
                        Math.min(
                          100,
                          Math.round((item.position / item.duration) * 100),
                        ),
                      )
                    : 0;
                const episode =
                  item.episode_title && item.episode_title !== item.title;
                return (
                  <button
                    className="history-card"
                    key={item.media_id}
                    onClick={() => onSelect({ id: item.media_id })}
                  >
                    <div className="history-poster">
                      <img
                        src={item.poster || fallback}
                        alt=""
                        loading="lazy"
                        onError={(event) => {
                          event.currentTarget.onerror = null;
                          event.currentTarget.src = fallback;
                        }}
                      />
                      <span className="history-play">
                        <Play fill="currentColor" />
                      </span>
                      <span className="history-badge">
                        {item.completed ? "TERMINÉ" : "À REPRENDRE"}
                      </span>
                    </div>
                    <div className="history-card-info">
                      <strong>{item.title || "Sans titre"}</strong>
                      <span>
                        {episode
                          ? `S${item.season} · E${item.episode} · ${item.episode_title}`
                          : "Votre dernière lecture"}
                      </span>
                      <div
                        className="history-progress"
                        role="progressbar"
                        aria-label={`Progression de ${item.title || "ce titre"}`}
                        aria-valuenow={percent}
                        aria-valuemin={0}
                        aria-valuemax={100}
                      >
                        <i style={{ width: `${percent}%` }} />
                      </div>
                      <div className="history-meta">
                        <span>
                          {item.completed
                            ? "Lecture terminée"
                            : `${Math.floor(item.position / 60)} min regardées`}
                        </span>
                        {item.duration > 0 && <span>{percent} %</span>}
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </>
        ) : (
          <div className="history-state history-empty-page">
            <History />
            <h2>Votre histoire commence ici</h2>
            <p>
              Vos films et séries apparaîtront ici dès votre première lecture.
            </p>
            <button onClick={onExplore}>Explorer le catalogue</button>
          </div>
        )}
      </main>
    </div>
  );
}
