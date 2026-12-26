import { BRANDS, ROLE_NAMES, type Session } from "./session.ts";

interface WorkspaceProps {
  session: Session;
  onChangeTenant: (tenant: string) => void;
  onLogOut: () => void;
}

/** Shows who is logged in, and the brand they work with. */
export function Workspace({ session, onChangeTenant, onLogOut }: WorkspaceProps) {
  return (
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
  );
}
