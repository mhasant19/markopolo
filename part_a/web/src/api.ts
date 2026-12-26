/** Sends requests to the API with the secrets of the session. */

import type { Session } from "./session.ts";

const NO_ANSWER = "The API did not answer. Check that it is running.";

export interface Api {
  sendMessage<T>(message: unknown): Promise<T>;
  /** Call `/admin/{brand}/{path}`. */
  admin<T>(method: "GET" | "POST", path: string, body?: unknown): Promise<T>;
}

/** `onSecretRejected` is told the API's own words whenever it refuses a secret. */
export function createApi(session: Session, onSecretRejected: (message: string) => void): Api {
  async function request<T>(
    method: string,
    path: string,
    headers: Record<string, string>,
    body?: unknown,
  ): Promise<T> {
    let response: Response;

    try {
      response = await fetch(`/api${path}`, {
        method,
        headers: body === undefined ? headers : { ...headers, "Content-Type": "application/json" },
        body: body === undefined ? undefined : JSON.stringify(body),
        // Otherwise the browser opens its own password window when the API refuses a secret.
        credentials: "omit",
      });
    } catch {
      throw new Error(NO_ANSWER);
    }

    const text = await response.text();

    if (response.ok) {
      return (text ? JSON.parse(text) : undefined) as T;
    }

    const message = readErrorMessage(text);

    if (response.status === 401) {
      onSecretRejected(message);
    }

    throw new Error(message);
  }

  return {
    sendMessage: (message) =>
      request("POST", "/webhook", { "X-Webhook-Key": session.webhookKey }, message),
    admin: (method, path, body) =>
      request(
        method,
        `/admin/${session.tenant}/${path}`,
        { Authorization: `Basic ${btoa(`${session.name}:${session.adminPassword}`)}` },
        body,
      ),
  };
}

export function describeError(error: unknown): string {
  return error instanceof Error ? error.message : String(error);
}

function readErrorMessage(text: string): string {
  try {
    const { error, message } = JSON.parse(text);

    // An unexpected error has a code only.
    return message ?? `The API failed with "${error}". Its log says why.`;
  } catch {
    // The proxy answers with a text of its own when it cannot reach the API.
    return NO_ANSWER;
  }
}
