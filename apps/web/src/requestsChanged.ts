/** Told after any change on the Requests page, so its tab counts and the menu's count update at once instead of at
 *  their next poll. */
export const REQUESTS_CHANGED = "sallimha:requests-changed";

export function requestsChanged(): void {
  window.dispatchEvent(new Event(REQUESTS_CHANGED));
}
