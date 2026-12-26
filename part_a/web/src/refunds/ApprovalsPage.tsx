import type { Api } from "../api.ts";
import { formatBdt, formatTime, toWords } from "../shared/format.ts";
import { LoadedList } from "../shared/LoadedList.tsx";
import { RawJson } from "../shared/RawJson.tsx";
import { useLoad } from "../shared/useLoad.ts";
import type { Refund } from "./refund.ts";

interface PendingApproval {
  refund: Refund;
  order: Record<string, unknown>;
  judges: { model: string; verdict: string | null; quote: string | null }[];
  customer_message: string | null;
}

/** The refunds that wait for a person, with what that person needs to decide. */
export function ApprovalsPage({ api }: { api: Api }) {
  const approvals = useLoad(() => api.admin<PendingApproval[]>("GET", "refunds/approvals"));

  return (
    <LoadedList loaded={approvals} emptyText="No refund waits for approval.">
      {(items) => (
        <ul className="cards">
          {items.map(({ refund, order, judges, customer_message }) => (
            <li key={refund.id} className="panel">
              <h2>
                {refund.order_id}: {formatBdt(refund.amount_bdt)}
              </h2>
              <p className="hint">
                {toWords(refund.reason)} · asked {formatTime(refund.created_at)}
              </p>
              {customer_message && <blockquote>{customer_message}</blockquote>}
              <ul>
                {judges.map((judge) => (
                  <li key={judge.model}>
                    {judge.model}: <strong>{toWords(judge.verdict ?? "no answer")}</strong>
                    {judge.quote && ` (“${judge.quote}”)`}
                  </li>
                ))}
              </ul>
              <RawJson title="Order when the refund was asked for" value={order} />
            </li>
          ))}
        </ul>
      )}
    </LoadedList>
  );
}
