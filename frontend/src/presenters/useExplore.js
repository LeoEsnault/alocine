import { useEffect, useState } from "react";
import { apiFetch } from "../models/api";

export function useExplore() {
  const [type, setType] = useState("tv"),
    [sort, setSort] = useState("best-rated"),
    [category, setCategory] = useState("all"),
    [categories, setCategories] = useState([]),
    [items, setItems] = useState([]),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(""),
    [visible, setVisible] = useState(36);
  useEffect(() => {
    apiFetch(`/api/categories`)
      .then((response) => (response.ok ? response.json() : Promise.reject()))
      .then((value) =>
        setCategories(
          (value.items || [])
            .map((entry) => ({
              id: String(entry?.id ?? entry?.value ?? ""),
              name: entry?.name ?? entry?.label ?? entry?.title ?? "",
            }))
            .filter((entry) => entry.id && entry.name)
            .sort((a, b) => a.name.localeCompare(b.name, "fr")),
        ),
      )
      .catch(() => setCategories([]));
  }, []);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setError("");
    setVisible(36);
    const filter =
      category === "all" ? "" : `&categories=${encodeURIComponent(category)}`;
    apiFetch(
      `/api/catalog?type=${type}&sortBy=${sort}&page=1&perPage=200${filter}`,
      { signal: controller.signal },
    )
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then((value) => setItems(value.items || []))
      .catch((reason) => {
        if (reason?.name !== "AbortError")
          setError("Le rayon demandé est momentanément inaccessible.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [type, sort, category]);
  const filtered = items;
  return {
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
  };
}
