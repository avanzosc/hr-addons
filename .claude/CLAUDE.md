# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in
this repository.

## What this repository is

AvanzOSC's HR addons for Odoo 18.0. Each top-level directory with a `__manifest__.py` is
an independent addon; Odoo itself and most dependencies live outside this repository.

Manifests use `version` `18.0.x.y.z`, normally `license` AGPL-3 and `author` "AvanzOSC".
The `README.rst` at the addon root is written by hand (no addon has OCA-style `readme/`
fragments, so the `oca-gen-addon-readme` hook does not generate it): edit it directly
when the addon's behaviour changes. Python files start with
`# Copyright <year> <Name> - AvanzOSC` and the AGPL-3 license line.

## External dependencies

- OCA: `hr_attendance_reason` (hr-attendance), `hr_timesheet_begin_end` (timesheet),
  `hr_personal_equipment_request` (hr).
- avanzosc/odoo-addons: `custom_descarga` (defines `saca` and `saca.line`),
  `machine_manager`, `stock_picking_cancel`.
- `hr_employee_to_attendance` also needs `hr_employee_sees_himself`, which is not in
  this repository.

## Architecture

Most addons are small `_inherit` or view extensions. Two groups have logic spread over
several files.

### Attendance/absence report

`hr_attendance_leave_report` maintains `hr.attendance.leave`, a stored table with one
row per employee and day that compares scheduled hours with worked, remunerated and
non-remunerated hours. It is not a SQL view: rows are recalculated by overrides in the
source models.

1. `create`/`write`/`unlink` on `hr.attendance`, `hr.leave`, `resource.calendar.leaves`
   and `hr.contract` collect the affected days as
   `[{"employee": ..., "work_date": [...]}]` using `_catch_employees_dates_to_treat`
   (`_common.py`). `write` collects them before and after `super()` so that the old days
   are recalculated too.
2. `hr.attendance.leave._treat_employee_dates` calls `_update_attendance_leave_info` for
   each employee and day. This builds the values with `_initialize_vals` (contract,
   schedule, worked hours), then `_get_festive`, then `_get_leave` if the day is not a
   public holiday, and creates, writes or deletes the row.
3. A daily cron on `hr.contract` adds today's row for open contracts, and the
   `post_init_hook` fills in existing data.

Things to know when changing it:

- The source models have stored `*_without_hour` date fields, converted to the timezone
  of the user making the change. All day matching uses these fields, not the original
  datetimes.
- Employees without a `user_id` are ignored, and days without an open or closed contract
  that has a working schedule get no row.
- A new source of hours needs its own recalculation trigger; `@api.depends` only covers
  `extra_hours`.

`hr_attendance_leave_report_rest` extends `_initialize_vals`,
`_catch_worked_hours_on_work_date` and `_get_leave` to separate rest time, using the
`is_rest` flag that `hr_attendance_reason_rest` adds to attendance reasons. Up to 0.25 h
of rest per day counts as worked; the excess is added to the non-remunerated hours,
except on public holidays (where `_get_leave` is not called). Its worked-hours override
does not use the result of `super()` and only counts attendances that have a reason.

### Timesheets with start and end times

`hr_timesheet_begin_end_usability` adds `date_end` to `account.analytic.line` and
replaces the OCA `_check_time_start_stop` constraint without calling `super()`, to allow
lines that cross midnight and to check overlaps only on lines with a user.

`custom_saca_timesheet` builds on it: `saca.line.action_create_purchase` creates four
tasks with timesheets (Chofer, Carga, Espera, Matanza). Later logic finds them **by
those literal Spanish names** (`"<project name> Chofer"`, etc.), and the waiting line
(Espera) is recalculated from the driver's end and the slaughter's start. Renaming the
tasks or the project breaks it.

## Lint and format

CI runs pre-commit on every PR; locally it only runs on `git commit` after
`pre-commit install`. It follows the OCA setup (`.pre-commit-config.yaml`): ruff (lint
and format, config in `.ruff.toml`, py310, isort sections `odoo` / `odoo.addons`),
pylint-odoo (`.pylintrc` optional checks, `.pylintrc-mandatory` blocking), prettier with
the XML plugin, eslint, the OCA module and `.po` checks, and whool (generates each
addon's `pyproject.toml`).

```bash
pre-commit run --files <addon>/path/to/file.py   # lint specific files
pre-commit run --all-files                       # whole repo (slow)
```

If ruff-format or prettier rewrite files during `git commit`, the commit is aborted:
review the changes, `git add` them again and recommit. `en.po` files are forbidden;
translations go in `i18n/<lang>.po` plus the regenerated `i18n/<addon>.pot`.

## Tests

Tests are Odoo `TransactionCase` classes in `<addon>/tests/`, run through Odoo itself;
there is no standalone test runner. For addons without tests, installing or updating the
addon is still the minimum check, as it validates views and data:

```bash
# Install the addon with its tests in a scratch database
odoo -c <odoo.conf> -d <test_db> -i <addon> --test-enable --stop-after-init
# Single test class or method (Odoo test tags)
odoo -c <odoo.conf> -d <test_db> -u <addon> --test-tags /<addon>:TestClass.test_method --stop-after-init
```

The `addons_path` must include this repo, the OCA dependencies and the sibling AvanzOSC
repos. `odoo` is `odoo-bin` when running from a source checkout.

CI (`.github/workflows/test.yml`) runs against both Odoo and OCB 18.0 (`oca-ci` py3.10
containers) on PRs to `18.0*` and pushes to `18.0`, and **only tests the addons
changed** in the diff. `.github/scripts/ci_prepare_addons.py` resolves dependencies
(this repo → cloned sibling AvanzOSC repos → Odoo core → OCA wheels via pip), skips
addons whose dependencies cannot be found (Enterprise/private) and exports `TEST_ADDONS`
/ `DEP_ADDONS`. The run fails on any `ERROR` or `CRITICAL` line in the Odoo log, not
only on failing tests, so even an addon without tests gets an install check. To run it
for specific addons, use the workflow's manual `workflow_dispatch` with a
comma-separated `addons` list.

## Git conventions

- Work for one addon happens on a branch named `18.0-<addon>`, pushed to a personal
  fork; PRs target `18.0` (the remote's default branch is `16.0`, so set the base
  explicitly).
- Commit subjects are `[TAG] <addon>: <summary>`, with `TAG` one of `ADD`, `IMP`, `FIX`,
  `MIG`, `REF`, and **no** `[18.0]` version prefix, even though older commits in the
  history use `[18.0][TAG]`. Use `ci` as the scope for workflow changes.
- PR titles **do** carry the target version: `[18.0][TAG] <addon>: <summary>`.
- When a change needs data migration, bump the manifest `version` and add
  `migrations/<version>/pre-migration.py` / `post-migration.py` (usually with
  `openupgradelib`, declared in `external_dependencies`, or plain SQL). Odoo only runs
  scripts for versions above the installed one.
