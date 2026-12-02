"use client";

import { useEffect, useState } from "react";

/**
 * True once `loading` has stayed true for longer than `delayMs`.
 *
 * Render's free tier sleeps after 15 min idle, so the API's first request
 * can take ~1 min to respond rather than erroring -- a page using this can
 * show "Waking up the server..." instead of a bare "Loading..." once that's
 * clearly what's happening, rather than guessing from an error state.
 */
export function useSlowLoading(loading: boolean, delayMs = 3000): boolean {
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    if (!loading) {
      setSlow(false);
      return;
    }
    const timer = setTimeout(() => setSlow(true), delayMs);
    return () => clearTimeout(timer);
  }, [loading, delayMs]);

  return slow;
}
