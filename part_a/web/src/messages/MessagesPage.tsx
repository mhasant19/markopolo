import { type Dispatch, type FormEvent, type SetStateAction, useState } from "react";

import { type Api, describeError } from "../api.ts";
import { toWords } from "../shared/format.ts";
import { RawJson } from "../shared/RawJson.tsx";

interface CustomerMessage {
  event_id: string;
  tenant: string;
  from: string;
  seq: number;
  sent_at: string;
  text: string;
}

interface WebhookReply {
  reply: string;
  action: { type: string; outcome: string; order_id: string | null } | null;
  handover: boolean;
  duplicate: boolean;
  degraded: boolean;
}

export interface SentMessage {
  id: number;
  message: CustomerMessage;
  // Neither is set while the answer is awaited.
  reply?: WebhookReply;
  error?: string;
}

interface MessagesPageProps {
  api: Api;
  tenant: string;
  sentMessages: SentMessage[];
  onChange: Dispatch<SetStateAction<SentMessage[]>>;
}

let lastSeq = 0;

/** Seconds since 1970, so that a message counts as newer than any sent before, by anyone. */
function takeNextSeq(): number {
  lastSeq = Math.max(lastSeq + 1, Math.floor(Date.now() / 1000));

  return lastSeq;
}

/** Plays a customer who writes to a brand. */
export function MessagesPage({ api, tenant, sentMessages, onChange }: MessagesPageProps) {
  const [phone, setPhone] = useState("");
  const [text, setText] = useState("");

  async function send(message: CustomerMessage) {
    const id = Math.random();
    onChange((earlier) => [{ id, message }, ...earlier]);

    let result: Partial<SentMessage>;

    try {
      result = { reply: await api.sendMessage<WebhookReply>(message) };
    } catch (error) {
      result = { error: describeError(error) };
    }

    onChange((all) => all.map((sent) => (sent.id === id ? { ...sent, ...result } : sent)));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const seq = takeNextSeq();
    send({
      event_id: `web-${Date.now()}-${seq}`,
      tenant,
      from: phone,
      seq,
      sent_at: new Date().toISOString(),
      text,
    });
    setText("");
  }

  return (
    <>
      <form onSubmit={submit} className="panel stack">
        <label>
          Customer's phone number
          <input
            type="tel"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            placeholder="+8801711000003"
            required
          />
        </label>
        <label>
          Message
          <textarea
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder="ORD-2001 er status ki?"
            rows={3}
            maxLength={4000}
            required
          />
        </label>
        <button type="submit" className="primary">
          Send
        </button>
        <p className="hint">
          Every new message calls the language models, which costs a little. A customer only sees
          orders under their own number.
        </p>
      </form>

      {/* Reads each answer out when it arrives. */}
      <ul className="cards" aria-live="polite">
        {sentMessages.map((sent) => (
          <li key={sent.id} className="panel">
            <p className="hint">
              {sent.message.from} to {sent.message.tenant}
            </p>
            <blockquote>{sent.message.text}</blockquote>
            <Answer sent={sent} />
            {(sent.reply || sent.error) && (
              <button type="button" onClick={() => send(sent.message)}>
                Send the same message again
              </button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}

function Answer({ sent: { reply, error } }: { sent: SentMessage }) {
  if (error) {
    return <p className="error">{error}</p>;
  }

  if (!reply) {
    return <p className="hint">Waiting for the reply...</p>;
  }

  const facts = [
    reply.action && `${toWords(reply.action.type)}: ${toWords(reply.action.outcome)}`,
    reply.action?.order_id,
    reply.handover && "a person takes over",
    reply.duplicate && "answered before, nothing was done again",
    reply.degraded && "read without a language model",
  ].filter(Boolean);

  return (
    <>
      <p className="reply">{reply.reply}</p>
      {facts.length > 0 && <p className="hint">{facts.join(" · ")}</p>}
      <RawJson title="Whole answer" value={reply} />
    </>
  );
}
