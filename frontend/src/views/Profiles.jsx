import React from "react";
import { Plus, X } from "lucide-react";
import { useProfileMenu, useWhoWatching } from "../presenters/useProfiles";

export const ProfileAvatar = ({ avatar = 0, className = "" }) => (
  <span className={`profile-avatar avatar-${avatar} ${className}`} />
);

export function WhoWatching({
  profiles,
  onSelect,
  onAdd,
  canClose = false,
  onClose,
}) {
  const { adding, setAdding, name, setName, avatar, setAvatar, create } =
    useWhoWatching(onAdd);
  return (
    <div className="watching">
      <div className="watching-panel">
        {canClose && (
          <button className="modal-close" onClick={onClose}>
            <X />
          </button>
        )}
        <small>PROFILS</small>
        <h1>Qui regarde ?</h1>
        {adding ? (
          <form className="profile-create" onSubmit={create}>
            <ProfileAvatar avatar={avatar} />
            <input
              value={name}
              onChange={(event) => setName(event.target.value)}
              placeholder="Nom du profil"
              maxLength="40"
              autoFocus
            />
            <div className="avatar-picker">
              {Array.from({ length: 6 }, (_, index) => (
                <button
                  type="button"
                  className={avatar === index ? "selected" : ""}
                  onClick={() => setAvatar(index)}
                  key={index}
                >
                  <ProfileAvatar avatar={index} />
                </button>
              ))}
            </div>
            <div>
              <button className="primary-profile">Créer le profil</button>
              <button type="button" onClick={() => setAdding(false)}>
                Annuler
              </button>
            </div>
          </form>
        ) : (
          <div className="profile-grid">
            {profiles.map((profile) => (
              <button onClick={() => onSelect(profile)} key={profile.id}>
                <ProfileAvatar avatar={profile.avatar} />
                <strong>{profile.name}</strong>
              </button>
            ))}
            {profiles.length < 5 && (
              <button onClick={() => setAdding(true)}>
                <span className="profile-add">
                  <Plus />
                </span>
                <strong>Ajouter</strong>
              </button>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

export function ProfileMenu({ profile, onClose, onSwitch, onUpdate }) {
  const {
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
  } = useProfileMenu(profile, onUpdate);
  return (
    <div
      className="account-modal"
      onMouseDown={(event) => event.target === event.currentTarget && onClose()}
    >
      <section className="profile-menu">
        <button className="modal-close" onClick={onClose}>
          <X />
        </button>
        <ProfileAvatar avatar={editing ? avatar : profile?.avatar} />
        <h2>{profile?.name}</h2>
        <p>Mode local</p>
        {editing ? (
          <div className="profile-settings">
            <label>Choisir un avatar</label>
            <div className="avatar-picker">
              {Array.from({ length: 6 }, (_, index) => (
                <button
                  type="button"
                  className={avatar === index ? "selected" : ""}
                  onClick={() => setAvatar(index)}
                  key={index}
                >
                  <ProfileAvatar avatar={index} />
                </button>
              ))}
            </div>
            <label>Langue de lecture par défaut</label>
            <div className="language-choice">
              <button
                className={language === "fr" ? "selected" : ""}
                onClick={() => setLanguage("fr")}
              >
                VF · Français
              </button>
              <button
                className={language === "vo" ? "selected" : ""}
                onClick={() => setLanguage("vo")}
              >
                VO · Originale
              </button>
            </div>
            <div className="auto-next-setting">
              <label>
                <span>Épisode suivant par défaut</span>
                <b>{autoNextLabel}</b>
              </label>
              <input
                type="range"
                min="0"
                max="600"
                step="5"
                value={autoNext}
                onChange={(event) => setAutoNext(Number(event.target.value))}
              />
              <div>
                <small>Désactivé</small>
                <small>10 min</small>
              </div>
              <p>
                Le compte à rebours de 10 secondes commencera à ce moment avant
                la fin. Chaque série peut garder son propre réglage.
              </p>
            </div>
            <button
              className="profile-action primary-profile"
              disabled={saving}
              onClick={save}
            >
              {saving ? "Enregistrement…" : "Enregistrer"}
            </button>
            <button
              className="profile-action"
              onClick={() => setEditing(false)}
            >
              Annuler
            </button>
          </div>
        ) : (
          <>
            <div className="profile-preference">
              Langue : <b>{profile?.language === "vo" ? "VO" : "VF"}</b> ·
              Épisode suivant :{" "}
              <b>
                {profile?.auto_next_seconds === 0
                  ? "désactivé"
                  : `${profile?.auto_next_seconds ?? 10} s`}
              </b>
            </div>
            <button className="profile-action" onClick={() => setEditing(true)}>
              Modifier le profil
            </button>
            <button className="profile-action" onClick={onSwitch}>
              Changer de profil
            </button>
          </>
        )}
      </section>
    </div>
  );
}
