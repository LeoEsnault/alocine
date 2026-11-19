import { useEffect, useState } from "react";
import { apiFetch } from "../models/api";

export function useHistory(profile) {
  const [items, setItems] = useState([]),
    [loading, setLoading] = useState(true),
    [error, setError] = useState(""),
    [attempt, setAttempt] = useState(0);
  useEffect(() => {
    if (!profile?.id) return;
    const controller = new AbortController();
    setItems([]);
    setLoading(true);
    setError("");
    apiFetch(`/api/progress?profile_id=${profile.id}`, {
      signal: controller.signal,
    })
      .then((response) => {
        if (!response.ok) throw Error();
        return response.json();
      })
      .then((value) => setItems(value.items || []))
      .catch((reason) => {
        if (reason.name !== "AbortError")
          setError("Impossible de charger votre historique.");
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });
    return () => controller.abort();
  }, [profile?.id, attempt]);
  return { items, loading, error, setAttempt };
}
