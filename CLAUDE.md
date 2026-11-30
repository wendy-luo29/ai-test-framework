# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

Python test automation framework split into two independent layers: API tests driven by `requests` (`tests/api`, `api_clients/`) and browser UI tests driven by Playwright through `pytest-playwright` (`tests/ui`, `pages/`). The root `conftest.py` wires both layers to `config/env.yaml` through `config/config_loader.py`.

By default the suite runs fully offline against an in-process demo server started by the `local_server` fixture in `conftest.py`. Setting `ui_base_url` / `api_base_url` in `config/env.yaml` redirects the suite at a real system under test; when empty, the fixtures fall back to the demo server.

## Team conventions (mandatory)

These rules are binding for every script generated or edited in this repository.

1. **Naming and case IDs**
   - API test scripts live in `tests/api/`.
   - Filename format: `test_<module>_<scenario>.py` (e.g. `test_user_register.py`, `test_post_get_detail.py`).
   - The first line of every `def test_*` body must be a case ID comment, e.g. `# case_id: API-LOGIN-001`.
2. **Three-layer assertions** — API tests must never assert only the status code. Every test asserts:
   - Layer 1: HTTP status code.
   - Layer 2: response JSON structure completeness (required keys and value types).
   - Layer 3: core business field values.
3. **No hardcoding** — literal URLs, accounts, passwords, and timeouts are forbidden in code. All such settings must be read from `config/env.yaml` through `config/config_loader.py` (`get_config()` / `get_value()` / `get_required()`).

## Skill source and invocation (mandatory)

- **Canonical source**: `.claude/skills` — git submodule of the public `qa-skills` repository. Never edit it inside this repo; all skill changes go through a PR to `qa-skills`.
- **Pinned version**: currently `fecccc8`. After the public library starts publishing tags, pin to a tag and update this line with the submodule bump commit.
- **Single entry point**: `test-workflow`. Use it for end-to-end work; call a stage skill directly only when the task is limited to that stage.
- **Do not use** `~/.claude/skills/testcase-*` personal-legacy skills in this project. If a capability is missing, migrate or merge it into `qa-skills` first, then update the submodule.
- **Project-specific data stays here**: business constants, addresses, accounts, DB settings and test data belong in `config/`, `data/`, `testcases/`; never in the public skill files.

| Task | Skill |
|---|---|
| End-to-end orchestration | `test-workflow` |
| Requirement enrichment / review / split | `requirement-enrichment` / `review-requirements` / `split-requirements` |
| Test case design / review | `design-testcases` / `review-testcases` |
| Script generation / code review | `test-script` / `code-review` |
| Execution / report / defect | `run-tests` / `test-report` / `bug-analysis` |

Invocation in Claude Code: use `/test-workflow` for the full flow, or the stage skill explicitly (for example `/design-testcases`). The natural-language triggers documented in each `SKILL.md` remain valid, but the table above is the project routing rule.

Sync commands:

```bash
git submodule update --init --recursive
git -C .claude/skills fetch --tags
git -C .claude/skills checkout <tag-or-commit>
git add .claude/skills
```

Validate the mounted library before running a workflow:

```bash
python scripts/check_skills.py
```

For a worked example, see [docs/skill-usage.md](docs/skill-usage.md).

## Setup

```bash
python -m venv .venv
source .venv/Scripts/activate        # Git Bash on Windows; .venv\Scripts\activate in cmd/PowerShell
pip install -r requirements.txt
playwright install                   # add --with-deps on Linux CI
```

Edit `config/env.yaml` to target a real system; no environment file is needed for the default offline run.

## Commands

```bash
pytest                                                        # full suite
pytest -m smoke                                               # critical-path subset
pytest tests/api                                              # API layer only
pytest tests/ui                                               # UI layer only
pytest tests/ui/test_example_home.py::test_home_page_heading  # single test
pytest --headed                                               # watch the browser
pytest --browser firefox                                      # chromium (default) | firefox | webkit
pytest --html=reports/report.html --self-contained-html       # HTML report
python scripts/export_test_report.py                          # Excel report + write results back to case workbook
PWDEBUG=1 pytest tests/ui                                     # Playwright inspector (bash syntax)
```

## Architecture

Dependency direction is `tests/` → `pages/` or `api_clients/` → `config/`; fixtures live in the root `conftest.py`, with layer-specific fixtures in `tests/api/conftest.py` and `tests/ui/conftest.py`.

- `config/base.yaml` + `config/env.yaml` — `base.yaml` 维护公共定义（`env`、`services.<module>.<env>`、`database`、`api_timeout`），`env.yaml` 只写本机差异（地址、账号），加载时深度合并，同名键由 `env.yaml` 覆盖。`api_base_url` 仅作兼容保留，新代码用 `get_service_url(module)`。
- `config/config_loader.py` — `load_config()` parses and validates the YAML mapping; `get_config()` caches it; `get_value("dotted.path")` and `get_required("dotted.path")` read nested values, with `ConfigError` for missing/malformed config.
- `conftest.py` — owns the fixture graph:
  - `local_server` — session-scoped threaded `http.server` exposing `/` (demo HTML page), `/api/posts[/{id}]`, and `/api/user/get_profile?user_id=`; the offline default target.
  - `config` — cached YAML configuration.
  - `ui_base_url` / `api_base_url` — read the merged config, falling back to `local_server`.
  - `browser_context_args` — overrides pytest-playwright to inject `base_url` and a fixed viewport into every browser context.
  - API 层 fixture 在 `tests/api/conftest.py` 内定义；会话级自检会在被测地址或 Token 缺失时直接失败，避免"全部 skip 仍算通过"。
  - `load_json` — reads payloads from `data/`.
- `api_clients/base_client.py` — `BaseApiClient` wraps a `requests.Session` with base-URL joining, a default timeout, and `get`/`post` helpers. Service-specific clients subclass it and stay transport-only.
- `pages/base_page.py` — `BasePage` wraps a Playwright `Page` with navigation and locate/expect helpers. One class per screen.
- `tests/` — `tests/api` and `tests/ui` mirror the two layers. Tests own all assertions.
- `scripts/export_test_report.py` — maps `# case_id:` in `tests/**/*.py` to junit results, generates `reports/test-results_*.xlsx`, and writes `实际结果 / 是否通过 / 执行时间` back into the case workbook (auto-discovered under `testcases/` unless `--testcase-xlsx` or `report.excel.testcase_xlsx` is set).
- `data/` — JSON fixtures loaded through `load_json`.
- `reports/` — generated output, git-ignored except `.gitkeep`.

`pytest-playwright` supplies the `page`, `context`, and `browser` fixtures; browser-level options (base URL, viewport, storage state) belong in the `browser_context_args` override rather than in individual tests.

## Extending

- New API coverage: add `api_clients/<service>_client.py` subclassing `BaseApiClient`, expose a fixture in `conftest.py`, then add `tests/api/test_<module>_<scenario>.py` with a `# case_id:` first line and all three assertion layers.
- New UI coverage: add `pages/<screen>_page.py` subclassing `BasePage`, inject `page` into the test, and mark it `@pytest.mark.ui`.
- New local demo endpoint: extend `_DemoHandler` in `conftest.py` so offline tests can cover the new path.

## Markers

Registered in `pytest.ini` under `--strict-markers`: `smoke`, `api`, `ui`, `regression`. An unregistered marker fails the run, so add new ones to `pytest.ini`.
