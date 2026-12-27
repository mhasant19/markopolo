import { useEffect, useState } from "react";

import type { Api } from "../api.ts";
import { formatTime } from "../shared/format.ts";
import { useLoad } from "../shared/useLoad.ts";

const RELOAD_EVERY_MS = 30_000;

const PERIODS: Record<string, number> = {
  "Last hour": 1,
  "Last 24 hours": 24,
  "Last 7 days": 24 * 7,
};

interface Dashboard {
  messages: {
    message_count: number;
    failed_message_count: number;
    degraded_message_count: number;
    stuck_message_count: number;
    average_wait_ms: number | null;
    p95_wait_ms: number | null;
  };
  model_use: {
    // The API sends an amount of money as text, so that no digit is lost.
    total_cost_usd: string;
    step_without_cost_count: number;
    average_latency_ms: number | null;
    p95_latency_ms: number | null;
  };
  refunds: {
    pending_approval_count: number;
    oldest_pending_approval_at: string | null;
    needing_person_count: number;
  };
  average_cost_per_message_usd: string | null;
  alerts: { name: string; message: string }[];
}

type Figure = [label: string, value: string | number];

/** How the brand is doing: its alerts first, then its figures over the chosen period. */
export function DashboardPage({ api }: { api: Api }) {
  const [hours, setHours] = useState(PERIODS["Last 24 hours"]);
  const { data, error, reload } = useLoad(() =>
    api.admin<Dashboard>("GET", `dashboard?hours=${hours}`),
  );

  // The figures change while the page is open.
  useEffect(() => {
    const timer = setInterval(reload, RELOAD_EVERY_MS);

    return () => clearInterval(timer);
  }, [reload]);

  function choosePeriod(chosenHours: number) {
    setHours(chosenHours);
    reload();
  }

  return (
    <>
      <div className="search">
        <label>
          Period
          <select value={hours} onChange={(event) => choosePeriod(Number(event.target.value))}>
            {Object.entries(PERIODS).map(([name, periodHours]) => (
              <option key={name} value={periodHours}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <button type="button" onClick={reload}>
          Refresh
        </button>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {!data && !error && <p role="status">Loading...</p>}
      {data && <Figures dashboard={data} />}
    </>
  );
}

function Figures({ dashboard }: { dashboard: Dashboard }) {
  const { messages, model_use: modelUse, refunds, alerts } = dashboard;

  return (
    <>
      <section>
        <h2>Alerts</h2>
        {alerts.length === 0 ? (
          <p className="hint">Every figure is within its limit.</p>
        ) : (
          <ul className="alerts">
            {alerts.map((alert) => (
              <li key={alert.name}>{alert.message}</li>
            ))}
          </ul>
        )}
      </section>

      <div className="tiles">
        <Tile
          title="Messages"
          figures={[
            ["Received", messages.message_count],
            ["Average wait for a reply", formatSeconds(messages.average_wait_ms)],
            ["Wait of the slowest 1 in 20", formatSeconds(messages.p95_wait_ms)],
          ]}
        />
        <Tile
          title="Failures"
          figures={[
            ["Messages stopped by an error", messages.failed_message_count],
            ["Messages no model could read", messages.degraded_message_count],
            ["Messages stuck without a reply", messages.stuck_message_count],
            ["Refunds that could not be paid", refunds.needing_person_count],
          ]}
        />
        <Tile
          title="Models"
          figures={[
            ["Total cost", formatUsd(modelUse.total_cost_usd)],
            ["Average cost of a message", formatUsd(dashboard.average_cost_per_message_usd)],
            ["Steps without a known cost", modelUse.step_without_cost_count],
            ["Average time of a step", formatSeconds(modelUse.average_latency_ms)],
            ["Time of the slowest 1 in 20", formatSeconds(modelUse.p95_latency_ms)],
          ]}
        />
        <Tile
          title="Pending approvals"
          figures={[
            ["Refunds waiting", refunds.pending_approval_count],
            [
              "Oldest waiting since",
              refunds.oldest_pending_approval_at
                ? formatTime(refunds.oldest_pending_approval_at)
                : "-",
            ],
          ]}
        />
      </div>
    </>
  );
}

function Tile({ title, figures }: { title: string; figures: Figure[] }) {
  return (
    <section className="panel">
      <h2>{title}</h2>
      <dl className="figures">
        {figures.map(([label, value]) => (
          <div key={label}>
            <dt>{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}

function formatSeconds(milliseconds: number | null): string {
  return milliseconds === null ? "-" : `${(milliseconds / 1000).toFixed(1)} s`;
}

/** A message costs a fraction of a cent, so five decimals are shown. */
function formatUsd(amount: string | null): string {
  return amount === null ? "-" : `USD ${Number(amount).toFixed(5)}`;
}
