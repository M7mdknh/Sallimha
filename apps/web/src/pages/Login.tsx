import { type FormEvent, useState } from "react";

import { ApiError, api } from "../api/client";
import { setLang } from "../i18n";
import { useT } from "../strings";

/** Mobile number and the password an admin gave the person (ADR-0018). */
export function Login({ onSignedIn }: { onSignedIn: () => void }) {
  const { t, lang, error } = useT();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setProblem("");
    try {
      const result = await api.login({ username: username.trim(), password });
      if (result.ok) onSignedIn();
      else setProblem(error("generic"));
    } catch (err) {
      setProblem(error(err instanceof ApiError ? err.code : "generic"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="login">
      <div className="login-card">
        <img className="login-logo" src="/brand/assets/sallimhum-logo.webp" alt="سلّمهم — Sallimhum Valet Parking" width={180} height={188} />
        <h1>{t("signInTitleApp")}</h1>
        <p className="muted">{t("signInHintApp")}</p>
        <form onSubmit={submit} noValidate>
          <label className="field">
            <span>{t("identifier")}</span>
            <input autoComplete="username" value={username} onChange={(e) => setUsername(e.target.value)}
              required dir="ltr" autoCapitalize="none" spellCheck={false} />
          </label>
          <label className="field">
            <span>{t("password")}</span>
            <input type="password" autoComplete="current-password" value={password}
              onChange={(e) => setPassword(e.target.value)} required dir="ltr" />
          </label>
          {problem ? <p className="form-error" role="alert">{problem}</p> : null}
          <button type="submit" className="btn btn-primary btn-block" disabled={busy}>
            {busy ? t("signingIn") : t("signIn")}
          </button>
        </form>
        <button type="button" className="btn btn-quiet" onClick={() => setLang(lang === "ar" ? "en" : "ar")}>
          {lang === "ar" ? "English" : "العربية"}
        </button>
      </div>
    </main>
  );
}
