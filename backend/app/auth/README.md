# Authentication

This module handles university email verification, sign-up, login, session refresh/logout, and password reset. Email delivery uses the adjacent `email` module's SMTP or console implementation.

[Backend documentation](../../README.md)

## API

The base path is `/api/v1/auth`. These endpoints use email addresses, passwords, verification codes, or refresh tokens in the request body rather than Bearer authentication.

| Method | Path | Main inputs | Result |
|---|---|---|---|
| `POST` | `/email/send-code` | `email` | Send a verification code, `202` |
| `POST` | `/email/verify` | `email`, `code` | Verify the email address |
| `POST` | `/signup` | `email`, `nickname`, `password` | Create an account and issue tokens, `201` |
| `POST` | `/login` | `email`, `password` | Log in and issue tokens |
| `POST` | `/refresh` | `refresh_token` | Issue a new access token |
| `POST` | `/logout` | `refresh_token` | Revoke the login session |
| `POST` | `/password-reset/send-code` | `email` | Request a reset code, `202` |
| `POST` | `/password-reset/verify` | `email`, `code` | Issue a `reset_token` |
| `POST` | `/password-reset/complete` | `email`, `reset_token`, `password`, `password_confirmation` | Reset the password |

The same email address must be verified before sign-up. Allowed domains default to `skku.edu` and `g.skku.edu`, configured by `ALLOWED_EMAIL_DOMAIN`. Verification codes contain 6 digits. Code expiry and resend intervals are configurable, with defaults of 5 minutes and 60 seconds.

Login and sign-up responses include `access_token`, `refresh_token`, `token_type`, and `user`. Refresh returns only a new access token. Default lifetimes are 30 minutes for access tokens and 14 days for refresh tokens. Password-reset code requests do not reveal whether the account exists.

## Structure

- [router.py](./router.py): HTTP routes and response status codes.
- [schemas.py](./schemas.py): Request and response contracts.
- [service.py](./service.py): Code verification, sign-up, login, sessions, and password reset.
- [repository.py](./repository.py): Authentication queries and persistence.
- [Email service](../email/service.py): `EMAIL_DELIVERY_MODE=console` prints codes in local logs; `smtp` sends them using `SMTP_*` settings.

[Backend setup](../../README.md#configuration-and-execution) covers configuration and execution. [Account APIs](../users/README.md) cover account management after login.
