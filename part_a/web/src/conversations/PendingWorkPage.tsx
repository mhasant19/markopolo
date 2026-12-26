import type { Api } from "../api.ts";
import { formatTime } from "../shared/format.ts";
import { LoadedList } from "../shared/LoadedList.tsx";
import { useLoad } from "../shared/useLoad.ts";

interface PendingWork {
  unfinished_events: { event_id: string; phone: string; text: string; received_at: string }[];
  open_handovers: {
    id: string;
    event_id: string;
    phone: string;
    order_id: string | null;
    reason: string;
    created_at: string;
  }[];
}

interface WorkItem {
  id: string;
  kind: string;
  eventId: string;
  phone: string;
  orderId: string | null;
  details: string;
  since: string;
}

/** Put the messages without a reply and the handovers into one list, the oldest first. */
function listWork({ unfinished_events, open_handovers }: PendingWork): WorkItem[] {
  return [
    ...unfinished_events.map((event) => ({
      id: event.event_id,
      kind: "No reply yet",
      eventId: event.event_id,
      phone: event.phone,
      orderId: null,
      details: event.text,
      since: event.received_at,
    })),
    ...open_handovers.map((handover) => ({
      id: handover.id,
      kind: "Needs a person",
      eventId: handover.event_id,
      phone: handover.phone,
      orderId: handover.order_id,
      details: handover.reason,
      since: handover.created_at,
    })),
  ].sort((first, second) => Date.parse(first.since) - Date.parse(second.since));
}

/** The messages without a reply, and what the support team has to look at. */
export function PendingWorkPage({ api }: { api: Api }) {
  const work = useLoad(async () =>
    listWork(await api.admin<PendingWork>("GET", "conversations/pending")),
  );

  return (
    <LoadedList loaded={work} emptyText="Every message has a reply, and nobody waits for a person.">
      {(items) => (
        <div className="table">
          <table>
            <thead>
              <tr>
                <th>What</th>
                <th>Since</th>
                <th>Phone</th>
                <th>Order</th>
                <th>Details</th>
                <th>Event</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id}>
                  <td>{item.kind}</td>
                  <td>{formatTime(item.since)}</td>
                  <td>{item.phone}</td>
                  <td>{item.orderId ?? "-"}</td>
                  <td>{item.details}</td>
                  <td>{item.eventId}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </LoadedList>
  );
}
