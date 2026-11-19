import React from "react";
import { ChevronLeft, ChevronRight } from "lucide-react";
import { image, title } from "../models/media";

export function Row({ heading, items = [], onSelect }) {
  const id = `row-${heading.replaceAll(" ", "-")}`;
  const scroll = (direction) =>
    document
      .getElementById(id)
      ?.scrollBy({ left: direction * 760, behavior: "smooth" });
  return (
    <section className="shelf">
      <div className="shelf-title">
        <div>
          <span>Notre sélection</span>
          <h2>{heading}</h2>
        </div>
        <div className="row-actions">
          <button onClick={() => scroll(-1)}>
            <ChevronLeft />
          </button>
          <button onClick={() => scroll(1)}>
            <ChevronRight />
          </button>
        </div>
      </div>
      <div className="cards" id={id}>
        {items.map((item, i) => (
          <button
            className="card"
            key={`${item.id}-${i}`}
            onClick={() => onSelect(item)}
          >
            <img src={image(item)} alt="" loading="lazy" />
            <div className="card-shade" />
            <div className="card-info">
              <small>{item.type === "movie" ? "FILM" : "SÉRIE"}</small>
              <strong>{title(item)}</strong>
              <span>{item.year || item.release_year || "À découvrir"}</span>
            </div>
          </button>
        ))}
      </div>
    </section>
  );
}
