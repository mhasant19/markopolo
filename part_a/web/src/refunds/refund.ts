/** A refund as the API returns it. */
export interface Refund {
  id: string;
  order_id: string;
  amount_bdt: number;
  reason: string;
  status: string;
  attempts: number;
  next_attempt_at: string | null;
  last_error: string | null;
  created_at: string;
}
