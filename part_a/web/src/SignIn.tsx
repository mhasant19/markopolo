import { type FormEvent, useState } from "react";

import { BRANDS, type Role, ROLE_NAMES, type Session } from "./session.ts";

interface SignInProps {
  // Fills in the form when the person logs in again.
  previous: Session | null;
  onSignIn: (session: Session) => void;
}

/** Asks who is using the app. */
export function SignIn({ previous, onSignIn }: SignInProps) {
  const [role, setRole] = useState<Role>(previous?.role ?? "user");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);

    onSignIn({
      role,
      tenant: String(form.get("tenant")),
      name: "",
      adminPassword: "",
      webhookKey: "",
    });
  }

  return (
    <main className="sign-in">
      <h1>Markopolo API tester</h1>

      <form onSubmit={submit} className="panel stack">
        <fieldset className="roles">
          <legend>Log in as</legend>
          {(Object.keys(ROLE_NAMES) as Role[]).map((option) => (
            <label key={option} className="inline">
              <input
                type="radio"
                name="role"
                checked={role === option}
                onChange={() => setRole(option)}
              />
              {ROLE_NAMES[option]}
            </label>
          ))}
        </fieldset>

        <label>
          Brand
          <select name="tenant" defaultValue={previous?.tenant}>
            {BRANDS.map((brand) => (
              <option key={brand}>{brand}</option>
            ))}
          </select>
        </label>

        <button type="submit" className="primary">
          Log in
        </button>
      </form>
    </main>
  );
}
