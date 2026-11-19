import React from "react";
import { Sparkles, X } from "lucide-react";
import { image, title } from "../models/media";

export function SearchResultsModal({
  query,
  loading,
  error,
  results,
  onClose,
  onSelect,
}) {
  if (!query) return null;
  return (
    <div
      className="search-modal"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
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
          <button aria-label="Fermer" onClick={onClose}>
            <X />
          </button>
        </div>
        {loading ? (
          <div className="search-status">
            <Sparkles className="spin" /> Recherche en cours…
          </div>
        ) : error ? (
          <div className="search-status error">{error}</div>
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
                onClick={() => onSelect(item)}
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
  );
}
