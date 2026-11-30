# 自动化测试框架架构评审报告

- **评审日期**：2026-11-30
- **评审对象**：`d:\ai-test-framework`
- **评审范围**：当前工作区真实代码（含未提交的 REQ-001 文件）
- **评审方式**：静态代码审查 + `pytest --collect-only` 收集验证

---

## 0. 评审材料与边界

本次未单独提供目录树/关键文件，评审直接读取了当前工作区：

- 目录树、`config/`、`tests/**/conftest.py`、`api_clients/`、`pages/`、`tests/`、`utils/`、`scripts/`
- `pytest.ini`、`requirements.txt`、`.github/workflows/ci.yml`、`.gitignore`
- `CLAUDE.md`、`项目目录说明.md`
- `git status` / `git ls-files`
- 执行 `pytest --collect-only`：53 个测试实例被收集

未看到、若在仓库外请补充：

- `Jenkinsfile` / `.gitlab-ci.yml`（仓库内没有）
- Apifox/OpenAPI 导出文件（仓库内没有）
- CI 运行日志与失败通知配置
- `.env` 内容（按安全惯例未读取）

> 本文所有结论均以当前工作区文件、行号与 Git 状态为依据，不臆测未提供的文件内容。

---

## 1. 逐维体检表

| # | 维度 | 结论 | 关键证据 |
|---|---|---|---|
| 1 | 目录结构 | 🟡 基本清晰、无循环依赖；但 `utils/` 几乎空转、两套 AddressClient、生成物入库 | `utils/*` 无引用；[api_clients/address_client.py](../../api_clients/address_client.py) 与 [api_clients/lsp_backend/address_client.py](../../api_clients/lsp_backend/address_client.py) 重复 |
| 2 | 配置管理 | 🔴 明文凭据入库；多环境只做了 `services`；默认指向 dev | [config/env.yaml:11-31](../../config/env.yaml#L11-L31)、[config/env.yaml:76-84](../../config/env.yaml#L76-L84) |
| 3 | fixture 设计 | 🔴/🟡 `local_server` fallback 实际不存在；DB 连接失败静默 skip；UI 每用例重新登录 | [tests/conftest.py:136-155](../../tests/conftest.py#L136-L155)、[tests/conftest.py:214-234](../../tests/conftest.py#L214-L234) |
| 4 | 数据驱动 | 🟡 JSON 夹具形状好；场景参数仍散落在 Python；`test_data` 配置未使用 | [test_quote_price_sync.py:160-197](../../tests/api/test_quote_price_sync.py#L160-L197)、[price_sync.yaml:49-52](../../config/lsp_quote/price_sync.yaml#L49-L52) |
| 5 | 接口间数据传递 | 🟡 当前只有单接口；无 context/token 传递模式；UI→DB 链路存在 | [tests/api/conftest.py:34-51](../../tests/api/conftest.py#L34-L51) |
| 6 | 断言充分性 | 🔴 三层+DB 反算很强；但 `_fail` 的 xfail 过宽，会跳过 DB 断言与多场景 | [test_quote_price_sync.py:101-115](../../tests/api/test_quote_price_sync.py#L101-L115) |
| 7 | 异常与容错 | 🟡 超时已配置；非幂等不重试是对的；但无失败截图/追踪，DB 失败可 skip | [pytest.ini:4](../../pytest.ini#L4)、[tests/conftest.py:214-234](../../tests/conftest.py#L214-L234) |
| 8 | POM 分层 | 🟡 BasePage/PageObject/Test 分离干净；但生成 id、固定 sleep、store 直写、首行竞态 | [manual_order_page.py:34-40](../../pages/manual_order_page.py#L34-L40)、[manual_order_page.py:142-174](../../pages/manual_order_page.py#L142-L174) |
| 9 | 日志与报告 | 🔴 `logger` 未接入；无请求/响应附件；Allure 只装包未使用；无 UI 截图 | [utils/logger.py:1-34](../../utils/logger.py#L1-L34)、[requirements.txt:1-2](../../requirements.txt#L1-L2) |
| 10 | 可维护/扩展 | 🟡 API 测试单文件 1449 行；死代码/死配置多；新增用例要改多处 | [test_quote_price_sync.py](../../tests/api/test_quote_price_sync.py) |
| 11 | CI/CD | 🟡 仅 GitHub Actions 离线 1 条 demo；无通知、定时、Allure 发布；Jenkins/GitLab 未入库 | [.github/workflows/ci.yml:10-49](../../.github/workflows/ci.yml#L10-L49) |
| 12 | 测试金字塔 | 🟡 API 43 条 / UI 3 条比例合理；但诊断用例、多场景循环、固定 sleep 属反模式 | [test_zz_diag_sku_dialog.py:138](../../tests/ui/test_zz_diag_sku_dialog.py#L138) |

---

## 2. 问题清单

### 🔴 严重

#### P1【配置管理】明文凭据被 Git 跟踪

- **【严重度】** 🔴
- **【定位】** [config/env.yaml:24-31](../../config/env.yaml#L24-L31)（`credentials.ui.username/password`），[config/env.yaml:76-84](../../config/env.yaml#L76-L84)（DB host/user），[config/base.yaml:55-60](../../config/base.yaml#L55-L60)；`git ls-files` 确认 `config/env.yaml` 已入库。
- **【问题】** UI 后台账号密码和数据库主机/账号以明文写入被版本库跟踪的配置文件，且是弱口令。
- **【为什么】** 凭据一旦入库就会随 clone、CI 日志、历史记录扩散，无法真正轮换；违反配置分级与最小暴露原则。DB 密码用环境变量是对的，但 UI 凭据没有沿用同一模式。
- **【修复话术】**
  > 请修改 `config/env.yaml`：删除 `credentials.ui.username/password` 的明文值，改为 `username_env: "UI_USERNAME"`、`password_env: "UI_PASSWORD"`；`tests/ui/conftest.py` 的 `ui_credentials` 改为从 `os.getenv` 读取，缺失时 `pytest.fail` 而非 skip。DB 的 `host/user` 也移到不入库的本地覆盖文件或环境变量。新增 `config/env.example.yaml` 作为模板，并把真实 `env.yaml` 加入 `.gitignore`。轮换已暴露的 UI 口令。验收：`git grep` 不得命中任何明文口令；fresh clone 不配置凭据也能 `--collect-only`。

#### P2【配置管理】默认目标是共享 dev，且“离线回退”是假的

- **【严重度】** 🔴
- **【定位】** [config/env.yaml:11-19](../../config/env.yaml#L11-L19)、[tests/conftest.py:136-155](../../tests/conftest.py#L136-L155)、[config/config_loader.py:176-180](../../config/config_loader.py#L176-L180)、[tests/api/conftest.py:15-25](../../tests/api/conftest.py#L15-L25)、[CLAUDE.md:9](../../CLAUDE.md#L9)。
- **【问题】** 直接 `pytest` 会按 `env: dev` 访问共享 dev 并在真实库创建报价任务/手工订单；而文档宣称“默认离线、空地址回退 local_server”，实际 `ui_base_url`/`api_base_url` fixture 完全忽略 `local_server`，API 地址为空时直接 fail，demo server 也没有 `/quote/price_sync`。
- **【为什么】** 测试框架的默认值必须安全、可重复；当前默认是破坏性写操作，且 fallback 只存在于文档里。这是最容易被“看着能跑”掩盖的隐患。
- **【修复话术】**
  > 请把默认目标改为离线：`config/env.yaml` 设 `env: local`、`ui_base_url: ""`、`api_base_url: ""`；真实 dev 地址与凭据放到不入库的 `config/env.local.yaml` 或环境变量。要么在 `tests/conftest.py` 真正实现 fallback：`ui_base_url` 为空时返回 `local_server + "/"`，`api_base_url` 为空时返回 `local_server`，并在 `_DemoHandler` 增加 `/quote/price_sync` 的离线桩；要么删除文档中的 fallback 声明，并让 `quote_client` 缺地址时明确 fail-fast。验收：裸跑 `pytest` 不产生任何外部网络请求；`pytest tests/api` 在未配置 dev 时明确失败而不是连 dev。

#### P3【断言充分性】`xfail` 成为免检通道，且跳过了 DB 断言与多场景

- **【严重度】** 🔴
- **【定位】** [tests/api/test_quote_price_sync.py:101-115](../../tests/api/test_quote_price_sync.py#L101-L115)（`_fail`）；调用点 510、527、801、840、873、946、972、1109、1123、1159、1169、1190、1208、1229、1250；多场景循环 499-511、515-528、1174-1191、1195-1209、1234-1251。
- **【问题】** `_fail` 只要 HTTP 状态或业务码与文档不一致且传入 `deviation`，就立即 `pytest.xfail`，不再断言 `success=false`/`data=null`，也不执行后面的 `_assert_failed_task`/`_assert_no_tasks`；多场景循环在第一个偏差处终止，后续场景根本没跑。[requirements/reviews/REQ-001-code-review.md:31](../../requirements/reviews/REQ-001-code-review.md#L31) 还声称已改成“偏差形态白名单”，但当前代码里没有这个白名单。
- **【为什么】** `xfail` 是“预期失败”不是“免检”；它会把新回归、畸形响应、未执行的数据库断言都变成“黄色通过”。多场景循环还会让一个偏差遮蔽其余 AC，违反三层断言和测试可追溯性。
- **【修复话术】**
  > 请重写 `_fail`：先校验拒绝形态白名单（HTTP 200/500、`code ∈ {400,500,"null"}`、`success=false`、`data=null`、`msg` 非空），不匹配立即硬失败；把 DB 断言从 `_fail` 之后移到独立步骤，保证无论是否 xfail 都执行；把 `test_strategy_invalid`、`test_selection_entry_missing_or_invalid_vir`、`test_empty_strings`、`test_invalid_enum`、`test_package_code_dup`、`test_partial_zero`、`test_negative_and_low`、`test_qty_invalid`、`test_carrier_not_exist` 全部改为 `pytest.mark.parametrize` 的独立实例；`pytest.xfail` 只在所有非 AC 断言完成后调用，并在 `pytest.ini` 增加 `xfail_strict = true`。验收：人为让接口返回 HTTP 404 或 `success=true` 时必须 FAIL；junit 中每个场景都是独立实例。

#### P4【测试理论】诊断脚本留在 tests 且必定失败

- **【严重度】** 🔴
- **【定位】** [tests/ui/test_zz_diag_sku_dialog.py:1-138](../../tests/ui/test_zz_diag_sku_dialog.py#L1-L138)，第 138 行 `raise AssertionError`；`pytest --collect-only` 已确认它被收集；[项目目录说明.md:84](../../项目目录说明.md#L84) 自己标注“临时诊断脚本”。
- **【问题】** 默认全量运行会真实创建订单、打开 SKU 弹窗、轮询 150 秒，最后故意抛断言失败，导致套件永久红。
- **【为什么】** 测试套件必须是可判定门禁；诊断脚本属于工具，不属于 `tests/`。这是最直接的“看着能跑但一跑全红”的隐患。
- **【修复话术】**
  > 请删除 `tests/ui/test_zz_diag_sku_dialog.py`，或移到 `tools/diagnostics/` 并改名不以 `test_` 开头；同时清理 `reports/diag_sku_dialog.png` 等未跟踪产物。验收：`pytest --collect-only` 不再出现 `test_diag_sku_dialog`，全量套件不再因诊断脚本失败。

#### P5【fixture 设计】DB 连接失败静默 skip，仍会形成“全跳过=绿”

- **【严重度】** 🔴
- **【定位】** [tests/conftest.py:214-234](../../tests/conftest.py#L214-L234)（`db` fixture 的 `pytest.skip`）；[tests/api/test_quote_price_sync.py:32-42](../../tests/api/test_quote_price_sync.py#L32-L42)（`require_quote_db` 只校验配置/密码，不校验连通性）；[tests/ui/test_manual_order_quote_calc.py](../../tests/ui/test_manual_order_quote_calc.py) 没有同等守卫。
- **【问题】** 配置和密码存在但 DB 主机不可达时，`db` fixture 逐条 skip；API 模块的 `require_quote_db` 仍然通过，UI 的 5 表断言用例也会整条 skip，pytest 退出码为 0。
- **【为什么】** P0 用例依赖 DB 断言，跳过等于未验证；`REQ-001-code-review` 里的 H-2 只修了一半。这是典型的“全部跳过仍算通过”。
- **【修复话术】**
  > 请在 `tests/conftest.py` 的 `db` fixture 初始化时执行 `SELECT 1`，失败直接 `pytest.fail`（仅非 DB 模块保留 skip）；在 `tests/ui/conftest.py` 为 `test_manual_order_quote_calc` 所在模块增加同款 session autouse 守卫；在 CI 增加 P0 模块 skip 比例阈值（P0 模块 skip>0 即失败）。验收：停掉 DB 或无 `TEST_DB_PASSWORD` 时跑 `pytest tests/api` 必须非 0 退出。

#### P6【配置管理】多环境只有 `services` 是环境化的，且没有 prod 写保护

- **【严重度】** 🔴
- **【定位】** [config/base.yaml:12-27](../../config/base.yaml#L12-L27)（`services.<module>.<env>`）；[config/env.yaml:11-31](../../config/env.yaml#L11-L31)（`ui_base_url`/`credentials.ui` 全局）；[config/env.yaml:76-84](../../config/env.yaml#L76-L84)（`database` 全局）；[config/env.yaml:43-95](../../config/env.yaml#L43-L95)（`address_validation`/`manual_order_quote` 全局）。
- **【问题】** 切 `env` 只改服务地址；UI 地址、数据库、凭据、业务参数仍是单值。切到 staging 会出现“API 指向 staging、UI 仍指向 dev、DB 仍是 dev”的混合运行；填了 prod 也没有任何写操作保护。
- **【为什么】** 多环境配置必须原子切换；跨环境数据污染比用例失败更严重。API/UI 用例会创建真实订单和计费任务，不能靠人工记忆“别在 prod 跑”。
- **【修复话术】**
  > 请把配置重构为 `environments.<env>` profile：`services`、`ui_base_url`、`database`、`credentials_env`、`report.suites` 全部挂在同一 profile 下；`get_config()` 解析 `env` 后校验所有目标属于同一环境；增加 `allow_write_envs: [local, dev, staging]`，`env=prod` 或未显式 `ALLOW_DESTRUCTIVE_TESTS=1` 时拒绝执行写操作类用例（在 `pytest_collection_modifyitems` 中 fail 或 skip）。验收：`env=staging` 时所有 URL/DB/凭据同源；prod 配置下 `pytest tests` 不会发起写请求。

#### P7【异常与容错】0109 拦截查询可能假阴性

- **【严重度】** 🔴
- **【定位】** [pages/intercept_order_page.py:35-44](../../pages/intercept_order_page.py#L35-L44)（`rows(limit=50)` + `find_by_erp_order_id`）；[pages/base_page.py:91-114](../../pages/base_page.py#L91-L114)（`search_keywords` 吞掉 store 加载超时）；[tests/ui/test_manual_order_quote_calc.py:132-141](../../tests/ui/test_manual_order_quote_calc.py#L132-L141)。
- **【问题】** `find_by_erp_order_id` 返回 `None` 依赖关键字查询真的生效且结果在前 50 行；如果 store 加载超时被吞掉、查询条件未生效，它读到的是当前列表前 50 行，找不到目标就返回 `None`，用例断言“未拦截”从而通过。
- **【为什么】** 关键业务断言的反向结果（未命中）必须证明查询实际执行，否则就是空断言/假通过。
- **【修复话术】**
  > 请让 `search_keywords` 在 store 加载超时或关键字未反映到查询条件时抛 `AssertionError`；`find_by_erp_order_id` 在返回 `None` 前断言 store 已加载完成、关键字过滤生效，并取消 50 行上限或遍历 store 全量；更稳的做法是 0109 同步用只读 DB 查询复核。验收：人为让查询不生效/返回空时必须失败，不能通过。

---

### 🟡 中等

#### P8【日志与报告】失败时没有请求/响应附件、日志、UI 截图，Allure 只是名义依赖

- **【严重度】** 🟡
- **【定位】** [utils/logger.py:1-34](../../utils/logger.py#L1-L34)（`get_logger` 无任何调用）；[tests/api/test_quote_price_sync.py:53-58](../../tests/api/test_quote_price_sync.py#L53-L58)（`_post` 无请求日志）；[pytest.ini:4](../../pytest.ini#L4)（无截图/Allure 选项）；[requirements.txt:1-2](../../requirements.txt#L1-L2)（装了 allure 但没有 `--alluredir`、`allure.step`、`allure.attach`）；[.github/workflows/ci.yml:44-49](../../.github/workflows/ci.yml#L44-L49)（只生成 pytest-html）。
- **【问题】** API 失败只有断言消息里的响应体，没有请求体/耗时；UI 失败没有截图或 trace；Allure 没有接入，`utils/logger.py` 是死代码。
- **【为什么】** 报告必须能定位到具体接口、请求体、响应体和页面状态，否则失败只能靠复跑。维度 9 的核心不是“有没有报告”，而是“失败时能不能定位”。
- **【修复话术】**
  > 请在 `tests/conftest.py` 增加 `pytest_runtest_makereport` hook：失败时若有 `page` fixture 则 `page.screenshot(path=..., full_page=True)` 并 attach 到 Allure；对 API 响应统一 attach `request.method/url/body/headers` 与 `response.status/body`（脱敏 password/token）；让 `BaseApiClient` 用 `logging.getLogger("api")` 记录请求耗时/状态；在 CI 命令增加 `--alluredir=reports/allure-results` 并生成 Allure 报告。验收：任意一条 API/UI 失败在报告中能看到完整请求响应和截图。

#### P9【fixture 设计】UI 层覆盖 `browser_context_args` 时丢弃 CLI 参数，且每用例重新登录

- **【严重度】** 🟡
- **【定位】** [tests/ui/conftest.py:14-20](../../tests/ui/conftest.py#L14-L20)（`def browser_context_args(ui_base_url)` 没有接收原 fixture）；[tests/ui/conftest.py:31-49](../../tests/ui/conftest.py#L31-L49)（`logged_in_page` 是 function scope）；[tests/ui/conftest.py:23-28](../../tests/ui/conftest.py#L23-L28)（凭据缺失 skip）。
- **【问题】** pytest-playwright 传入的 `browser_context_args` 被整份替换，`--device`/locale/proxy 等参数丢失；每条 UI 用例都重新登录；凭据缺失时 skip 而不是 fail。
- **【为什么】** fixture 覆盖应保留框架能力，并按成本选择 scope；凭据缺失在 UI 模块应 fail-fast，避免“跳过=通过”。
- **【修复话术】**
  > 请把 `tests/ui/conftest.py` 改为 `def browser_context_args(browser_context_args, ui_base_url): return {**browser_context_args, "base_url": ui_base_url, "viewport": ...}`；用 Playwright `storage_state` 做一次 session 级登录，`logged_in_page` 复用已认证 context/page；`ui_credentials` 缺失改为 `pytest.fail`（或模块级 autouse 守卫），仅显式离线模式才 skip。验收：`--device` 参数生效；3 条 UI 用例只登录 1 次。

#### P10【POM 分层】生成 id、固定等待、store 直写、首行竞态

- **【严重度】** 🟡
- **【定位】** [pages/manual_order_page.py:34-40](../../pages/manual_order_page.py#L34-L40)（`#tab-1029` 等 ExtJS 生成 id）；[pages/manual_order_page.py:142-174](../../pages/manual_order_page.py#L142-L174)（`set_first_line` 直接写 store）；[pages/base_page.py:35-58](../../pages/base_page.py#L35-L58)、[pages/base_page.py:91-114](../../pages/base_page.py#L91-L114)（大量 `wait_for_timeout`）；[pages/manual_order_page.py:186-198](../../pages/manual_order_page.py#L186-L198)（审核选第一行）；[tests/ui/test_manual_order_quote_calc.py:117-129](../../tests/ui/test_manual_order_quote_calc.py#L117-L129)。
- **【问题】** POM 依赖 ExtJS 生成 id 和固定 sleep；`set_first_line` 绕过真实单元格编辑；审核/断言依赖“列表第一行”，共享环境有并发写入时会选错单。
- **【为什么】** POM 的元素定位应稳定、操作应走用户路径；固定 sleep 是 flaky 的温床；共享环境不能假设列表顺序。
- **【修复话术】**
  > 请把生成 id 改为 name/role/文本定位（保留 grid id 时集中到常量并注明来源）；用 `expect`/`wait_for_function` 替代 `wait_for_timeout`；`set_first_line` 改为双击单元格+键盘输入的 Playwright 路径，若必须保留 store 写入需在注释标记技术债并加 UI 回读断言；`submit_audit` 改为按刚创建的单号定位行，而不是第一行。验收：连续跑 10 次 UI 用例不因顺序/等待失败。

#### P11【数据驱动】硬编码测试数据/超时，且数据与用例未解耦

- **【严重度】** 🟡
- **【定位】** [tests/api/test_quote_price_sync.py:160-197](../../tests/api/test_quote_price_sync.py#L160-L197)（`TESTSO`/`SAC`/`QTP` 写死）；[tests/api/test_quote_price_sync.py:287-299](../../tests/api/test_quote_price_sync.py#L287-L299)、[311-332](../../tests/api/test_quote_price_sync.py#L311-L332)（10s/3s/0.25/0.3 写死）；[config/lsp_quote/price_sync.yaml:49-52](../../config/lsp_quote/price_sync.yaml#L49-L52)（`test_data` 已定义但代码未用）；[pages/manual_order_page.py:20-30](../../pages/manual_order_page.py#L20-L30)（`ShipInfo` 地址默认值在 POM）；[tests/ui/test_manual_order_quote_calc.py:99-144](../../tests/ui/test_manual_order_quote_calc.py#L99-L144)（订单类型/平台/备注/30+60 秒 sleep）。
- **【问题】** 配置里已有前缀、包数上限、轮询延迟，但代码仍写死 `TESTSO`/`SAC`、轮询超时、UI 下单数据；43 条用例的场景（包名/重量/地址）散落在 Python 元组，没有参数化表。
- **【为什么】** 违反仓库“禁止硬编码”约定；环境快慢不同会导致误判；数据与用例耦合使新增场景必须改代码。
- **【修复话术】**
  > 请把 `orderCode/requestId/packageCode` 前缀、轮询 timeout/interval、UI 下单数据（`ShipInfo`/订单类型/平台/备注）迁到 `config/lsp_quote/price_sync.yaml` 或 `data/lsp_quote/*.json`，经 `load_json`/`quote_config` 读取；把 30/60 秒固定 sleep 改为对 0109/0801 的轮询；把 43 条用例的场景参数表放进 JSON/YAML 并用 `pytest.mark.parametrize` 驱动。验收：`grep` 不得在 `tests/pages` 命中 `TESTSO`/`SAC` 等字面量（配置与断言消息除外）。

#### P12【接口间数据传递】API 层没有承载“上一个响应→下一个入参”的模式

- **【严重度】** 🟡
- **【定位】** [tests/api/conftest.py:34-51](../../tests/api/conftest.py#L34-L51)（只有 `quote_client`，无 context/state）；[tests/api/test_quote_price_sync.py](../../tests/api/test_quote_price_sync.py)（全部单接口自造 payload）；[tests/ui/test_manual_order_quote_calc.py:128-152](../../tests/ui/test_manual_order_quote_calc.py#L128-L152)（UI→0109→0801→DB 链路）。
- **【问题】** 当前 API 层没有显式的 `api_context`/token fixture，所有用例各自生成 `requestId`/`orderCode`；如果下一需求是多接口 E2E，只能把 ID 搬运逻辑复制到每条用例。框架里真正存在的链路只有 UI→DB。
- **【为什么】** 接口 E2E 的关键是显式数据传递与步骤定位；缺少承载层会退化成孤立单接口测试。当前 REQ-001 不需要多接口，但架构没有为下一模块留下扩展点。
- **【修复话术】**
  > 请增加 `api_context` fixture：封装 session/client、`request_id`/`order_code` 生成器、`last_response` 缓存和统一断言辅助；为多接口场景提供 `create→query` 的 step 函数并用 Allure step 记录；当前 quote 用例改为从 context 取 `requestId`/`orderCode`，不要在测试内重复生成。验收：新增一条双接口链路时只改 context/fixture 和一条用例，不改 client。

#### P13【可维护性】死代码、重复抽象、未引用配置

- **【严重度】** 🟡
- **【定位】** [api_clients/address_client.py](../../api_clients/address_client.py) 与 [api_clients/lsp_backend/address_client.py](../../api_clients/lsp_backend/address_client.py) 完全相同；[utils/api_assertions.py](../../utils/api_assertions.py) 无调用；[utils/db.py](../../utils/db.py) 无调用；[utils/logger.py](../../utils/logger.py) 无调用；[tests/conftest.py:179-211](../../tests/conftest.py#L179-L211) 又实现了一套 `DatabaseClient`；[config/lsp_backend/address_validation.yaml](../../config/lsp_backend/address_validation.yaml)、[config/lsp_booking/booking.yaml](../../config/lsp_booking/booking.yaml)、[config/lsp_quote/pricing.yaml](../../config/lsp_quote/pricing.yaml) 及 carrier_a/b 配置无测试引用；[config/lsp_quote/price_sync.yaml:22](../../config/lsp_quote/price_sync.yaml#L22)、[46](../../config/lsp_quote/price_sync.yaml#L46)、[49-52](../../config/lsp_quote/price_sync.yaml#L49-L52) 的 `calc_mode`/`warehouses`/`test_data` 未被使用。
- **【问题】** 新成员无法判断哪套 AddressClient、哪套 DB 封装是标准；`utils/` 几乎全是死代码；多组配置是“看起来有模块能力”的空壳。
- **【为什么】** 死代码增加维护和误用成本，违反单一扩展点/开闭原则；配置与代码不一致会让读者以为能力已落地。
- **【修复话术】**
  > 请统一 AddressClient 路径（保留 `api_clients/lsp_backend/address_client.py`，删除根级副本）；把 `DatabaseClient` 收敛到 `utils/db.py`，`conftest` 只做 fixture 装配；接入 `utils/logger.py`（见 P8）或删除；删除未使用的 `utils/api_assertions.py` 或补 address 测试后再启用；归档/删除无引用的 config 模块与 `price_sync` 未使用键；同步更新 `项目目录说明.md`。验收：全仓搜索每个类/配置键都有明确调用方。

#### P14【日志与报告/可维护性】报告地址会指错，UI 用例无法回写

- **【严重度】** 🟡
- **【定位】** [tests/ui/test_create_manual_order.py:12](../../tests/ui/test_create_manual_order.py#L12)、[tests/ui/test_manual_order_quote_calc.py:97](../../tests/ui/test_manual_order_quote_calc.py#L97)、[tests/ui/test_example_home.py:8](../../tests/ui/test_example_home.py#L8) 无 `# case_id`；[config/base.yaml:31-35](../../config/base.yaml#L31-L35) 只注册 `test_address_validate`；[scripts/export_test_report.py:757-799](../../scripts/export_test_report.py#L757-L799) 在模块未匹配时回退 `api_base_url`；[scripts/export_test_report.py:515-560](../../scripts/export_test_report.py#L515-L560) 只发现 `.xlsx`；[testcases/lsp_quote/price_sync.yaml](../../testcases/lsp_quote/price_sync.yaml) 是 YAML。
- **【问题】** UI 用例没有 case_id，导出报告归为“未登记”；`report.suites` 没有 `test_quote_price_sync` 映射，Excel 报告会回退到 `api_base_url`（13109），而 quote 实际服务是 `services.lsp_quote.dev`（13100），报告地址写错；用例清单是 YAML，但回写器只找 xlsx，无法回写。
- **【为什么】** 追溯链断裂会让报告“看起来有结论”但无法回到用例/AC；错误的环境地址会误导缺陷定位。
- **【修复话术】**
  > 请给每个 UI `def test_*` 第一行加 `# case_id`（与 testcases YAML/Excel 一致）；在 `config/base.yaml` 的 `report.suites` 增加 `test_quote_price_sync: {module: lsp_quote, feature: price_sync}`，并让 `resolve_target` 在模块缺失时不要静默回退 `api_base_url`，而是报错或标注“未知”；统一用例资产格式：要么把 `testcases/*.yaml` 生成 xlsx，要么让导出器支持 YAML 回写。验收：Excel 报告接口地址为 `services.lsp_quote.dev + /quote/price_sync`；UI 用例不再出现在“未登记”页。

#### P15【CI/CD】只有离线 demo 冒烟，无真实 SUT job、通知、定时任务

- **【严重度】** 🟡
- **【定位】** [.github/workflows/ci.yml:10-16](../../.github/workflows/ci.yml#L10-L16)（明确只做离线验证）；[.github/workflows/ci.yml:44-49](../../.github/workflows/ci.yml#L44-L49)（只跑 `test_example_home`）；[.github/workflows/ci.yml:51-67](../../.github/workflows/ci.yml#L51-L67)（只挡“0 执行”）；仓库内无 `Jenkinsfile` / `.gitlab-ci.yml`；[scripts/export_test_report.py:5](../../scripts/export_test_report.py#L5) 已移除飞书推送。
- **【问题】** 真实 API/UI 回归被排除在 CI 外，只跑 1 条 demo；没有失败通知、没有定时夜间任务、没有 Allure 发布；`effective execution` 只要求 executed>0，挡不住大面积 skip。若实际 CI 在 Jenkins/GitLab，其配置不在仓库，无法审计。
- **【为什么】** CI 是质量门禁；只跑 demo 会给出错误绿灯；失败不通知等于没有闭环。
- **【修复话术】**
  > 请增加 self-hosted job（能访问 `192.168.x`）执行 `pytest tests/api` 与 `pytest tests/ui -m "regression and not smoke"`，注入 `TEST_DB_PASSWORD`/`UI_USERNAME`/`UI_PASSWORD`，上传 junit/html/allure-results；在 Jenkins/GitLab/GitHub 的 post/failure 阶段配置通知；增加 nightly schedule；把 effective execution 改为按 P0/模块的 skip 比例阈值。若实际使用 Jenkins/GitLab，请把 pipeline 文件入库。验收：任一 P0 API/UI 失败时 pipeline 红且通知到人。

#### P16【目录结构/VCS】REQ-001 交付物未入库，生成物反而被跟踪

- **【严重度】** 🟡
- **【定位】** `git status`：`tests/api/test_quote_price_sync.py`、`api_clients/lsp_quote/price_sync_client.py`、`config/lsp_quote/price_sync.yaml`、`data/lsp_quote/`、`testcases/`、`requirements/` 全部为 `??`；`git ls-files | wc -l` 仅 60；[reports/index.html](../../reports/index.html)、[reports/junit.xml](../../reports/junit.xml)、[report.html](../../report.html) 被跟踪；[.gitignore:1-17](../../.gitignore#L1-L17) 未忽略这些生成物；[CLAUDE.md:69](../../CLAUDE.md#L69) 却写“reports/ 生成物除 .gitkeep 外 git-ignored”；`knowledge` 子模块为 dirty。
- **【问题】** 当前唯一的真实 API 套件与配置/夹具/用例都没进版本库，CI 和同事无法复现；同时 1.3MB 的 `reports/index.html`、junit、截图却被提交。
- **【为什么】** 主干可复现是 CI/CD 的前提；生成物入库造成 diff 噪音，并可能泄漏内部地址/失败信息。
- **【修复话术】**
  > 请 `git add` 并提交 REQ-001 的源码/配置/夹具/用例（排除 `.env`、`config/env.yaml` 中的明文凭据、`reports/` 生成物）；把 `reports/*.html`、`reports/*.xml`、`reports/*.png`、`report.html` 加入 `.gitignore` 并 `git rm --cached`；确认 `knowledge` 子模块指针已提交。验收：fresh clone 后 `pytest --collect-only` 能收集 53 个实例，`git status` 干净。

#### P17【依赖管理】依赖面过大，关键版本未锁

- **【严重度】** 🟡
- **【定位】** [requirements.txt:13-14](../../requirements.txt#L13-L14)（pandas/numpy）、[requirements.txt:34](../../requirements.txt#L34)（robotframework）、[requirements.txt:17-27](../../requirements.txt#L17-L27)（OCR/PDF/docx 等）；[requirements.txt:40-41](../../requirements.txt#L40-L41) 的 `playwright`/`pytest-playwright` 未锁版本；[requirements.txt:32](../../requirements.txt#L32) 的 `python-dotenv` 未使用；[CLAUDE.md:25-34](../../CLAUDE.md#L25-L34) 的 setup 未说明 `TEST_DB_PASSWORD`。
- **【问题】** 测试框架依赖里混入大量未 import 的工具包；Playwright 与 pytest-playwright 不锁版本；DB 密码环境变量没有写进 setup，`.env` 存在但不会自动加载。
- **【为什么】** 依赖面越大，安装越慢、漏洞越多、复现越差；未锁浏览器驱动版本会导致“本机能跑 CI 不能跑”。
- **【修复话术】**
  > 请拆分 `requirements-test.txt`（pytest/playwright/requests/pymysql/openpyxl）与 `requirements-tools.txt`（技能/OCR/PDF 工具），删除框架未 import 的包；锁定 `playwright==x.y.z` 与 `pytest-playwright==x.y.z` 到已验证版本；在 `CLAUDE.md`/README 写明 `TEST_DB_PASSWORD` 与 `UI_USERNAME`/`UI_PASSWORD` 的注入方式；若保留 `python-dotenv`，在 `conftest` 启动时 `load_dotenv()` 并在缺失时 fail-fast。验收：`pip install -r requirements-test.txt` 后 `pytest --collect-only` 通过。

#### P18【配置管理】配置加载路径过多，`api_base_url` 与 `services` 双源

- **【严重度】** 🟡
- **【定位】** [config/config_loader.py:123-173](../../config/config_loader.py#L123-L173)（`carrier/`、`carriers/`、`<module>/<carrier>/<version>` 五种查找路径）；[config/config_loader.py:35-37](../../config/config_loader.py#L35-L37)（legacy env）；[config/env.yaml:19](../../config/env.yaml#L19) 与 [config/base.yaml:12-27](../../config/base.yaml#L12-L27) 同时存在 `api_base_url`/`services`；[tests/conftest.py:142-145](../../tests/conftest.py#L142-L145) 仍用 `api_base_url`。
- **【问题】** 同一环境地址有多个真值，承运商配置有五种可能布局；本次报告地址错误就是双源漂移的直接后果。
- **【为什么】** 配置加载路径越多，行为越不可预测；双源配置必然漂移。
- **【修复话术】**
  > 请把承运商配置固定为单一布局（建议 `config/<module>/carriers/<carrier>/<version>.yaml`），删除兼容分支；删除 `api_base_url` 及其 fixture，所有服务地址统一 `get_service_url(module)`；`env.yaml` 只保留本机差异，公共定义回 `base.yaml`；`report.suites` 按模块注册。验收：`grep api_base_url` 仅剩兼容注释或为空；配置加载路径唯一。

#### P19【可维护性】测试数据只写不清理，共享 dev 会累积

- **【严重度】** 🟡
- **【定位】** [config/lsp_quote/price_sync.yaml:54-69](../../config/lsp_quote/price_sync.yaml#L54-L69)（清理 SQL 仅为注释）；[tests/api/test_quote_price_sync.py](../../tests/api/test_quote_price_sync.py) 每次运行写入 `lsp_quote_task` 及 4 张子表；[tests/ui/test_manual_order_quote_calc.py](../../tests/ui/test_manual_order_quote_calc.py) 每次创建手工单；[tests/api/test_quote_price_sync.py:1364-1368](../../tests/api/test_quote_price_sync.py#L1364-L1368) 的 `test_cleanup_scaffold` 是 skip。
- **【问题】** API/UI 运行不断写入共享 dev，但没有自动清理 fixture 或定时任务；清理 SQL 只存在于配置注释里。
- **【为什么】** 共享数据累积会污染查询、拖慢库、让“列表第一行”断言不稳定；测试应可重复且自清理。
- **【修复话术】**
  > 请增加 session 级 cleanup fixture（仅 local/dev/staging 生效）：suite 结束后按 `order_code LIKE 'TESTSO%'` 和本次 UI 订单号删除 5 张表；或提供 Jenkins/GitLab 定时清理 job 调用配置中的 SQL；在代码中启用 `test_data.order_code_prefix`，禁止测试内写死。验收：连续跑两次全量后 TESTSO 行数回到基线；prod 下 cleanup 禁止执行。

#### P20【测试理论】UI E2E 过长、固定 sleep、无步骤定位

- **【严重度】** 🟡
- **【定位】** [tests/ui/test_manual_order_quote_calc.py:97-152](../../tests/ui/test_manual_order_quote_calc.py#L97-L152)（152 行串行覆盖下单/审核/拦截/出库/5 表断言）；[tests/ui/test_manual_order_quote_calc.py:133-144](../../tests/ui/test_manual_order_quote_calc.py#L133-L144)（固定 sleep 30+60 秒）；[config/env.yaml:90-95](../../config/env.yaml#L90-L95)（延迟配置）；[pytest.ini:1-4](../../pytest.ini#L1-L4) 无全局超时。
- **【问题】** 一条用例串行覆盖整条 E2E，失败时无法知道卡在哪一步；固定 sleep 浪费时间且掩盖慢查询；没有全局限时。
- **【为什么】** E2E 应做精、可观测；长流程需要 step 化和每步证据；固定 sleep 是 flaky 的温床。
- **【修复话术】**
  > 请把 `test_manual_order_quote_calc` 拆成 4 个可独立重跑的 step（下单/拦截/出库/DB），用 Allure step 或 pytest 阶段输出记录每步耗时与结果；把 intercept 检查改为轮询（同 `wait_for_status`），只在必要时等待；接入 P8 的失败截图 hook，并在 CI job 设置超时。验收：失败报告能定位到具体 step；无固定 30/60 sleep。

---

### 🔵 建议

#### P21【安全】项目级 AI 配置权限过宽

- **【严重度】** 🔵
- **【定位】** [settings.json](../../settings.json)（`defaultMode: "acceptEdits"`；allow 列表含 `Bash(curl *)`、`Bash(wget *)`、`Bash(python3 *)`、`Bash(find *)`、全量 `Read` 等）。
- **【问题】** 若该文件被 Claude Code 当作项目配置读取，等于给自动化代理过大的外联和任意 Python 执行权限。
- **【为什么】** 测试仓库里有内部地址和凭据，代理权限过宽会增加泄漏风险；配置应遵循最小权限。
- **【修复话术】**
  > 请将 `settings.json` 放到 `.claude/settings.json`（若确实要作为项目配置），并收紧：移除 `curl`/`wget` 通配 allow，`python3 *` 限定为 pytest/scripts，`acceptEdits` 改回默认询问；保留现有 deny 列表。验收：`/permissions` 中无宽泛 Bash 允许项。

#### P22【可维护性】框架自身没有 meta-test，核心脚本单文件过大

- **【严重度】** 🔵
- **【定位】** [scripts/export_test_report.py](../../scripts/export_test_report.py)（1515 行）；[tests/api/test_quote_price_sync.py](../../tests/api/test_quote_price_sync.py)（1449 行）；没有针对 `config_loader`/报告导出的单元测试；CI 无 lint/coverage。
- **【问题】** 配置加载、Excel 导出等框架能力只能靠全量运行验证；新增 quote 场景要同时改 client/config/data/test/conftest/用例表多处。
- **【为什么】** 框架自身也需要回归保护；千行单文件让评审和并行开发困难，违反开闭原则。
- **【修复话术】**
  > 请把 `export_test_report.py` 拆成 junit 解析/用例索引/Excel 写出三个模块，并为纯函数加 `tests/meta/` 单测；把 `test_quote_price_sync.py` 按域拆到 `tests/api/quote/` 多个文件并共享 fixture；在 CI 增加 `ruff` 与 `scripts/export_test_report.py --help`/空 junit 的 smoke。验收：新增一个 quote 场景只改 data + 一个 test 函数，不改 client。

---

## 3. 总评

**当前成熟度：6 / 10。**

**做得好的部分**：

- 三层断言与 DB 反算做得扎实：金额从 `lsp_carrier_rate` 反算，没有写死期望金额（[test_quote_price_sync.py:231-278](../../tests/api/test_quote_price_sync.py#L231-L278)）。
- API client 保持 transport-only，Page Object/BasePage/Test 分层清楚；fixture 资源释放（server shutdown、client close、db close）基本到位。
- 配置深度合并、`services.<module>.<env>`、strict markers、API 环境 fail-fast、CI 的“全 skip 不算通过”检查，说明已经有工程化意识。
- API 43 条 / UI 3 条，符合“接口做厚、UI 做精”的方向。

**扣分主要来自**：

- 安全与默认目标：明文凭据、默认 dev、多环境混合、无 prod 保护。
- 假绿通道：`xfail` 免检、DB 连接失败 skip、0109 查询假阴性。
- 可观测性与可复现：无请求/响应附件、无截图、Allure 未接入、交付物未入库、CI 只跑 demo。

**最该优先修的 3 件事**：

1. **收口配置与安全**（P1/P2/P6）：凭据出库、默认离线、`environments.<env>` 原子切换、prod 写保护。
2. **堵住假绿**（P3/P5/P7，顺手删 P4）：`xfail` 白名单且不跳过 DB/多场景；DB 不可达 fail-fast；0109 查询证明已生效；删除必失败的诊断用例。
3. **建立失败证据链与真实 CI**（P8/P15/P16）：请求/响应/截图/Allure 附件；self-hosted 真实 SUT job、失败通知、定时任务；提交未入库的 REQ-001 交付物并清理生成物。

---

## 附录：补充材料清单

如果以下内容在仓库外，补充后可继续补审对应维度：

- Jenkins/GitLab 流水线定义（补审维度 11：无人值守、通知、产物归档）
- Apifox/OpenAPI 契约文件（补审维度 5：契约测试与接口间数据传递）
- 最近一次 CI 运行日志与失败通知记录（补审维度 9/11：失败定位与闭环）
- `.env` 的实际键名（不读取值，仅确认 `TEST_DB_PASSWORD` 等注入是否完整）
