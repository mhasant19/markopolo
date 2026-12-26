import type { Api } from "../api.ts";
import { formatTime } from "../shared/format.ts";
import { LoadedList } from "../shared/LoadedList.tsx";
import { useLoad } from "../shared/useLoad.ts";

interface Policy {
  version: number;
  effective_from: string;
  body: string;
  created_by: string;
}

/** Every version of the brand's policy. */
export function PoliciesPage({ api }: { api: Api }) {
  const policies = useLoad(() => api.admin<Policy[]>("GET", "policies"));

  return (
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
  );
}
