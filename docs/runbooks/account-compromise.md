# Account compromise

**Owner:** on-call technical — _to be named_; admin.

## Any staff account (valet, supervisor, admin)
1. **Team** page: **Deactivate** the account with the reason. All its sessions end immediately (the session
   epoch changes), and it can no longer sign in.
2. If the person still holds custody of a car or key, the system raises a custody alert: resolve it with
   [stuck-accepted-task.md](stuck-accepted-task.md) steps.
3. When it is safe, an admin clicks **Reactivate**, then **Change password**, and gives the new password to the
   person in person, never by message. Every other session of theirs ends. This applies to admins too (ADR-0018).
   If no admin can sign in, use `manage.py changepassword` ([admin-access.md](admin-access.md)).
4. Review the audit log for that account's actions in the affected window *(provider log access)*.

## Lost or stolen valet phone
- The app on that phone is signed in. Deactivate the person at once (all sessions end), mark their device as not
  working on the Team page so a supervisor can record their actions, and resolve any custody they hold. Reactivate
  and set a new password when they have a phone again.

## Login abuse
- Repeated failures are throttled per account and network without locking the real user out. There is no second
  factor (ADR-0018): if a password may be known to someone else, change it from **Team**.
