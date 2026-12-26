import type { Api } from "../api.ts";
import { formatBdt, formatTime, toWords } from "../shared/format.ts";
import { LoadedList } from "../shared/LoadedList.tsx";
import { useLoad } from "../shared/useLoad.ts";
import type { Refund } from "./refund.ts";

/** The refunds that are neither paid nor rejected yet. */
export function UnfinishedRefundsPage({ api }: { api: Api }) {
  const refunds = useLoad(() => api.admin<Refund[]>("GET", "refunds/unfinished"));

  return (
    <LoadedList loaded={refunds} emptyText="Every refund is paid or rejected.">
      {(items) => (
        <div className="table">
          <table>
            <thead>
              <tr>
                <th>Order</th>
                <th>Amount</th>
                <th>Status</th>
                <th>Payment attempts</th>
                <th>Next attempt</th>
                <th>Last error</th>
              </tr>
            </thead>
            <tbody>
              {items.map((refund) => (
                <tr key={refund.id}>
                  <td>{refund.order_id}</td>
                  <td>{formatBdt(refund.amount_bdt)}</td>
                  <td>{toWords(refund.status)}</td>
                  <td>{refund.attempts}</td>
                  <td>{refund.next_attempt_at ? formatTime(refund.next_attempt_at) : "-"}</td>
                  <td>{refund.last_error ?? "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </LoadedList>
  );
}
