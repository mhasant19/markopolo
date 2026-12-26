import { useState } from "react";

import { ROLE_NAMES, type Session } from "./session.ts";
import { SignIn } from "./SignIn.tsx";

export function App() {
  const [session, setSession] = useState<Session | null>(null);

  if (!session) {
    return <SignIn previous={null} onSignIn={setSession} />;
  }

  return <p>{ROLE_NAMES[session.role]}</p>;
}
