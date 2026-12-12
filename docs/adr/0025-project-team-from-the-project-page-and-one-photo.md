# ADR-0025: Project team from the project page; at least one drop-off photo; photo storage errors named

- Status: accepted by the owner on 2026-12-13, after the owner's test of 2026-12-12.
- The owner's words:
  - "I want to be able to assign or remove any member from the project page";
  - "the pics in the valet page cannot be uploaded (error message of try again) + I want minimum one pic no need
    for full 4 pics".
- Choice: "Live project page, admin + supervisor".
- Amends:
  - ADR-0011 (admins managed team membership);
  - docs/01 and R-08 (four photos before movement).

## Decision

**Team from the project page**
- The live project page (Operations → project) has a **Project team** card. It lists everyone on the project's
  team, with a role and **On shift** when one is open.
- **Who:** admins, and the supervisors on that project.
- **Who can be added:** any enabled valet or supervisor of the organisation. Admins already see every project, so
  they are never listed.
- **Who can be removed:** anyone not on shift, with **Remove from team**. Someone on shift is removed after the
  shift ends, so a car in someone's hands never loses its valet.
- **Refusals:**
  - a supervisor never removes themselves, since they would lose the project;
  - another project's supervisor gets 404, as for every out-of-scope object;
  - a closed or archived project is not changed here.
- Every change is audited (`staff.assignment`, `from_project`).
- The admin-only team list in the project settings stays.

**At least one photo**
- `REQUIRED_PHOTOS` is 1. Parking starts after the first drop-off photo, or a supervisor's photo exception, as
  before.
- The valet can keep adding photos until parking starts. The counter shows the photos taken.

**Photo storage errors are named**
- The production failure was a configuration error:
  - `MEDIA_S3_ENDPOINT_URL` still held the guide's `<account-id>` placeholder brackets;
  - the storage client refused to start, and every upload was a 500, shown as "try again".
- **Now:**
  - an upload that the storage refuses becomes `storage_unavailable`, shown as "Photos cannot be saved: the photo
    storage is not set up correctly. Tell the admin." The cause is logged;
  - `/readyz` reports `"photos": "ok"` or `"misconfigured"` without a network call. It doesn't change readiness, so a
    storage setting never takes the site down;
  - the staging guide says to remove the brackets.
- **Owner action:** in Vercel, remove the `<` `>` from `MEDIA_S3_ENDPOINT_URL`, then redeploy. Uploads stay
  BLOCKED until a real photo is seen on the ticket.
