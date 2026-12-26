import { type FormEvent, useState } from "react";

import type { Api } from "../api.ts";
import { formatTime, toWords } from "../shared/format.ts";
import { LoadedList } from "../shared/LoadedList.tsx";
import { RawJson } from "../shared/RawJson.tsx";
import { useLoad } from "../shared/useLoad.ts";

interface AuditEntry {
  id: string;
  occurred_at: string;
  actor_type: string;
  actor_name: string;
  decision: string;
  inputs: Record<string, unknown>;
  policy_version: number | null;
  cost_usd: string | null;
  latency_ms: number | null;
}

/** Looks up who or what decided about an order or a message, and from what. */
export function AuditPage({ api }: { api: Api }) {
  const [field, setField] = useState("order_id");
  const [value, setValue] = useState("");
  const [query, setQuery] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    setQuery(new URLSearchParams({ [field]: value.trim() }).toString());
  }

  return (
    <>
      <form onSubmit={submit} className="panel search">
        <label>
          Search by
          <select value={field} onChange={(event) => setField(event.target.value)}>
            <option value="order_id">Order number</option>
            <option value="event_id">Event ID</option>
          </select>
        </label>
        <label>
          {field === "order_id" ? "Order number" : "Event ID"}
          <input value={value} onChange={(event) => setValue(event.target.value)} required />
        </label>
        <button type="submit" className="primary">
          Search
        </button>
      </form>
      {query && <AuditEntries key={query} api={api} query={query} />}
    </>
  );
}

function AuditEntries({ api, query }: { api: Api; query: string }) {
  const entries = useLoad(() => api.admin<AuditEntry[]>("GET", `audit?${query}`));

  return (
    <LoadedList loaded={entries} emptyText="Nothing was decided about it.">
      {(items) => (
        <ol className="cards">
          {items.map((entry) => (
            <li key={entry.id} className="panel">
              <h2>{toWords(entry.decision)}</h2>
              <p>
                {entry.actor_name} ({entry.actor_type})
              </p>
              <p className="hint">
                {[
                  formatTime(entry.occurred_at),
                  entry.policy_version !== null && `policy version ${entry.policy_version}`,
                  entry.latency_ms !== null && `${entry.latency_ms} ms`,
                  entry.cost_usd !== null && `USD ${entry.cost_usd}`,
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </p>
              <RawJson title="What it was decided from" value={entry.inputs} />
            </li>
          ))}
        </ol>
      )}
    </LoadedList>
  );
}
