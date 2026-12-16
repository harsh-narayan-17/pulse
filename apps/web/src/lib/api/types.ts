/** Shapes returned by the Pulse API. Keep in sync with apps/api schemas. */

export interface User {
  id: string;
  name: string;
  email: string;
  timezone: string;
  email_verified: boolean;
  created_at: string;
}
