import { type ComponentType, useState } from "react";

import type { Api } from "./api.ts";
import { AuditPage } from "./audit/AuditPage.tsx";
import { PendingWorkPage } from "./conversations/PendingWorkPage.tsx";
import { DashboardPage } from "./dashboard/DashboardPage.tsx";
import { MessagesPage, type SentMessage } from "./messages/MessagesPage.tsx";
import { PoliciesPage } from "./policies/PoliciesPage.tsx";
import { ApprovalsPage } from "./refunds/ApprovalsPage.tsx";
import { UnfinishedRefundsPage } from "./refunds/UnfinishedRefundsPage.tsx";
import { BRANDS, canSendMessages, canUseAdmin, ROLE_NAMES, type Session } from "./session.ts";

const MESSAGES = "Messages";

const ADMIN_PAGES: Record<string, ComponentType<{ api: Api }>> = {
  Dashboard: DashboardPage,
  Approvals: ApprovalsPage,
  "Unfinished refunds": UnfinishedRefundsPage,
  "Open work": PendingWorkPage,
  Policies: PoliciesPage,
  Audit: AuditPage,
};

interface WorkspaceProps {
  api: Api;
  session: Session;
  onChangeTenant: (tenant: string) => void;
  onLogOut: () => void;
}

/** The pages a role may use, and the brand they are about. */
export function Workspace({ api, session, onChangeTenant, onLogOut }: WorkspaceProps) {
  const pageNames = [
    ...(canSendMessages(session.role) ? [MESSAGES] : []),
    ...(canUseAdmin(session.role) ? Object.keys(ADMIN_PAGES) : []),
  ];
  const [pageName, setPageName] = useState(pageNames[0]);
  // Kept here, so that the replies are still there after a look at another page.
  const [sentMessages, setSentMessages] = useState<SentMessage[]>([]);
  const AdminPage = ADMIN_PAGES[pageName];

  return (
    <>
      <header className="top">
        <strong>Markopolo API tester</strong>
        <span>
          {ROLE_NAMES[session.role]}
          {session.name && `: ${session.name}`}
        </span>
        {session.role === "superuser" ? (
          <label className="inline">
            Brand
            <select value={session.tenant} onChange={(event) => onChangeTenant(event.target.value)}>
              {BRANDS.map((brand) => (
                <option key={brand}>{brand}</option>
              ))}
            </select>
          </label>
        ) : (
          <span>Brand: {session.tenant}</span>
        )}
        <button type="button" onClick={onLogOut}>
          Log out
        </button>
      </header>

      {pageNames.length > 1 && (
        <nav aria-label="Pages">
          {pageNames.map((name) => (
            <button
              key={name}
              type="button"
              aria-current={name === pageName ? "page" : undefined}
              onClick={() => setPageName(name)}
            >
              {name}
            </button>
          ))}
        </nav>
      )}

      <main>
        <h1>{pageName}</h1>
        {AdminPage ? (
          // The key loads the page anew for another brand.
          <AdminPage key={`${session.tenant} ${pageName}`} api={api} />
        ) : (
          <MessagesPage
            api={api}
            tenant={session.tenant}
            sentMessages={sentMessages}
            onChange={setSentMessages}
          />
        )}
      </main>
    </>
  );
}
