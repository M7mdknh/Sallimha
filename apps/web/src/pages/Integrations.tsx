import { useState } from "react";

import { api, type Me } from "../api/client";
import { Icon } from "../components/Icon";
import { Id, PageData, StatusPill } from "../components/States";
import { useT } from "../strings";
import { usePoll } from "../usePoll";
import { SettingsTabs } from "./SettingsTabs";

/** The wa.me link with the ready message and its QR code, to share or print (ADR-0020). */
function FrontDeskEntry() {
  const { t } = useT();
  const poll = usePoll(api.frontDesk, 300_000, []);
  const [copied, setCopied] = useState<"" | "ok" | "failed">("");
  return (
    <section className="card" aria-labelledby="fd-h" data-testid="front-desk">
      <h2 id="fd-h"><Icon name="message" /> {t("frontDeskTitle")}</h2>
      <PageData poll={poll}>
        {(f) => f.link ? (
          <>
            <p className="muted">{t("frontDeskHint")}</p>
            <p><Id>{f.number}</Id> · <bdi>{f.text}</bdi></p>
            <p className="row-actions start">
              <a className="btn btn-secondary wrap-anywhere" href={f.link} target="_blank" rel="noreferrer" dir="ltr">
                wa.me/{f.number.replace("+", "")}
              </a>
              <button type="button" className="btn btn-quiet" onClick={async () => {
                try { await navigator.clipboard.writeText(f.link); setCopied("ok"); } catch { setCopied("failed"); }
                window.setTimeout(() => setCopied(""), 4000);
              }}>{t("copyLink")}</button>
              {copied === "ok" ? <span className="muted" role="status">{t("copied")}</span> : null}
              {copied === "failed" ? <span className="form-error" role="alert">{t("copyFailed")}</span> : null}
            </p>
            <img className="qr-code" src={f.qr_svg_data_uri} alt={t("qrAlt")} width={220} height={220} />
          </>
        ) : <p className="muted">{t("frontDeskMissing")}</p>}
      </PageData>
    </section>
  );
}

/** Readiness flags only. Credential values are never sent to the browser and are never entered here. */
export function Integrations({ me }: { me: Me }) {
  const { t } = useT();
  const poll = usePoll(api.whatsapp, 30_000, []);
  const flag = (on: boolean) => (
    <StatusPill tone={on ? "success" : "warning"} icon={on ? "check" : "alert"} label={on ? t("isSet") : t("notSet")} />
  );
  return (
    <main className="page">
      <h1>{t("integrationsTitle")}</h1>
      <SettingsTabs me={me} />
      <FrontDeskEntry />
      <PageData poll={poll}>
        {(w) => (
          <section className="card" aria-labelledby="wa-h">
            <h2 id="wa-h" className="visually-hidden">{t("integrationsTitle")}</h2>
            {w.status === "simulated" ? <p className="sim-banner">{t("simLabel")}</p> : null}
            <dl className="facts">
              <div><dt>{t("status")}</dt><dd>{t(`health_${w.status}` as never)}</dd></div>
              <div><dt>{t("transport")}</dt><dd><bdi dir="ltr">{w.transport}</bdi></dd></div>
              <div><dt>{t("senderReady")}</dt><dd>{flag(w.sender_ready)}</dd></div>
              <div><dt>{t("signatureSecret")}</dt><dd>{flag(w.signature_secret_set)}</dd></div>
              <div><dt>{t("verifyToken")}</dt><dd>{flag(w.webhook_verification_set)}</dd></div>
            </dl>
            <p className="muted">{t("integrationsHint")}</p>
          </section>
        )}
      </PageData>
    </main>
  );
}
