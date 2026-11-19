import React from "react";
import {
  ArrowLeft,
  Clock,
  History,
  Home,
  Play,
  Plus,
  Search,
  Sparkles,
  Star,
} from "lucide-react";
import { fallback, image, title } from "../models/media";
import { useDetail } from "../presenters/useDetail";
import { ProfileAvatar } from "./Profiles";
import { Player } from "./Player";

export function Detail({
  id,
  onBack,
  profile,
  onProfile,
  query,
  onQuery,
  onHistory,
}) {
  const {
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
  } = useDetail({ id, profile });
  if (error)
    return (
      <div className="state error">
        {error}
        <button onClick={onBack}>
          <ArrowLeft /> Retour au catalogue
        </button>
      </div>
    );
  if (!detail)
    return (
      <div className="state">
        <Sparkles className="spin" /> Chargement de la fiche…
      </div>
    );
  return (
    <div className="detail-page">
      <div className="detail-nav">
        <button onClick={onBack} title="Retour">
          <ArrowLeft />
        </button>
        <button className="detail-brand" onClick={onBack}>
          <i>K</i>
          <span>Knockturn Alley</span>
        </button>
        <nav>
          <button onClick={onBack}>
            <Home />
            Accueil
          </button>
          <button onClick={onHistory}>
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
        <button
          className="mobile-history"
          title="Historique"
          onClick={onHistory}
        >
          <History />
        </button>
        <button className="avatar" onClick={onProfile}>
          {profile ? <ProfileAvatar avatar={profile.avatar} /> : "?"}
        </button>
      </div>
      <section
        className="detail-hero"
        style={{
          backgroundImage: `url("${media.posters?.small || image(media, true)}")`,
        }}
      >
        <div className="detail-filter" />
        <div className="detail-copy">
          <div className="eyebrow">
            <span />
            {detail.isSeries ? "SÉRIE ORIGINALE" : "FILM"}
          </div>
          <h1>{title(media)}</h1>
          <div className="detail-meta">
            <b>
              <Star fill="currentColor" />{" "}
              {media.rating || media.vote_average || "Nouveau"}
            </b>
            <span>{media.year || ""}</span>
            {detail.isSeries && (
              <span>
                {seasonCount} saison{seasonCount > 1 ? "s" : ""}
              </span>
            )}
          </div>
          <div className="genres">
            {categories.map((c, i) => (
              <span key={i}>{c.name || c}</span>
            ))}
          </div>
          <p>
            {media.overview ||
              media.description ||
              "Découvrez ce titre dans votre cinémathèque."}
          </p>
          <div className="buttons">
            <button
              className="primary"
              onClick={() =>
                play(
                  detail.isSeries ? resumeItem || playerEpisodes[0] : movieItem,
                )
              }
            >
              <Play fill="currentColor" />
              {resume ? "Reprendre" : "Regarder"}
            </button>
            <button className="circle">
              <Plus />
            </button>
          </div>
        </div>
      </section>
      <main className="detail-content">
        <div className="detail-main">
          <div className="detail-toolbar">
            <h2>{detail.isSeries ? "Épisodes" : "Lecture"}</h2>
            <div className="language">
              <button
                className={language === "fr" ? "selected" : ""}
                onClick={() => setLanguage("fr")}
              >
                VF
              </button>
              <button
                className={language === "vo" ? "selected" : ""}
                onClick={() => setLanguage("vo")}
              >
                VO
              </button>
            </div>
          </div>
          {detail.isSeries ? (
            <>
              <div className="seasons">
                {Array.from({ length: seasonCount }, (_, i) => i + 1).map(
                  (n) => (
                    <button
                      className={season === n ? "selected" : ""}
                      onClick={() => setSeason(n)}
                      key={n}
                    >
                      Saison {n}
                    </button>
                  ),
                )}
              </div>
              <div className="episodes">
                {detail.episodes.map((episode, i) => {
                  const watched = episodeProgress[Number(episode.episode)],
                    completed = Boolean(watched?.completed),
                    percent = completed
                      ? 100
                      : watched?.duration
                        ? Math.min(
                            100,
                            (watched.position / watched.duration) * 100,
                          )
                        : 0;
                  return (
                    <button
                      className={`episode ${completed ? "watched" : watched?.position ? "in-progress" : ""}`}
                      key={episode.id || i}
                      onClick={() => play(playerEpisodes[i])}
                    >
                      <div className="episode-image">
                        <img src={episode.poster || fallback} />
                        <span>
                          <Play fill="currentColor" />
                        </span>
                        {completed && <b className="watched-badge">✓ Vu</b>}
                        {percent > 0 && (
                          <i className="episode-progress">
                            <b style={{ width: `${percent}%` }} />
                          </i>
                        )}
                      </div>
                      <div>
                        <small>
                          ÉPISODE {episode.episode || i + 1}{" "}
                          {completed
                            ? "· TERMINÉ"
                            : watched?.position
                              ? "· EN COURS"
                              : ""}
                        </small>
                        <h3>{episode.name || `Épisode ${i + 1}`}</h3>
                        <p>{episode.overview || "Aucun résumé disponible."}</p>
                        <em>
                          <Clock />
                          {completed
                            ? "Épisode terminé"
                            : watched?.position
                              ? `${Math.floor(watched.position / 60)} min regardées sur ${episode.runtime?.minutes || Math.ceil(watched.duration / 60)} min`
                              : episode.runtime?.human || ""}
                        </em>
                      </div>
                    </button>
                  );
                })}
              </div>
            </>
          ) : (
            <button className="movie-play" onClick={() => play(movieItem)}>
              <Play fill="currentColor" />
              <div>
                <strong>Lancer le film</strong>
                <span>{language.toUpperCase()}</span>
              </div>
            </button>
          )}
        </div>
        <aside>
          <h3>À propos</h3>
          <dl>
            <dt>Type</dt>
            <dd>{detail.isSeries ? "Série" : "Film"}</dd>
            <dt>Genres</dt>
            <dd>
              {categories.map((c) => c.name || c).join(", ") || "Non renseigné"}
            </dd>
            <dt>Langue</dt>
            <dd>{language.toUpperCase()}</dd>
          </dl>
        </aside>
      </main>
      {playing && (
        <Player
          item={playing}
          episodes={detail.isSeries ? playerEpisodes : []}
          onPlayEpisode={setPlaying}
          onClose={() => setPlaying(null)}
        />
      )}
    </div>
  );
}
