# Admin access: first admin, forgotten password, compromise

Sign-in is a mobile number and a password for every role, with no second factor ([ADR-0018](../adr/0018-password-only-sign-in.md)).

## Valets, supervisors and other admins
An admin goes to **Team** → the person → **Change password**, types a new password and gives it to the person in
person.
- Valets need 8 or more characters; supervisors and admins need 12 or more.
- Every session of that person ends at once.
- The audit trail records who changed it, never the password itself.

## The first admin, or an admin nobody can sign in for
This runs on a computer with the repository and the deployment's settings, in an interactive terminal. On Vercel, see
[staging/vercel-cloudflare.md](../staging/vercel-cloudflare.md) for loading the settings into one terminal.

```bash
cd services/api
uv run python manage.py changepassword +9665XXXXXXXX
```

Django asks for the new password twice and never shows it. On a container host, run `python manage.py
changepassword …` in the container instead. Then close the terminal.

## Suspected compromise
1. Another admin deactivates the account at once (**Team** → **Deactivate**). This ends its sessions, and the account
   cannot sign in.
2. Follow [account-compromise.md](account-compromise.md).
3. Reactivate the account, then set a new password.
