import { useState } from "react";

import { api, type LiveSnapshot } from "../api/client";
import { formatElapsed } from "../elapsed";
import { useT } from "../strings";
import { CustomerStage } from "../valet/Register";
import { Icon } from "./Icon";
import { Id, StatusPill } from "./States";

/** ADR-0031: at a busy entrance the supervisor takes cars in (customer's number, card, plate and car) without waiting
 *  for a valet. Each car gets its WhatsApp ticket at once and waits in the valets' list «سيارات بانتظار الركن». The
 *  form stays open for the next car. */
export function RegisterAtEntrance({ eventId, disabled, onDone }: { eventId: number; disabled: boolean;
  onDone: () => Promise<void> }) {
  const { t } = useT();
  const [open, setOpen] = useState(false);
  const [last, setLast] = useState("");
  return (
    <section className="card entrance" aria-labelledby="entrance-h" data-testid="entrance-intake">
      <div className="entrance-head">
        <h2 id="entrance-h"><Icon name="car" /> {t("registerAtEntrance")}</h2>
        <button type="button" className={`btn ${open ? "btn-secondary" : "btn-primary"}`} aria-expanded={open}
          disabled={disabled && !open} onClick={() => setOpen(!open)}>
          {open ? t("close") : t("registerCar")}
        </button>
      </div>
      {open ? (
        <>
          <p className="muted">{t("registerAtEntranceHint")}</p>
          {last ? (
            <p className="notice notice-success" role="status" data-testid="entrance-done">
              <Icon name="check" /> {t("registeredWaiting")} <Id>{last}</Id>
            </p>
          ) : null}
          <CustomerStage refresh={onDone} onSent={setLast}
            register={(body, key) => api.registerCar(eventId, body, key)} />
        </>
      ) : null}
    </section>
  );
}

/** The cars waiting to be parked, oldest first, as the valets see them; one offered to a valet shows to whom. Opening
 *  a car gives the supervisor «اعرضها على فاليه» (an offer the valet accepts or declines). */
export function WaitingToPark({ rows, warn, current, onOpen }: { rows: LiveSnapshot["waiting"]; warn: number;
  current?: number; onOpen: (id: number) => void }) {
  const { t } = useT();
  if (rows.length === 0) return null;
  return (
    <section className="queue to-park" aria-labelledby="to-park-h" data-testid="waiting-to-park">
      <h2 id="to-park-h">{t("waitingToPark")} <span className="count-badge"><Id>{rows.length}</Id></span></h2>
      <ul className="rows">
        {rows.map((r) => (
          <li key={r.ticket_id}>
            <button type="button" className={`queue-row ${r.elapsed_s >= warn ? "is-late" : ""}`}
              aria-current={current === r.ticket_id ? "true" : undefined} onClick={() => onOpen(r.ticket_id)}>
              <span className="q-wait" title={t("waited")}><Id>{formatElapsed(r.elapsed_s)}</Id></span>
              <span className="q-car">
                <span className="q-id"><Id>{r.ticket}</Id></span>
                <span className="q-desc">{r.vehicle}</span>
              </span>
              <span className="q-who">
                {r.offered_to ? (
                  <StatusPill tone="info" icon="user" label={`${t("offeredTo")} ${r.offered_to}`} />
                ) : (
                  <StatusPill tone="warning" icon="clock" label={t("noValetYet")} />
                )}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
