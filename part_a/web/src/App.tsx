import { useMemo, useState } from "react";

import { createApi } from "./api.ts";
import { SecretRejectedDialog } from "./SecretRejectedDialog.tsx";
import type { Session } from "./session.ts";
import { SignIn } from "./SignIn.tsx";
import { Workspace } from "./Workspace.tsx";

export function App() {
  const [session, setSession] = useState<Session | null>(null);
  const [previousSession, setPreviousSession] = useState<Session | null>(null);
  const [rejection, setRejection] = useState<{ session: Session; message: string } | null>(null);

  const api = useMemo(
    () => session && createApi(session, (message) => setRejection({ session, message })),
    [session],
  );

  function logOut() {
    // The secrets are dropped. The rest saves typing at the next log in.
    setPreviousSession(session && { ...session, adminPassword: "", webhookKey: "" });
    setSession(null);
    setRejection(null);
  }

  if (!session || !api) {
    return <SignIn previous={previousSession} onSignIn={setSession} />;
  }

  return (
    <>
      <Workspace
        api={api}
        session={session}
        onChangeTenant={(tenant) => setSession({ ...session, tenant })}
        onLogOut={logOut}
      />

      {/* A late answer to an earlier session says nothing about the secrets of this one. */}
      {rejection?.session === session && (
        <SecretRejectedDialog
          message={rejection.message}
          onLogIn={logOut}
          onDismiss={() => setRejection(null)}
        />
      )}
    </>
  );
}
