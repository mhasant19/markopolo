import { useState } from "react";

import { type Api, describeError } from "../api.ts";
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
  // Null for a message without a reply, which nobody can close.
  handoverId: string | null;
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
      handoverId: null,
      kind: "No reply yet",
      eventId: event.event_id,
      phone: event.phone,
      orderId: null,
      details: event.text,
      since: event.received_at,
    })),
    ...open_handovers.map((handover) => ({
      id: handover.id,
      handoverId: handover.id,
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
  const [closingId, setClosingId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  async function close(handoverId: string, phone: string) {
    // A closed handover cannot be opened again.
    if (!confirm(`Really close the handover of ${phone}?`)) {
      return;
    }

    setClosingId(handoverId);
    setError(null);

    try {
      await api.admin("POST", `conversations/handovers/${handoverId}/close`);
    } catch (reason) {
      setError(describeError(reason));
    }

    setClosingId(null);
    // Also after an error: someone else may have closed it first.
    work.reload();
  }

  return (
    <>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <LoadedList
        loaded={work}
        emptyText="Every message has a reply, and nobody waits for a person."
      >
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
                  <th>Action</th>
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
                    <td>
                      {item.handoverId && (
                        <button
                          type="button"
                          disabled={closingId !== null}
                          onClick={() => close(item.handoverId as string, item.phone)}
                        >
                          Close
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </LoadedList>
    </>
  );
}
