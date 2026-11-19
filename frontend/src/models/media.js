export const fallback = "/assets/poster-placeholder.svg";
export const image = (item, wide = false) =>
  wide
    ? item?.backdrop_path ||
      item?.small_poster_path ||
      item?.poster_path ||
      fallback
    : item?.poster_path ||
      item?.small_poster_path ||
      item?.backdrop_path ||
      fallback;
export const title = (item) =>
  item?.title || item?.name || item?.original_title || "Sans titre";
