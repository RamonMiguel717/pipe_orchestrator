import { useState, type FormEvent } from "react";
import { t } from "../i18n";
import { setToken } from "./token";
import { useHadAuthError } from "./useToken";

/** Tela inteira pedindo o token quando não há um salvo (ou quando a API devolveu 401). */
export function ConnectScreen() {
  const [value, setValue] = useState("");
  const [error, setError] = useState<string | null>(null);
  const hadAuthError = useHadAuthError();

  function submit(event: FormEvent) {
    event.preventDefault();
    const token = value.trim();
    if (!token) {
      setError(t("connect.required"));
      return;
    }
    setError(null);
    setToken(token);
  }

  return (
    <div className="connect-page" data-testid="connect-screen">
      <form className="connect-card" onSubmit={submit}>
        <div className="connect-brand">
          <span className="brand-name">{t("app.name")}</span>
          <span className="muted">{t("app.tagline")}</span>
        </div>
        <h1>{t("connect.title")}</h1>
        <p>{t("connect.intro")}</p>
        <p className="connect-hint">{t("connect.hint")}</p>
        {hadAuthError && (
          <div className="alert alert-error" role="alert">
            {t("connect.invalid")}
          </div>
        )}
        <label className="field">
          <span>{t("connect.label")}</span>
          <input
            type="password"
            name="token"
            autoComplete="off"
            spellCheck={false}
            placeholder={t("connect.placeholder")}
            value={value}
            onChange={(event) => setValue(event.target.value)}
            data-testid="token-input"
          />
        </label>
        {error && (
          <div className="error-inline" role="alert">
            {error}
          </div>
        )}
        <button type="submit" className="btn btn-primary" data-testid="token-submit">
          {t("connect.submit")}
        </button>
      </form>
    </div>
  );
}
