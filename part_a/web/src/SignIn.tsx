import { type FormEvent, useState } from "react";

import {
  BRANDS,
  canSendMessages,
  canUseAdmin,
  type Role,
  ROLE_NAMES,
  type Session,
} from "./session.ts";

interface SignInProps {
  // Fills in everything but the secrets when the person has to log in again.
  previous: Session | null;
  onSignIn: (session: Session) => void;
}

/** Collects the secrets of a role. They are not checked here: the first request does that. */
export function SignIn({ previous, onSignIn }: SignInProps) {
  const [role, setRole] = useState<Role>(previous?.role ?? "user");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const read = (field: string) => String(form.get(field) ?? "");

    onSignIn({
      role,
      tenant: read("tenant"),
      name: read("name").trim(),
      adminPassword: read("adminPassword"),
      webhookKey: read("webhookKey"),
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

        {/* The API reads the name and the secrets as plain ASCII, and a colon ends the name. */}
        {canUseAdmin(role) && (
          <>
            <label>
              Your name
              <input
                name="name"
                defaultValue={previous?.name}
                required
                pattern="[ -9;-~]+"
                title="English letters, without a colon"
                autoComplete="off"
              />
            </label>
            <SecretInput label="Admin password" name="adminPassword" />
          </>
        )}

        {canSendMessages(role) && <SecretInput label="Webhook key" name="webhookKey" />}

        <button type="submit" className="primary">
          Log in
        </button>
        <p className="hint">
          The secrets are in <code>part_a/api/.env</code>. They stay in the memory of this page and
          are gone when you reload it.
        </p>
      </form>
    </main>
  );
}

function SecretInput({ label, name }: { label: string; name: string }) {
  return (
    <label>
      {label}
      <input
        type="password"
        name={name}
        required
        pattern="[ -~]+"
        title="English letters, digits and signs"
        // Asks the browser not to offer to save it.
        autoComplete="new-password"
      />
    </label>
  );
}
