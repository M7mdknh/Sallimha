// The first stage's answers (card number, customer number, plate, description, language) survive moving between screens but live
// only in memory: never written to the device, gone on reload or sign-out (ADR-0011).
import { EMPTY_PHONE, type PhoneValue } from "../components/PhoneField";
import { EMPTY_PLATE, type PlateValue } from "../components/PlateField";
import { EMPTY_CAR, type CarValue } from "../components/VehicleFields";

export type Draft = { card: string; phone: PhoneValue; plate: PlateValue; car: CarValue; language: "ar" | "en" };

const EMPTY: Draft = { card: "", phone: EMPTY_PHONE, plate: EMPTY_PLATE, car: EMPTY_CAR, language: "ar" };
let draft: Draft = { ...EMPTY };

export const readDraft = (): Draft => draft;
export const saveDraft = (next: Draft) => { draft = { ...next }; };
export const clearDraft = () => { draft = { ...EMPTY }; };
