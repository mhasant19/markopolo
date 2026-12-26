import { type FormEvent, useState } from "react";

import { type Api, describeError } from "../api.ts";
import { formatTime } from "../shared/format.ts";
import { LoadedList } from "../shared/LoadedList.tsx";
import { useLoad } from "../shared/useLoad.ts";

interface Policy {
  version: number;
  effective_from: string;
  body: string;
  created_by: string;
}

/** Every version of the brand's policy, and a form that adds one. */
export function PoliciesPage({ api }: { api: Api }) {
  const policies = useLoad(() => api.admin<Policy[]>("GET", "policies"));

  return (
    <>
      <AddPolicyForm api={api} onAdded={policies.reload} />
      <LoadedList loaded={policies} emptyText="This brand has no policy yet.">
        {(items) => (
          <ul className="cards">
            {items.map((policy) => (
              <li key={policy.version} className="panel">
                <h2>Version {policy.version}</h2>
                <p className="hint">
                  Applies from {formatTime(policy.effective_from)} · added by {policy.created_by}
                </p>
                <pre>{policy.body}</pre>
              </li>
            ))}
          </ul>
        )}
      </LoadedList>
    </>
  );
}

function AddPolicyForm({ api, onAdded }: { api: Api; onAdded: () => void }) {
  const [effectiveFrom, setEffectiveFrom] = useState("");
  const [body, setBody] = useState("");
  const [isSaving, setIsSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setIsSaving(true);
    setError(null);

    try {
      await api.admin("POST", "policies", {
        // The field holds the local time of this computer. The API wants a time zone.
        effective_from: new Date(effectiveFrom).toISOString(),
        body,
      });
      setEffectiveFrom("");
      setBody("");
      onAdded();
    } catch (reason) {
      setError(describeError(reason));
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <details className="panel">
      <summary>Add a version</summary>
      <form onSubmit={submit} className="stack">
        <label>
          Applies from
          <input
            type="datetime-local"
            value={effectiveFrom}
            onChange={(event) => setEffectiveFrom(event.target.value)}
            required
          />
        </label>
        <label>
          Whole policy, in markdown
          <textarea
            value={body}
            onChange={(event) => setBody(event.target.value)}
            rows={8}
            required
          />
        </label>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
        <button type="submit" className="primary" disabled={isSaving}>
          Add version
        </button>
        <p className="hint">A version cannot be changed or removed here.</p>
      </form>
    </details>
  );
}
