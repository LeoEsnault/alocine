import React from "react";
import { Compass, History, Home, Search, Sparkles } from "lucide-react";
import { image, title } from "../models/media";
import { useExplore } from "../presenters/useExplore";
import { ProfileAvatar } from "./Profiles";

export function ExplorePage({
  onBack,
  onSelect,
  onHistory,
  onProfile,
  profile,
  query,
  onQuery,
}) {
  const {
    type,
    setType,
    sort,
    setSort,
    category,
    setCategory,
    categories,
    loading,
    error,
    visible,
    setVisible,
    filtered,
  } = useExplore();
  return (
    <div className="explore-page">
      <header>
        <button className="brand explore-brand" onClick={onBack}>
          <i>K</i>
          <span>
            Knockturn<small>Alley</small>
          </span>
        </button>
        <nav>
          <button onClick={onBack}>
            <Home />
            Accueil
          </button>
          <button className="active">
            <Compass />
            Explorer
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
        <button className="mobile-explore active" title="Explorer">
          <Compass />
        </button>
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
      </header>
      <main className="explore-content">
        <div className="explore-heading">
          <span>LA SALLE SUR DEMANDE</span>
          <h1>Que voulez-vous regarder ?</h1>
          <p>
            Parcourez les rayons de la cinémathèque par catégorie et laissez la
            magie choisir la suite.
          </p>
        </div>
        <div className="explore-controls">
          <div className="explore-toggle">
            <button
              className={type === "tv" ? "selected" : ""}
              onClick={() => setType("tv")}
            >
              Séries
            </button>
            <button
              className={type === "movie" ? "selected" : ""}
              onClick={() => setType("movie")}
            >
              Films
            </button>
          </div>
          <div className="explore-toggle">
            <button
              className={sort === "best-rated" ? "selected" : ""}
              onClick={() => setSort("best-rated")}
            >
              Mieux notés
            </button>
            <button
              className={sort === "newest" ? "selected" : ""}
              onClick={() => setSort("newest")}
            >
              Nouveautés
            </button>
          </div>
        </div>
        {categories.length > 0 && (
          <div className="category-scroll">
            <button
              className={category === "all" ? "selected" : ""}
              onClick={() => setCategory("all")}
            >
              Tout
            </button>
            {categories.map((entry) => (
              <button
                className={category === entry.id ? "selected" : ""}
                onClick={() => setCategory(entry.id)}
                key={entry.id}
              >
                {entry.name}
              </button>
            ))}
          </div>
        )}
        {loading ? (
          <div className="explore-state">
            <Sparkles className="spin" /> Les étagères se réorganisent…
          </div>
        ) : error ? (
          <div className="explore-state error">{error}</div>
        ) : filtered.length ? (
          <>
            <div className="explore-grid">
              {filtered.slice(0, visible).map((item, index) => (
                <button
                  className="card"
                  onClick={() => onSelect(item)}
                  key={`${item.id}-${index}`}
                >
                  <img src={image(item)} alt="" loading="lazy" />
                  <div className="card-shade" />
                  <div className="card-info">
                    <small>{type === "movie" ? "FILM" : "SÉRIE"}</small>
                    <strong>{title(item)}</strong>
                    <span>{item.year || item.release_year || ""}</span>
                  </div>
                </button>
              ))}
            </div>
            {visible < filtered.length && (
              <button
                className="explore-more"
                onClick={() => setVisible((value) => value + 36)}
              >
                Découvrir davantage
              </button>
            )}
          </>
        ) : (
          <div className="explore-state">Aucun titre trouvé dans ce rayon.</div>
        )}
      </main>
    </div>
  );
}
