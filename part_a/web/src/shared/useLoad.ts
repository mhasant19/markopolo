import { useCallback, useEffect, useState } from "react";

import { describeError } from "../api.ts";

export interface Loaded<T> {
  // Undefined until the first answer. An older answer stays while a new one is loaded.
  data?: T;
  error?: string;
  reload: () => void;
}

/** Load data when the page opens, and again after `reload`. */
export function useLoad<T>(load: () => Promise<T>): Loaded<T> {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{ data?: T; error?: string }>({});

  // `load` is left out: it is a new function at every render, and would load without end.
  useEffect(() => {
    let isCurrent = true;

    load().then(
      (data) => isCurrent && setResult({ data }),
      (error) => isCurrent && setResult(({ data }) => ({ data, error: describeError(error) })),
    );

    return () => {
      isCurrent = false;
    };
  }, [attempt]);

  return { ...result, reload: useCallback(() => setAttempt((count) => count + 1), []) };
}
