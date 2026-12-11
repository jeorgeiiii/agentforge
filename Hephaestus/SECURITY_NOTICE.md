# Security notice: rotate these before anything else

The zip this project came from (`project-lite.zip`, 13 Nov 2026) contained real secrets. They were removed from this
copy, but anyone who has the zip still has them.

Rotate:

1. **Groq API key** (was in `.env` and `apps/web/.env.local`): revoke it in the Groq console and create a new one.
2. **Supabase database password** (was in `DATABASE_URL` in `.env`): reset it in Supabase.
3. **Clinic database password** (was in `CLINIC_READ_URL` in `.env.branc1.local`).
4. **`INTERNAL_API_TOKEN`**: generate a new long random value.
5. **`CREDENTIALS_MASTER_KEY`**: generate a new key, then re-encrypt every saved credential with it (old credentials
   cannot be read with the new key). Treat every saved integration key as exposed and rotate those too.

Also removed from this copy:

- `seed_platform.sql`: a dump of the platform database (users, sessions, API keys, encrypted credentials). With the
  leaked master key the credentials in it can be decrypted. Do not share it; delete it once you no longer need it.
- Local SQLite files, Python caches, build output.

Keep secrets only in `.env` (ignored by git) and use `.env.example` as the template.
