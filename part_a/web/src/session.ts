/** Who is using the app. There are no accounts: a role only decides which secrets are asked for. */

export type Role = "user" | "brand_admin" | "superuser";

export const ROLE_NAMES: Record<Role, string> = {
  user: "User",
  brand_admin: "Brand admin",
  superuser: "Superuser",
};

// The API has no endpoint that lists the brands.
export const BRANDS = ["aurora", "bytekart", "greenleaf"];

/** Lives in memory only, so a reload of the page forgets the secrets. */
export interface Session {
  role: Role;
  tenant: string;
  // Written to the audit as the person who decided. Empty for a user.
  name: string;
  // Empty when the role does not use it.
  adminPassword: string;
  webhookKey: string;
}

export function canSendMessages(role: Role): boolean {
  return role !== "brand_admin";
}

export function canUseAdmin(role: Role): boolean {
  return role !== "user";
}
