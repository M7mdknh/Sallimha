import { useState } from "react";

import { type Schemas } from "../api/client";
import { type StringKey, useT } from "../strings";
import { useCommand } from "../useCommand";
import { Icon } from "./Icon";

type Check = Schemas["RemovalCheck"];
type Result = Schemas["RemovalResult"]["result"];

/** Delete for a place or a project (ADR-0024). The server first says what will happen: deleted for good (nothing was
 *  recorded), archived (records kept, hidden, read-only, can be restored) or refused (close first), and the confirm
 *  button says the same. */
export function RemoveCard({ kind, disabled, check, remove, onDone }: {
  kind: "place" | "project"; disabled: boolean; check: () => Promise<Check>;
  remove: (key: string) => Promise<Schemas["RemovalResult"]>; onDone: (result: Result) => void;
}) {
  const { t } = useT();
  const [plan, setPlan] = useState<Check | null>(null);
  const [asking, setAsking] = useState(false);
  const { run, busy, problem } = useCommand();
  async function ask() {
    setAsking(true);
    try { setPlan(await check()); } finally { setAsking(false); }
  }
  const explain = plan ? t(`removal_${kind}_${plan.action === "refused" ? plan.reason : plan.action}` as StringKey) : "";
  return (
    <section className="card" aria-labelledby={`remove-${kind}-h`} data-testid={`remove-${kind}`}>
      <h2 id={`remove-${kind}-h`}><Icon name="x" /> {t(kind === "place" ? "removePlace" : "removeProject")}</h2>
      <p className="muted">{t("removalHint")}</p>
      {plan ? (
        <div className="confirm-inline" role="group" aria-label={t(kind === "place" ? "removePlace" : "removeProject")}>
          <p className={plan.action === "refused" ? "notice" : "muted"} role="status">{explain}</p>
          {plan.action !== "refused" ? (
            <button type="button" className="btn btn-danger" data-mutation disabled={disabled || busy}
              onClick={() => run(remove, (r) => { setPlan(null); onDone(r.result); })}>
              {t(plan.action === "delete" ? "confirmDelete" : "confirmArchive")}
            </button>
          ) : null}
          <button type="button" className="btn btn-quiet" onClick={() => setPlan(null)}>{t("cancel")}</button>
        </div>
      ) : (
        <button type="button" className="btn btn-quiet btn-danger-quiet" disabled={disabled || asking} onClick={() => void ask()}>
          {t(kind === "place" ? "removePlace" : "removeProject")}
        </button>
      )}
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
    </section>
  );
}

/** The banner on an archived place or project, with Restore. */
export function ArchivedBanner({ disabled, restore, onDone }: { disabled: boolean;
  restore: (key: string) => Promise<unknown>; onDone: () => void }) {
  const { t } = useT();
  const { run, busy, problem } = useCommand();
  return (
    <div className="notice" role="status" data-testid="archived-banner">
      <p>{t("archivedNotice")}</p>
      <button type="button" className="btn btn-secondary" data-mutation disabled={disabled || busy}
        onClick={() => run(restore, onDone)}>{t("restore")}</button>
      {problem ? <p className="form-error" role="alert">{problem}</p> : null}
    </div>
  );
}
