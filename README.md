<div align="center">
  <h1>Telegram Bot Boilerplate</h1>
  <p>A production-minded starter for private-chat Telegram bots, built with Python, aiogram, and SQLite.</p>
  <p>
    <a href="https://github.com/andytryn/py-tg-boilerplate/stargazers"><img alt="GitHub stars" src="https://img.shields.io/github/stars/andytryn/py-tg-boilerplate?style=for-the-badge&logo=github&label=Stars&color=181717"></a>
    <a href="https://github.com/andytryn/py-tg-boilerplate/issues"><img alt="GitHub issues" src="https://img.shields.io/github/issues/andytryn/py-tg-boilerplate?style=for-the-badge&logo=github&label=Issues&color=8957e5"></a>
    <a href="https://www.python.org/"><img alt="Python 3.12 or newer" src="https://img.shields.io/badge/Python-%3E%3D3.12-3776AB.svg?style=for-the-badge&logo=python&logoColor=white"></a>
    <a href="https://docs.python.org/3/library/sqlite3.html"><img alt="SQLite persistence" src="https://img.shields.io/badge/SQLite-persistence-003B57.svg?style=for-the-badge&logo=sqlite&logoColor=white"></a>
    <a href="https://docs.aiogram.dev/"><img alt="aiogram library" src="https://img.shields.io/badge/aiogram-3.22-2AABEE.svg?style=for-the-badge&logo=telegram&logoColor=white"></a>
    <a href="https://docs.astral.sh/ruff/"><img alt="Ruff lint and format" src="https://img.shields.io/badge/Ruff-lint%20%26%20format-D7FF64.svg?style=for-the-badge&logo=ruff&logoColor=black"></a>
  </p>
</div>

A clean, product-agnostic starter with account registration and moderation, a role-based Admin Panel, user-specific time-zone settings, process controls, a CLI logger, and table-scoped SQL migrations. It is a Python port of the TypeScript `tg-boilerplate` with matching behavior, schema, permissions, localization, and tests. All Telegram Bot API access goes through the aiogram library — never through raw HTTP.

# AI implementation prompt (copy and paste)

Copy this prompt into a coding-agent task while this repository is open as the active workspace. Replace `<DESCRIBE THE REQUEST HERE>` with the specific task. This prompt intentionally uses **relative project paths only**; do not add local machine paths when copying or adapting it.

```text
Work only in the Telegram bot boilerplate repository that is currently open as the active project/workspace. Treat that opened repository root as the project root. Do not guess or print its absolute filesystem path. Do not search, read, or modify parent folders, sibling projects, unrelated repositories, or other locations outside this repository. If the active workspace or project root is ambiguous, stop and ask for clarification rather than guessing.

Before planning, editing, or running project commands, read the following files completely and in this order:
1. @AGENT.md `AGENT.md` — mandatory instructions for AI/coding agents.
2. @README.md `README.md` — project purpose, setup, implemented behavior, conventions, and this prompt.
3. @ARCHITECTURE.md `ARCHITECTURE.md` — layer boundaries, authorization/permission hierarchy, migrations, and implementation requirements.

Do not treat this prompt or previous chat messages as a replacement for those documents. If any document is too long for one read, continue reading until you have covered the entire file. After reading them, inspect the Git status and only the relevant project source, tests, and migrations. Confirm current behavior from the implementation instead of assuming documentation is proof. Never read `.env`, credentials, tokens, private keys, or unrelated files. Never expose or add an absolute local filesystem path, username, secret, or machine-specific directory to source code, documentation, logs, commits, or the final response. Use repository-relative paths in all descriptions and changes.

## Project purpose and boundaries

This is a generic, product-agnostic Telegram bot boilerplate built with Python, aiogram, and SQLite. Keep it generic; do not import product-specific behavior from another project unless the request explicitly requires it. Always access Telegram through aiogram; never call the Telegram Bot API over raw HTTP. Preserve the layered architecture and inward dependencies:
- `src/domain`: framework-independent shared types and domain concepts.
- `src/application`: use cases, authorization, and state-transition rules.
- `src/application/ports`: contracts consumed by application services.
- `src/infrastructure`: SQLite persistence/migrations, logging, and process-local scheduling.
- `src/presentation/telegram`: commands, inline keyboards, callbacks, and localized UI.
- `src/main.py`: composition root and process lifecycle.

Do not bypass layer contracts, move business authorization exclusively into UI handlers, or add architecture/frameworks/dependencies without a concrete task requirement. Keep changes cohesive and proportional; do not refactor unrelated files.

## Existing behavior and safeguards to preserve

Unless the requested task explicitly changes them, preserve all of the following:
- `/start` and `/cancel` are the only Telegram bot commands. `/cancel` clears only the current user's active input operation; input state is user-scoped.
- Only the account identified by configured `TELEGRAM_SUPERADMIN_ID` is bootstrapped as verified with `super_admin`. Never grant administrator status to an arbitrary first user.
- Ordinary accounts receive the protected `users` role. After verification it grants Settings, time-zone, and language access only. Pending accounts remain restricted; ordinary users receive no Admin Panel permissions by default.
- Role/permission management and role assignment are restricted to the configured super administrator. Use database IDs in those flows; do not allow manual `super_admin` assignment. Each account has one active role: assigning a custom role replaces `users` or the previous custom role, and revoking it restores `users`. Protect built-in roles and built-in permissions, and reject deletion of roles that still have assignments.
- Enforce account status, parent-menu permission, child-screen permission, and action permission both when showing UI and when processing callbacks/use cases. Hidden buttons are not access control. Preserve independent permissions for Settings/submenus; Admin Panel sections; active, pending, rejected, and blocked account lists; account details and role assignment; role and permission detail/input screens; and the distinct restart/shutdown actions.
- Keep Indonesian and English locale files synchronized and use typed i18n. Keep user-facing messages concise, clear, and localized.
- Validate Telegram updates and callback data at runtime. Parameterize SQL values. Use the project CLI logger; never use `print`, log credentials, or log message bodies.
- Preserve data and migration history. Do not introduce slash commands or change unrelated existing behavior.

## Implementation rules

1. Convert the request below into concrete acceptance criteria. Inspect current Git status and relevant source/test/migration files before editing. Avoid overwriting uncommitted work or unrelated agent/user changes.
2. Implement only the requested scope and preserve the domain/application/infrastructure/presentation boundaries. Important permissions and state transitions must be enforced in `UserService` (or the appropriate application service), not just in presentation callbacks.
3. Every production-code change must include or update relevant `*_test.py` coverage. Test allowed and denied access, invalid input, and state/boundary cases where applicable. For migrations, test SQLite schema/data, safe reruns, and preservation of existing data.
4. Follow the per-table migration convention exactly: one SQL file per table in `db/migrations/`, named with a 14-digit timestamp and table name. For later changes to an existing table, append a uniquely identified `-- migration: <id>` section to that table's existing file. Never create another migration file for an existing table, alter/remove an already-applied section, or put changes in the wrong table's migration.
5. When adding a permission, update the typed domain constant, the permission seed migration section, required grants/protections, the visible UI, callback authorization, application-service authorization, documentation, and success/denial tests. Confirm super-admin behavior, including future-permission grants, from the actual migrations and tests.
6. Keep translations synchronized in `src/presentation/telegram/locales/id.json` and `en.json`. Use the typed i18n helper. Do not add commands beyond `/start` and `/cancel`.
7. Do not commit, push, rewrite Git history, reset, clean, or discard changes unless the user explicitly requests that exact operation. Never claim a check passed unless you ran it and saw success.
8. Do not add any machine-specific absolute path to the repository or output. All paths in the final summary must be relative to the repository root.

## Verification and completion

For code changes, run relevant focused tests and then `ruff check src`, `ruff format --check src`, `pyright`, and `python -m pytest`. Run `git diff --check` and review the final diff for correctness, security, data preservation, scope, and documentation consistency. For documentation-only changes, tests are not required, but perform appropriate formatting/diff checks. Complete the requested implementation rather than stopping after a plan. In the final response, concisely report what changed, key repository-relative files, checks actually run, and any unresolved limitations. Do not claim live Telegram testing unless it was actually performed with valid credentials.

## User request

<DESCRIBE THE REQUEST HERE>
```

## Requirements and setup

- Python 3.12 or newer
- pip (or the project virtual environment)
- Telegram bot token from [@BotFather](https://t.me/BotFather)
- Numeric Telegram user ID for the initial super administrator

```sh
python -m venv .venv
.venv/Scripts/python -m pip install -e ".[dev]"   # Windows
# .venv/bin/python -m pip install -e ".[dev]"     # POSIX
copy .env.example .env                            # cp on POSIX
```

### Instalasi otomatis dengan `setup.py`

Untuk VPS Linux, jalankan installer interaktif yang membuat `.venv`, menulis `.env`, memasang dependency, dan (opsional) memasang service systemd untuk autostart saat boot:

```sh
python3 setup.py
```

Installer akan menanyakan:

- `BOT_TOKEN` (wajib, format `<angka>:<token>`)
- `TELEGRAM_SUPERADMIN_ID` (wajib, angka positif)
- `DATABASE_PATH` (default `./data/bot.sqlite`)
- `LOG_LEVEL` (default `info`; pilihan: `trace`, `debug`, `info`, `warn`, `error`, `fatal`)
- apakah dependency dipasang sekarang (`pip install -e .`)
- apakah service systemd `py-tg-boilerplate.service` dipasang dan diaktifkan (`systemctl enable --now`)

Service systemd memakai `WorkingDirectory` root proyek, menjalankan `.venv/bin/python -m src.main`, `Restart=on-failure`, dan `KillSignal=SIGINT` agar shutdown tetap graceful. Lihat log dengan `journalctl -u py-tg-boilerplate -f`.

Set `BOT_TOKEN` and `TELEGRAM_SUPERADMIN_ID` in `.env`. Optional values include `DATABASE_PATH` (default `./data/bot.sqlite`) and `LOG_LEVEL` (`trace`, `debug`, `info`, `warn`, `error`, or `fatal`). Never commit `.env` or credentials.

```sh
.venv/Scripts/python -m src.main                 # start the bot (development)
.venv/Scripts/python -m pytest                   # run tests
.venv/Scripts/python -m ruff check src          # lint
.venv/Scripts/python -m ruff format --check src # formatting check
.venv/Scripts/python -m pyright                 # type check
```

## Architecture and clean-code conventions

- Keep the existing domain/application/infrastructure/presentation layers and let dependencies point inward. Presentation calls application services; application depends on domain types and ports; infrastructure implements those ports; `src/main.py` wires concrete components. Keep the domain independent of `telegram`, SQLite, environment configuration, and logging.
- Keep each module cohesive. Split files when they own distinct responsibilities, unrelated changes repeatedly touch the same file, or behavior is difficult to test independently—not just to meet a line-count target. Avoid both god files and excessive one-function-per-file fragmentation. Extract incrementally and preserve observable behavior. Admin and Settings presentation are grouped by feature under `src/presentation/telegram/admin/` and `src/presentation/telegram/settings/`; keep `admin_menu.py` and `settings_menu.py` as compatibility facades, handler wiring in each feature's `index.py`, and authorization/state transitions in application services. SQLite language/time-zone preferences live in `SqliteUserSettingsRepository` composed by `SqliteUserRepository`; Telegram notification delivery and pure formatting helpers live in `notifications.py` and `telegram_formatting.py`, with `shared.py` retaining compatibility exports.
- Use `snake_case` in Python and for SQLite names. Map SQLite rows into domain/application types in repository adapters. Keep Telegram IDs numeric, validate callback/update data at runtime, and never rely on a type assertion as validation.
- Persist timestamps as UTC ISO-8601. Apply a user's time zone only for display. Represent nullable persisted values consistently as `None` in domain-facing types.
- Parameterize SQL values and use SQLite transactions for atomic multi-step writes. Enforce authorization and state transitions in application services. Keep translations synchronized across Indonesian and English locale files and use the typed i18n helper.
- Follow strict typing and Ruff conventions; prefer clear, focused functions and avoid `Any`, duplicate conversions, unnecessary abstractions, and swallowed errors.

## Required tests for code changes

Every change to production code must include or update a relevant `*_test.py` test, across all project layers: domain, application, infrastructure, presentation, configuration, and startup. This requirement applies to new features, bug fixes, refactors, and behavior changes; cover relevant success, failure, and boundary cases. Do not consider a code change complete until its test and the full check suite pass. Database migration tests must run against SQLite and verify schema/data, safe reruns, and preservation of existing data during upgrades. Documentation-only changes do not require a test.

Database migrations live in `db/migrations/`, with exactly one SQL file per table, named `YYYYMMDDHHMMSS_create_<table_name>.sql` (for example, `20261202000001_create_users.sql`). A new table gets a new file. Any later `ALTER TABLE`, index, seed, or data change for an existing table must be appended to that table's file as a uniquely named `-- migration: <id>` section; do not make another SQL file for an existing table's changes. Never edit or remove an applied section. The runner records each file/section ID in `schema_migrations` and applies it once transactionally, so existing databases are upgraded without losing data. Runtime database files are local and ignored by Git.

## Background jobs (scheduler / watcher)

A lightweight process-local scheduler is available at `src/infrastructure/scheduler/scheduler.py`. Register jobs in `src/main.py` before `scheduler.start()`:

```python
from src.infrastructure.scheduler.scheduler import AbortSignal, ScheduledJob


async def check_for_changes(signal: AbortSignal) -> None:
    if signal.aborted:
        return
    # Check for application changes and perform the required work.


scheduler.register(ScheduledJob(name="example watcher", interval_ms=60_000, run=check_for_changes))
```

Jobs run once after their configured interval and are scheduled again only after that job's prior run finishes, so a job never overlaps itself. Different jobs within one scheduler may run concurrently. A job failure is logged and does not prevent later runs. Shutdown aborts that scheduler's shared `AbortSignal`, clears its pending waits, and waits for its active jobs; long-running jobs should observe the signal and finish promptly. Use idempotent operations, and do not put secrets or message contents in job logs.

### One scheduler or multiple?

Start with **one scheduler and multiple named jobs** when jobs belong to the same process lifecycle. Use **multiple `Scheduler` instances** only when you want separate job groups—for example, different subsystems, startup timing, or shutdown ownership. Every instance must be started and stopped by the composition root (`src/main.py`); stopping one instance does not stop another. Job names only need to be unique within their own instance.

Example composition for two independently managed groups (replace the existing single `scheduler` setup in `src/main.py` if you need this arrangement):

```python
account_scheduler = Scheduler(logger)
cleanup_scheduler = Scheduler(logger)

account_scheduler.register(
    ScheduledJob(name="account watcher", interval_ms=30_000, run=check_account_state)
)
cleanup_scheduler.register(
    ScheduledJob(name="cleanup watcher", interval_ms=5 * 60_000, run=run_cleanup)
)

schedulers = [account_scheduler, cleanup_scheduler]
for scheduler in schedulers:
    scheduler.start()

# In graceful shutdown, before closing shared resources such as SQLite:
await asyncio.gather(*(scheduler.stop() for scheduler in schedulers))
```

The current boilerplate composition creates one scheduler by default; no sample watcher jobs are enabled. Each instance is in-memory and runs in every bot process. Multiple bot replicas therefore run duplicate jobs regardless of how many scheduler instances each replica owns. Use a shared queue/lock or external scheduler for distributed single-execution guarantees or jobs that must survive restarts.

## Telegram commands

The bot registers only two commands in Telegram’s command menu:

- `/start` registers the user or opens the main menu.
- `/cancel` cancels a pending input operation, if one is active.

Settings, user moderation, role and permission management, and process controls are accessed through inline menus; they do not have slash-command entry points. The configured super administrator can create, edit, and delete custom roles and permissions, attach permissions to roles, and grant/revoke roles on verified accounts. Built-in roles and permissions remain protected. `/cancel` cancels a pending time-zone or catalog input flow.

## Built-in account and admin flow

- `/start` registers new users with `pending` status, assigns the built-in `users` role, or refreshes their profile. The default `users` role grants the Settings panel, time-zone, and language permissions, but no Admin Panel permissions. Pending accounts cannot access these features until verified; approval is required before normal bot features are available. A rejected user who starts again creates a new pending verification request. A blocked user remains blocked. New and reopened verification requests notify verified accounts with the relevant permissions by private message; inline Verify, Reject, Block, and Delete request buttons are shown only when the recipient has the corresponding permission. Delete request removes only the pending request, keeps the account pending, and allows the user to reapply with `/start`.
- When a request is approved, the user receives a localized congratulatory message with clear next steps to send `/start` and open the main menu.
- Only the exact account configured in `TELEGRAM_SUPERADMIN_ID` is bootstrapped as verified with the `super_admin` role. Other users never receive admin privileges implicitly.
- The verified user opens **Settings** from the `/start` inline keyboard. Settings include per-user time-zone and language choices; the time zone defaults to `Asia/Jakarta`. The time-zone menu offers common zones and a custom IANA time-zone input.
- Each top-level menu, account-list category, account detail/role assignment, role and permission detail/input screen, and bot action has its own built-in permission. These include `settings:panel`, `settings:timezone`, `settings:language`, `admin:panel`, `admin:users`, `admin:users:active`, `admin:users:pending`, `admin:users:rejected`, `admin:users:blocked`, `admin:users:detail`, `admin:users:role-assignment`, `admin:roles`, `admin:roles:detail`, `admin:roles:input`, `admin:permissions`, `admin:permissions:detail`, `admin:permissions:input`, `admin:bot`, `bot:restart`, and `bot:shutdown`. Parent-menu and child-screen permissions are checked independently in the UI and application services. Settings and Admin Panel entry points are also shown independently when authorized. `super_admin` receives all current permissions; newly created permissions are automatically granted to `super_admin`. The configured super administrator can attach permissions to custom roles so access can be configured dynamically.
- Authorized administrators can open **Admin Panel**. Account categories are grouped under **Users** with paginated lists and account details. The configured super administrator manages **Roles** and **Permissions**. These support CRUD for custom roles and permissions; role details show permission state, and verified-account details let the super administrator grant/revoke roles. Only custom roles appear in manual assignment; if none exist, the assignment screen explains that there are no custom roles available. The protected `super_admin` and automatically assigned `users` roles cannot be manually granted. The `super_admin` and `users` roles are seeded. Only the configured administrator receives `super_admin`; ordinary users receive `users` on registration; after verification it grants Settings, time-zone, and language access, but no Admin Panel permissions. Each ordinary account has one active role: assigning a custom role replaces `users` or the previous custom role, and revoking that role restores `users`. Existing databases are normalized by migration. The configured `super_admin` role and built-in permissions are protected from assignment edits, deletion, or key changes. Additional roles are created and assigned explicitly through database-ID-based flows. Role changes are audited with their role names.
- Restart and shutdown each require their own permission (`bot:restart` or `bot:shutdown`) as well as the `admin:bot` and `admin:panel` permissions, and both require confirmation. Restart restarts long polling within the current process. Shutdown stops the bot and closes SQLite; it does not restart a parent process manager.
- Indonesian and English are supported. Users select their display language in Settings. Command descriptions are registered in both languages. Commands and callbacks are accepted in private chats only, and each administrative operation is authorized independently of the menu visibility.

## Telegram UI conventions

1. Use a concise title, clear section spacing, and a short instruction. Keep user-facing messages friendly and easy to scan; avoid decorative divider lines. Localize every user-facing string in both JSON locale files.
2. Prefer `InlineKeyboardMarkup` callbacks for navigation and administrative actions. Keep callback data short and namespaced, for example `settings:open`, `timezone:set:<IANA-zone>`, `admin:home`, `admin:list:<status>:<page>`, and `admin:action:<action>:<id>:<status>:<page>`.
3. Use `Message.edit_text` to navigate an existing screen and `Message.answer` for command entry points or input prompts. Answer every callback, including denied and error cases.
4. Re-check private-chat, account status, and permissions for every callback. Callback data is untrusted. Give each parent menu and child action its own permission and enforce both in `UserService`, not only by hiding buttons.
5. Include a clear back/navigation button. Paginate potentially unbounded lists.
6. Keep buttons and callback data within Telegram limits. Do not include secrets or sensitive information in callback data.
7. Keep presentation in `src/presentation/telegram`, business rules in `src/application`, shared types in `src/domain`, and persistence in `src/infrastructure`.

## Localization

Translations are stored in `src/presentation/telegram/locales/id.json` and `en.json`. Keep keys synchronized and use `t(language, key, variables)` from `i18n.py` for typed translation lookup and placeholder interpolation.

## CLI logger

Use `logger` from `src/infrastructure/logging/logger.py` (`trace`, `debug`, `info`, `warn`, `error`, `fatal`) rather than `print`. Log entries include a timestamp, level, process ID, and message. ANSI color is used in TTY terminals; errors and fatal entries go to stderr. Never log bot tokens, message contents, or other secrets.

## Project structure

```text
py-tg-boilerplate/
├── db/
│   └── migrations/
│       ├── 20261202000000_create_schema_migrations.sql # Tracks applied migration sections
│       ├── 20261202000001_create_users.sql             # Telegram accounts and account status
│       ├── 20261202000002_create_verification_requests.sql # Account verification requests
│       ├── 20261202000003_create_roles.sql              # Admin role definitions and seeded roles
│       ├── 20261202000004_create_permissions.sql        # Permission definitions and seeded permissions
│       ├── 20261202000005_create_user_roles.sql         # User-to-role assignments
│       ├── 20261202000006_create_role_permissions.sql   # Role-to-permission assignments and defaults
│       ├── 20261202000007_create_user_settings.sql      # Per-user language and time-zone settings
│       ├── 20261202000008_create_audit_logs.sql         # Moderation audit history and its upgrades
│       └── 20261202000009_create_role_audit_logs.sql    # Role-change audit history
├── src/
│   ├── application/
│   │   ├── ports/
│   │   │   └── user_repository.py              # Persistence contract
│   │   ├── user_access_service.py              # Verified permission/menu/list authorization
│   │   ├── user_catalog_service.py             # Protected role/permission CRUD and assignment
│   │   ├── user_service.py                     # Account/moderation/settings API facade
│   │   └── user_service_test.py                # Application flow, permission, and transition tests
│   ├── config/
│   │   └── env.py                              # Environment validation
│   ├── domain/
│   │   └── user.py                             # User, permission, role, and status types
│   ├── infrastructure/
│   │   ├── logging/
│   │   │   ├── logger.py                       # CLI logger
│   │   │   └── logger_test.py
│   │   ├── scheduler/
│   │   │   ├── scheduler.py                    # Process-local recurring job runner
│   │   │   └── scheduler_test.py
│   │   └── sqlite/
│   │       ├── connection.py                   # SQLite connection and transaction helpers
│   │       ├── database.py                     # SQLite connection and migration startup
│   │       ├── migration_runner.py             # Applies per-table migration sections once
│   │       ├── migration_runner_test.py        # Tests migration apply, upgrade, rollback, and rerun
│   │       ├── role_repository.py              # SQLite roles, permissions, and assignment adapter
│   │       ├── role_repository_test.py         # Role adapter protection and assignment tests
│   │       ├── user_settings_repository.py     # Language and time-zone preference adapter
│   │       ├── user_settings_repository_test.py # Preference defaults, persistence, normalization
│   │       ├── user_repository.py              # Account adapter and UserRepository facade
│   │       └── user_repository_test.py         # Account persistence and legacy migration tests
│   ├── presentation/
│   │   └── telegram/
│   │       ├── locales/
│   │       │   ├── en.json                     # English UI strings
│   │       │   └── id.json                     # Indonesian UI strings
│   │       ├── admin/                          # Feature-based Admin Panel presentation modules
│   │       │   ├── bot_controls.py             # Restart/shutdown confirmation screens
│   │       │   ├── bot_handlers.py             # Bot-control callback registration
│   │       │   ├── catalog.py                  # Role and permission screens
│   │       │   ├── catalog_handlers.py         # Role/permission handler composition
│   │       │   ├── catalog_input.py            # User-scoped role/permission input flow
│   │       │   ├── formatting.py               # Account/catalog formatting and input parsing
│   │       │   ├── home.py                     # Admin home screen
│   │       │   ├── home_handlers.py            # Admin home and Users entry callbacks
│   │       │   ├── index.py                    # Admin handler composition and input cancellation export
│   │       │   ├── index_test.py               # Callback wiring/registration regression test
│   │       │   ├── keyboards.py                # Admin navigation keyboards
│   │       │   ├── permission_handlers.py      # Permission catalog callbacks
│   │       │   ├── role_assignment_handlers.py # Verified-user role assignment callbacks
│   │       │   ├── role_handlers.py            # Role catalog callbacks
│   │       │   ├── role_permission_handlers.py # Role-permission callbacks
│   │       │   ├── shared.py                   # Shared admin presentation helpers
│   │       │   ├── user_handlers.py            # Account-list, detail, and moderation callbacks
│   │       │   ├── users.py                    # User and role-assignment screens
│   │       │   └── users_test.py               # Role assignment screen and empty-state coverage
│   │       ├── settings/                       # Feature-based Settings presentation modules
│   │       │   ├── admin_handler.py            # Settings-to-admin navigation callback
│   │       │   ├── callback_handlers.py        # Settings, language, and time-zone callbacks
│   │       │   ├── index.py                    # Settings handler composition and cancellation
│   │       │   ├── index_test.py               # Callback and input-handler wiring regression test
│   │       │   ├── keyboards.py                # Settings/admin/language/time-zone keyboards
│   │       │   ├── screens.py                  # Settings and time-zone screens
│   │       │   └── timezone_input.py           # User-scoped custom time-zone input flow
│   │       ├── admin_menu.py                   # Compatibility facade for admin exports
│   │       ├── admin_menu_test.py
│   │       ├── bot.py                          # aiogram dispatcher and command wiring
│   │       ├── callback_registration.py        # Callback handler pattern registration
│   │       ├── i18n.py                         # Typed translation lookup
│   │       ├── keyboard.py                     # Inline keyboard builder
│   │       ├── notifications.py                # Verification and account notification delivery
│   │       ├── notifications_test.py           # Reviewer permissions and localized notification tests
│   │       ├── settings_menu.py                # Compatibility facade for Settings exports
│   │       ├── settings_menu_test.py           # Settings menus and permission visibility tests
│   │       ├── shared.py                       # Compatibility exports and common Telegram helpers
│   │       ├── shared_test.py                  # Shared Telegram formatting tests
│   │       ├── telegram_error.py               # Safe Telegram error classification
│   │       ├── telegram_error_test.py          # Error-detail redaction tests
│   │       ├── telegram_formatting.py          # Telegram-safe HTML and account-row formatting
│   │       └── ...                             # Colocated presentation tests
│   └── main.py                                 # Composition root and process lifecycle
├── .env.example                                # Environment variable template
├── .gitignore                                  # Local files and build artifacts
├── AGENT.md                                    # Instructions for coding agents
├── ARCHITECTURE.md                             # Layer boundaries and implementation rules
├── pyproject.toml                              # Dependencies, scripts, and tool configuration
├── setup.py                                    # Interactive installer (.env + venv + systemd)
├── src/setup_test.py                           # Installer helper tests
└── README.md                                   # Setup and usage guide
```

Runtime files such as `.env`, SQLite database files under `data/`, `.venv/`, and generated caches are local or generated and are intentionally not part of the tracked project tree.
