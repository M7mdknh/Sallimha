// Development simulator API (SIMULATED WhatsApp). Imported only by the simulator page, which production builds omit.
import { call, type Schemas } from "../api/client";

export type SimPhone = Schemas["SimPhone"];
export type SimMessage = Schemas["SimMessage"];

export const devApi = {
  simOutage: () => call<Schemas["SimOutage"]>("GET", "/api/dev/sim/outage"),
  setSimOutage: (down: boolean) => call<Schemas["SimOutage"]>("POST", "/api/dev/sim/outage", { down }),
  simNextSend: (mode: "permanent" | "unknown" | "transient") =>
    call<Schemas["SimNextSendRequest"]>("POST", "/api/dev/sim/next-send", { mode }),
  simPhones: () => call<SimPhone[]>("GET", "/api/dev/sim/phones"),
  simMessages: (phone: string) => call<SimMessage[]>("GET", `/api/dev/sim/messages?phone=${encodeURIComponent(phone)}`),
  simSend: (body: Schemas["SimSendRequestRequest"]) => call<Schemas["SimSendResponse"]>("POST", "/api/dev/sim/send", body),
};
