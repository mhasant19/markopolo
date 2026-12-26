import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

import { createApi } from "./api.ts";
import type { Session } from "./session.ts";

const SESSION: Session = {
  role: "superuser",
  tenant: "aurora",
  name: "Rahim",
  adminPassword: "admin-secret",
  webhookKey: "webhook-secret",
};
const realFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = realFetch;
});

function answerWith(status: number, body: string | null) {
  const requests: { url: string; init: RequestInit }[] = [];
  globalThis.fetch = async (url, init) => {
    requests.push({ url: String(url), init: init! });
    return new Response(body, { status });
  };
  return requests;
}

test("each endpoint gets its own secret only", async () => {
  const requests = answerWith(200, "[]");
  const api = createApi(SESSION);

  await api.sendMessage({ text: "hello" });
  await api.admin("GET", "policies");

  assert.deepEqual(
    requests.map(({ url, init }) => [url, init.headers]),
    [
      ["/api/webhook", { "X-Webhook-Key": "webhook-secret", "Content-Type": "application/json" }],
      [
        "/api/admin/aurora/policies",
        { Authorization: `Basic ${Buffer.from("Rahim:admin-secret").toString("base64")}` },
      ],
    ],
  );
});

test("a failure is told in the words of the API", async () => {
  const api = createApi(SESSION);

  answerWith(409, '{"error":"conflict","message":"This refund was already decided"}');
  await assert.rejects(api.admin("POST", "refunds/1/approve"), /already decided/);

  answerWith(500, '{"error":"internal_error"}');
  await assert.rejects(api.admin("GET", "policies"), /internal_error/);

  // What the proxy sends when the API is not running.
  answerWith(500, "");
  await assert.rejects(api.admin("GET", "policies"), /did not answer/);
});

test("an answer without a body is no error", async () => {
  answerWith(204, null);

  assert.equal(await createApi(SESSION).admin("POST", "refunds/1/approve"), undefined);
});
