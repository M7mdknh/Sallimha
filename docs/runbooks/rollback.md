# Release rollback

**Owner:** on-call technical — _to be named_.

## Steps *(provider)*
1. Redeploy the previous release (web and worker together; they share the same code version).
2. Keep the database as it is: migrations are additive, so the previous release works with the newer schema.
   Do not reverse migrations during an event.
3. Check `/readyz`, the worker heartbeat in the live view and the opening check.
4. Review **Settings → Advanced → Message delivery** for messages that failed during the bad release.

## When not to roll back
- If the new release included a data migration that the previous code cannot read, fix forward instead (no
  template enforces a "safe to roll back" statement on pull requests yet: check the migrations in the release).
- Once valets hold a registration and a job together, a release before `ops 0012_valet_job_and_registration` cannot
  run on this schema and the migration cannot be reversed: roll back by restoring a backup (PRODUCTION_SETUP §9.4).
  Never `--fake` a migration.
