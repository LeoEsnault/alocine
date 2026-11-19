import React from "react";
import {
  Compass,
  History,
  Home,
  Info,
  Play,
  Search,
  Sparkles,
  X,
} from "lucide-react";
import { image, title } from "../models/media";
import { useApp } from "../presenters/useApp";
import { Detail } from "./Detail";
import { ExplorePage } from "./ExplorePage";
import { HistoryPage } from "./HistoryPage";
import { ProfileAvatar, ProfileMenu, WhoWatching } from "./Profiles";
import { Row } from "./Row";
import { SearchResultsModal } from "./SearchResultsModal";

export function App() {
  const {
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
  } = useApp();
  if (mediaId)
    return (
      <>
        <Detail
          id={mediaId}
          onBack={closeDetail}
          profile={profile}
          onProfile={() => setProfileOpen(true)}
          query={query}
          onQuery={setQuery}
          onHistory={openHistory}
        />
        <SearchResultsModal
          query={query}
          loading={searchLoading}
          error={searchError}
          results={results}
          onClose={() => setQuery("")}
          onSelect={openDetail}
        />{" "}
        {profileOpen && (
          <ProfileMenu
            profile={profile}
            onClose={() => setProfileOpen(false)}
            onSwitch={() => {
              setProfileOpen(false);
              setWatchOpen(true);
            }}
            onUpdate={updateProfile}
          />
        )}{" "}
        {watchOpen && (
          <WhoWatching
            profiles={profiles}
            onSelect={selectProfile}
            onAdd={addProfile}
            canClose={Boolean(profile)}
            onClose={() => setWatchOpen(false)}
          />
        )}
      </>
    );
  if (exploreOpen || historyOpen)
    return (
      <>
        {exploreOpen ? (
          <ExplorePage
            onBack={() => navigate("/")}
            onSelect={openDetail}
            profile={profile}
            query={query}
            onQuery={setQuery}
            onProfile={() => setProfileOpen(true)}
            onHistory={openHistory}
          />
        ) : (
          <HistoryPage
            profile={profile}
            profileError={profileError}
            onHome={() => navigate("/")}
            onExplore={openExplore}
            onSelect={openDetail}
            onProfile={() => setProfileOpen(true)}
            query={query}
            onQuery={setQuery}
          />
        )}
        <SearchResultsModal
          query={query}
          loading={searchLoading}
          error={searchError}
          results={results}
          onClose={() => setQuery("")}
          onSelect={openDetail}
        />{" "}
        {profileOpen && (
          <ProfileMenu
            profile={profile}
            onClose={() => setProfileOpen(false)}
            onSwitch={() => {
              setProfileOpen(false);
              setWatchOpen(true);
            }}
            onUpdate={updateProfile}
          />
        )}{" "}
        {watchOpen && (
          <WhoWatching
            profiles={profiles}
            onSelect={selectProfile}
            onAdd={addProfile}
            canClose={Boolean(profile)}
            onClose={() => setWatchOpen(false)}
          />
        )}
      </>
    );
  if (loading)
    return (
      <div className="state">
        <Sparkles className="spin" /> {loadingSpell}
      </div>
    );
  if (error)
    return (
      <div className="state error">
        {error}
        <button onClick={() => location.reload()}>Réessayer</button>
      </div>
    );
  return (
    <div>
      <header>
        <a className="brand" href="#">
          <i>K</i>
          <span>
            Knockturn<small>Alley</small>
          </span>
        </a>
        <nav>
          <a className="active" href="#">
            <Home />
            Accueil
          </a>
          <button onClick={openExplore}>
            <Compass />
            Explorer
          </button>
          <a href="#series">Séries</a>
          <a href="#films">Films</a>
          <button onClick={openHistory}>
            <History />
            Historique
          </button>
        </nav>
        <label className="search">
          <Search />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Rechercher un titre…"
          />
        </label>
        <button
          className="mobile-explore"
          title="Explorer"
          onClick={openExplore}
        >
          <Compass />
        </button>
        <button
          className="mobile-history"
          title="Historique"
          onClick={openHistory}
        >
          <History />
        </button>
        <button
          className="avatar"
          title={profile?.name || "Profil local"}
          onClick={() => setProfileOpen(true)}
        >
          {profile ? <ProfileAvatar avatar={profile.avatar} /> : "?"}
        </button>
      </header>
      <>
        <section
          className="hero"
          style={{ backgroundImage: `url("${image(hero, true)}")` }}
        >
          <div className="hero-filter" />
          <div className="hero-copy">
            <div className="eyebrow">
              <span />À LA UNE · {hero?.type === "movie" ? "FILM" : "SÉRIE"}
            </div>
            <h1>{title(hero)}</h1>
            <p>
              {hero?.overview ||
                hero?.description ||
                "Une sélection choisie dans notre cinémathèque. Découvrez cette œuvre et laissez-vous emporter."}
            </p>
            <div className="meta">
              <b>★ {hero?.vote_average || hero?.rating || "Nouveau"}</b>
              <span>{hero?.year || hero?.release_year || ""}</span>
            </div>
            <div className="buttons">
              <button className="primary" onClick={() => openDetail(hero)}>
                <Play fill="currentColor" />
                Regarder
              </button>
              <button onClick={() => openDetail(hero)}>
                <Info />
                Plus d’infos
              </button>
            </div>
          </div>
          <div className="scroll-mark">
            DÉCOUVRIR
            <span />
          </div>
        </section>
        <main className="content">
          <div id="series">
            <Row
              heading="Séries incontournables"
              items={data.series}
              onSelect={openDetail}
            />
          </div>
          <div id="films">
            <Row
              heading="Films à ne pas manquer"
              items={data.movies}
              onSelect={openDetail}
            />
          </div>
          <Row
            heading="Nouveautés"
            items={[
              ...(data.featuredSeries || []),
              ...(data.featuredMovies || []),
            ]}
            onSelect={openDetail}
          />
        </main>
      </>
      {query && (
        <div
          className="search-modal"
          onMouseDown={(event) =>
            event.target === event.currentTarget && setQuery("")
          }
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-label="Résultats de recherche"
          >
            <div className="search-modal-head">
              <div>
                <small>RECHERCHE</small>
                <h2>
                  {query.trim().length < 2
                    ? "Continuez à saisir…"
                    : `Résultats pour « ${query.trim()} »`}
                </h2>
              </div>
              <button aria-label="Fermer" onClick={() => setQuery("")}>
                <X />
              </button>
            </div>
            {searchLoading ? (
              <div className="search-status">
                <Sparkles className="spin" /> Recherche en cours…
              </div>
            ) : searchError ? (
              <div className="search-status error">{searchError}</div>
            ) : query.trim().length < 2 ? (
              <div className="search-status">
                Saisissez au moins deux caractères.
              </div>
            ) : results.length ? (
              <div className="result-grid">
                {results.map((item, i) => (
                  <button
                    className="card"
                    key={`${item.type || "media"}-${item.id}-${i}`}
                    onClick={() => openDetail(item)}
                  >
                    <img src={image(item)} alt="" />
                    <div className="card-shade" />
                    <div className="card-info">
                      <small>{item.type === "movie" ? "FILM" : "SÉRIE"}</small>
                      <strong>{title(item)}</strong>
                      <span>{item.year || item.release_year || ""}</span>
                    </div>
                  </button>
                ))}
              </div>
            ) : (
              <div className="search-status">Aucun résultat trouvé.</div>
            )}
          </section>
        </div>
      )}
      {profileOpen && (
        <ProfileMenu
          profile={profile}
          onClose={() => setProfileOpen(false)}
          onSwitch={() => {
            setProfileOpen(false);
            setWatchOpen(true);
          }}
          onUpdate={updateProfile}
        />
      )}
      {watchOpen && (
        <WhoWatching
          profiles={profiles}
          onSelect={selectProfile}
          onAdd={addProfile}
          canClose={Boolean(profile)}
          onClose={() => setWatchOpen(false)}
        />
      )}
      <footer>
        <span>Knockturn Alley</span>
        <small>Prototype React + FastAPI isolé de Laravel</small>
      </footer>
    </div>
  );
}
