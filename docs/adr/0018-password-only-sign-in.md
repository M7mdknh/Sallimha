# ADR-0018: Password-only sign-in, passwords set by an admin (controlled team)

- Status: accepted by the owner on 2026-12-11. The owner's words: "remove this step at all … remove the whole
  processes of first sign in, because it is complicating the sign in for no benefit as it will be used in a
  controlled team. For other valets, I will add their phone numbers and give them passwords which I only can change
  it for them later on."
- Supersedes:
  - ADR-0011 (onboarding with one-time setup codes; people choose their own password);
  - ADR-0012 (no admin credential from the app; the controlled two-person `admin_access` procedure);
  - the TOTP second factor for admins (ADR-0001 Auth, Security Guidance findings on c5e863d).

## Context
On the first real deployment, the owner had to:
1. run `admin_access` from a terminal;
2. turn a setup code into a password;
3. enrol an authenticator app;
4. type a 6-digit code.

Codes were refused, and the second factor could lock after five wrong codes. The team is small and controlled, so the
owner judged that these steps cost more than they protect.

## Decision
- **Sign-in:** mobile number (or username) and password, for every role. There is no second factor and no
  first-sign-in step. Login throttling, per-network limits and the audit of sign-ins are unchanged.
- **Adding a person:** an admin adds them on the Team page with a password and gives it to them in person.
  - Valets need 8 or more characters; supervisors and admins need 12 or more. Common passwords are refused.
  - Passwords never appear in the audit trail, logs or stored command replies. The set-password request is
    deliberately not replay-stored.
- **Changing a password:** only admins can, for anyone in their organisation, themselves and other admins included.
  - A new password ends every session of that person. An admin changing their own password stays signed in on that
    device.
  - Valets and supervisors cannot change passwords.
- **Recovery and the first admin:** `manage.py bootstrap_site` creates the first admin without a usable password.
  Django's own `manage.py changepassword <mobile>` then sets it, in an interactive terminal. The same command recovers
  a locked-out admin.
- **Removed:**
  - the setup-code endpoints and screens;
  - the authenticator enrolment;
  - the `admin_access` and `demo_totp` commands;
  - the admin-access records on the Team page;
  - the `pyotp` dependency.

  The database columns for the old second factor and the setup-code table stay unused, so no data is destroyed. They
  can be dropped by a later migration.

## Consequences (accepted by the owner)
- **A stolen admin password is enough** to open an admin account. Before, the authenticator code was also needed.
- **Any admin can sign in as any other person** by setting their password. With one or two admins, one person can act
  as two. This affects checks that need two different people, such as the outage handover's second verifier. The
  audit trail still records every password change, with who did it.
- **People do not choose their own passwords,** so the admin knows them. Valets cannot change theirs.
- **Mitigations that remain:**
  - login throttling and lockout per network;
  - HTTPS only;
  - sessions end on a password or role change;
  - deactivation stops sign-in at once;
  - an audit record for every password change.
- **To reverse this,** restore ADR-0011/0012 from git history. The data model still has the fields.
