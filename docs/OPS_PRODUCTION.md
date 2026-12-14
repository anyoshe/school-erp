# Production ops (P0)

## Meals
- Not a separate finance module. Add **Lunch / meals** on the fee structure.
- Continuing students: **Finance → Returning billing → Include lunch**.
- Roster: **Students → Lunch program**. Collect via **Record payments**.

## Transport
- Create routes (term fee by distance) under **Transport**.
- Assign: Transport page, Clearance (School transport + route), or Returning billing.
- End subscription without deleting history: **End** on active list.

## Returning students / arrears SOP
1. Promote in Academics.
2. When learner reports: **Finance → Returning** → select structure → optional lunch/transport → Bill.
3. Collect under **Record payments** / statements.

## Period lock
- Lock term in **Academics → Years/Terms**.
- Finance **refuses new payments** on invoices for locked terms.

## Notifications (Kenya)
Set on Deplexo (backend):
```
AFRICASTALKING_USERNAME=...
AFRICASTALKING_API_KEY=...
AFRICASTALKING_SENDER_ID=...
WHATSAPP_PROVIDER=meta|ultramsg|twilio|log
```
Cron (daily):
```
python manage.py scan_risks
python manage.py send_risk_digest --channel SMS
python manage.py send_fee_reminders
python manage.py process_library_notifications
```

## Hosting
- Netlify: set `NEXT_PUBLIC_API_URL=https://<deplexo-host>/api` (the Django API base, including `/api`).
- Deplexo: build from `backend/Dockerfile`, set `DATABASE_URL` to the intended Neon database, set `CORS_ALLOWED_ORIGINS` to the exact deployed frontend origin(s), e.g. `https://<netlify-site>.netlify.app`, and set `CLOUDINARY_URL`, secret key, and notification env above. The Dockerfile starts with `migrate --noinput && ensure_platform_seed` before Gunicorn; a failed migration or missing CBC/8-4-4 seed data prevents the app from starting.
- Curriculum options in onboarding are fetched anonymously from `/api/academics/curriculum-templates/`. Grade levels and departments are fetched from `/api/academics/public/setup-templates/?curriculum=<id>`; that endpoint repairs missing built-in setup data even when curricula already exist. Django also ensures these defaults after migrations. To proactively repair an existing database, run `python manage.py ensure_platform_seed` on Deplexo. Verify the public endpoints return non-empty data after deploying.
- School deletion is enabled for school owners by default. The owner can delete a school from **Settings → School Basic Info**, including a school marked complete, after typing its exact name and acknowledging linked-data deletion. Back up any data that must be retained first. After the fresh setup succeeds, set `ALLOW_SCHOOL_DELETION=false` on the backend and restart it; the button disappears and the API rejects deletion. An explicit `ALLOW_SCHOOL_DELETION=false` environment setting disables deletion before that.

## Phase A checklist (product honesty + stability)

### Modules
- Shell modules (`events`, `health`, `alumni`, `elearning`, `inventory`, `procurement`) are **not** in the sidebar.
- New schools get core modules only (includes library, transport, reports).
- After deploy, prune leftovers on existing tenants:
  ```bash
  python manage.py prune_shell_modules
  python manage.py prune_shell_modules --dry-run   # preview
  ```

### Meals
- No Finance → Meals product. Use fee structure / Returning billing / Students → Lunch program.

### Parent portal
- Staff manage links: **Parent Portal** (`/dashboard/modules/parent-portal`).
- Parents view child data + **Print report** / **Print fee statement**: `/dashboard/modules/parent`.

### Notifications (verify on Deplexo)
```bash
# Env
AFRICASTALKING_USERNAME=...
AFRICASTALKING_API_KEY=...
AFRICASTALKING_SENDER_ID=...

# Daily cron (example)
python manage.py scan_risks
python manage.py send_risk_digest --channel SMS
python manage.py send_fee_reminders
python manage.py process_library_notifications
```
Confirm one absence SMS and one fee reminder in LOG or live before calling notify "live".



## Phase B (term excellence)

- **Timetable:** Academics → Timetable. Seed periods, pick section, place subjects on the grid.
- **Reports CSV:** Reports → Enrollment funnel / Fee arrears / Attendance summary.
- **Transport day sheet:** Transport → Load day sheet → Print.
- **Offer SMS:** Admissions offer letter → Finalize + SMS (needs Africa’s Talking env).
- Migrate: `python manage.py migrate academics` (0007 timetable).


## Roles & module access

```bash
python manage.py migrate accounts
python manage.py seed_roles --sync-modules
```

- Users may hold **multiple roles** (e.g. TEACHER + LIBRARIAN).
- Effective modules = **union** of all role module maps + optional **extra modules**.
- Sidebar shows school modules ∩ user modules (admins/principal see all school modules).
- Manage in **Settings → Users & Roles**.
