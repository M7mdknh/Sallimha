import { useCallback, useEffect, useRef, useState } from "react";

const STALE_AFTER_MS = 10_000;

/** Polls a read endpoint. `stale` is true after a failed poll, or when no answer has arrived for two intervals (at
 *  least 10 s): a slow page's next answer being on its way is not a lost connection (B07-01).
 *
 *  Answers are applied in the order the requests were made: an answer to an older request, or to the previous
 *  `deps` (another operation), never overwrites a newer one (B07-02). A tick is skipped while the previous tick is
 *  still waiting, so a slow server does not get a growing pile of requests; `refresh()` after a command always asks. */
export function usePoll<T>(fetcher: () => Promise<T>, intervalMs: number, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [lastSuccess, setLastSuccess] = useState<number | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;
  const issued = useRef(0); // number of the latest request made
  const shown = useRef(0); // number of the request whose answer is shown
  const generation = useRef(0); // bumped when deps change: answers for the old deps are dropped
  const tickWaiting = useRef(false);

  const refresh = useCallback(async () => {
    const mine = ++issued.current;
    const gen = generation.current;
    try {
      const value = await fetcherRef.current();
      if (gen !== generation.current || mine < shown.current) return;
      shown.current = mine;
      setData(value);
      setError(null);
      setLastSuccess(Date.now());
    } catch (err) {
      if (gen !== generation.current || mine < shown.current) return;
      setError(err);
    }
  }, []);

  useEffect(() => {
    generation.current += 1;
    shown.current = issued.current;
    tickWaiting.current = false;
    setData(null);
    setError(null);
    setLastSuccess(null);
    void refresh();
    const timer = window.setInterval(() => {
      setNow(Date.now());
      if (tickWaiting.current) return;
      tickWaiting.current = true;
      void refresh().finally(() => { tickWaiting.current = false; });
    }, intervalMs);
    return () => window.clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  const staleAfter = Math.max(STALE_AFTER_MS, intervalMs * 2);
  const stale = data !== null && (error !== null || (lastSuccess !== null && now - lastSuccess > staleAfter));
  return { data, error, stale, lastSuccess, refresh };
}
