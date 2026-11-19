import { useState } from "react";

export function useWhoWatching(onAdd) {
  const [adding, setAdding] = useState(false);
  const [name, setName] = useState("");
  const [avatar, setAvatar] = useState(0);
  const create = async (event) => {
    event.preventDefault();
    if (!name.trim()) return;
    await onAdd({ name: name.trim(), avatar });
    setAdding(false);
    setName("");
  };
  return { adding, setAdding, name, setName, avatar, setAvatar, create };
}

export function useProfileMenu(profile, onUpdate) {
  const [editing, setEditing] = useState(false);
  const [avatar, setAvatar] = useState(profile?.avatar || 0);
  const [language, setLanguage] = useState(profile?.language || "fr");
  const [autoNext, setAutoNext] = useState(profile?.auto_next_seconds ?? 10);
  const [saving, setSaving] = useState(false);
  const save = async () => {
    setSaving(true);
    await onUpdate({
      ...profile,
      avatar,
      language,
      auto_next_seconds: Number(autoNext),
    });
    setSaving(false);
    setEditing(false);
  };
  const autoNextLabel =
    Number(autoNext) === 0
      ? "Désactivé"
      : Number(autoNext) < 60
        ? `${autoNext} s`
        : `${Math.floor(autoNext / 60)} min ${autoNext % 60 ? `${autoNext % 60} s` : ""}`;
  return {
    editing,
    setEditing,
    avatar,
    setAvatar,
    language,
    setLanguage,
    autoNext,
    setAutoNext,
    saving,
    save,
    autoNextLabel,
  };
}
