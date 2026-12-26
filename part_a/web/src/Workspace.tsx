import { useState } from "react";

import type { Api } from "./api.ts";
import { MessagesPage, type SentMessage } from "./messages/MessagesPage.tsx";
import { BRANDS, canSendMessages, ROLE_NAMES, type Session } from "./session.ts";

interface WorkspaceProps {
  api: Api;
  session: Session;
  onChangeTenant: (tenant: string) => void;
  onLogOut: () => void;
}

/** The pages a role may use, and the brand they are about. */
export function Workspace({ api, session, onChangeTenant, onLogOut }: WorkspaceProps) {
  const [sentMessages, setSentMessages] = useState<SentMessage[]>([]);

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

      {canSendMessages(session.role) && (
        <main>
          <h1>Messages</h1>
          <MessagesPage
            api={api}
            tenant={session.tenant}
            sentMessages={sentMessages}
            onChange={setSentMessages}
          />
        </main>
      )}
    </>
  );
}
