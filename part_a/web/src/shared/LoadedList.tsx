import type { ReactNode } from "react";

import type { Loaded } from "./useLoad.ts";

interface LoadedListProps<T> {
  loaded: Loaded<T[]>;
  // What to say when the list is empty.
  emptyText: string;
  children: (items: T[]) => ReactNode;
}

/** Shows a list from the API, or why there is nothing to show. */
export function LoadedList<T>({ loaded, emptyText, children }: LoadedListProps<T>) {
  const { data, error, reload } = loaded;

  return (
    <>
      <button type="button" onClick={reload}>
        Refresh
      </button>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {!data && !error && <p role="status">Loading...</p>}
      {data?.length === 0 && <p className="hint">{emptyText}</p>}
      {data && data.length > 0 && children(data)}
    </>
  );
}
