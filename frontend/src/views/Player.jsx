import React from "react";
import { Maximize, Minimize, Play, Settings, X } from "lucide-react";
import { usePlayer } from "../presenters/usePlayer";

export function Player({ item, episodes, onPlayEpisode, onClose }) {
  const {
    playerBoxRef,
    videoRef,
    fullscreen,
    toggleFullscreen,
    availableLanguages,
    setSettingsOpen,
    error,
    settingsOpen,
    audioLanguage,
    setAudioLanguage,
    settingValue,
    setSettingValue,
    saveSeriesSetting,
    settingSaved,
    countdown,
    setCountdown,
    skipAutoRef,
  } = usePlayer({ item, episodes, onPlayEpisode });
  return (
    <div
      className="player-modal"
      onClick={(e) => e.target === e.currentTarget && onClose()}
    >
      <button
        className="close"
        onClick={() => window.location.reload()}
        title="Fermer le lecteur"
      >
        <X />
      </button>
      <div className="player-box" ref={playerBoxRef}>
        <div className="player-head">
          <h3>{item.title}</h3>
          <div className="player-tools">
            {(episodes.length > 0 || availableLanguages.length > 1) && (
              <button
                title="Réglages du lecteur"
                onClick={() => setSettingsOpen(true)}
              >
                <Settings />
              </button>
            )}
            <button
              title={fullscreen ? "Quitter le plein écran" : "Plein écran"}
              onClick={toggleFullscreen}
            >
              {fullscreen ? <Minimize /> : <Maximize />}
            </button>
          </div>
        </div>
        <video
          ref={videoRef}
          controls
          controlsList="nofullscreen"
          playsInline
          preload="auto"
        />
        {error && <p className="player-error">{error}</p>}
        {settingsOpen && (
          <div className="next-settings">
            <button
              className="settings-close"
              onClick={() => setSettingsOpen(false)}
            >
              <X />
            </button>
            <Settings />
            <h4>Réglages du lecteur</h4>
            {availableLanguages.includes("fr") &&
              availableLanguages.includes("vo") && (
                <div className="player-language-setting">
                  <span>Langue audio</span>
                  <div className="language-choice">
                    <button
                      className={audioLanguage === "fr" ? "selected" : ""}
                      onClick={() => {
                        setAudioLanguage("fr");
                        localStorage.setItem("alocine_language", "fr");
                      }}
                    >
                      VF · Français
                    </button>
                    <button
                      className={audioLanguage === "vo" ? "selected" : ""}
                      onClick={() => {
                        setAudioLanguage("vo");
                        localStorage.setItem("alocine_language", "vo");
                      }}
                    >
                      VO · English
                    </button>
                  </div>
                </div>
              )}
            {episodes.length > 0 && (
              <>
                <p>
                  Choisissez quand lancer le compte à rebours de 10 secondes.
                </p>
                <div className="auto-next-setting next-trigger-setting">
                  <label>
                    <span>Avant la fin</span>
                    <b>
                      {Number(settingValue) === 0
                        ? "Désactivé"
                        : Number(settingValue) < 60
                          ? `${settingValue} s`
                          : `${Math.floor(Number(settingValue) / 60)} min ${Number(settingValue) % 60 ? `${Number(settingValue) % 60} s` : ""}`}
                    </b>
                  </label>
                  <input
                    type="range"
                    min="0"
                    max="900"
                    step="5"
                    value={settingValue}
                    onChange={(event) =>
                      setSettingValue(Number(event.target.value))
                    }
                  />
                  <div>
                    <small>Désactivé</small>
                    <small>15 min</small>
                  </div>
                </div>
                <small>
                  Exemple : 60 secondes permet d’ignorer un générique d’une
                  minute.
                </small>
                <button
                  className="save-next-setting"
                  onClick={saveSeriesSetting}
                >
                  {settingSaved
                    ? "✓ Enregistré"
                    : "Enregistrer pour cette série"}
                </button>
              </>
            )}
          </div>
        )}
        {countdown !== null && (
          <div className="next-overlay">
            <div
              className="countdown-ring"
              style={{ "--progress": `${(10 - countdown) * 36}deg` }}
            >
              <b>{countdown}</b>
            </div>
            <p>Prochain épisode</p>
            <h4>{episodes[item.index + 1]?.title || "Épisode suivant"}</h4>
            <p>
              Lecture automatique dans <b>{countdown}</b> seconde
              {countdown > 1 ? "s" : ""}
            </p>
            <button onClick={() => setCountdown(0)}>
              ▶ Lancer maintenant
            </button>
            <button
              onClick={() => {
                skipAutoRef.current = true;
                setCountdown(null);
              }}
            >
              Rester sur cet épisode
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
