# Skill 使用指南（qa-skills）

- **适用项目**：`d:\ai-test-framework`
- **更新日期**：2026-11-30
- **技能来源**：`.claude/skills`（公共库 `qa-skills` 的 git submodule）
- **唯一入口**：`test-workflow`

> 本文中的 `REQ-004` 是示例需求号，实际使用时替换成你的真实需求号。

---

## 1. 使用前提

在项目根目录打开 Claude Code，先确认技能库挂载正常：

```bash
cd <项目根>
git submodule update --init --recursive
python scripts/check_skills.py
```

预期输出类似：

```text
OK: 12 project skill(s) validated
user-level skills checked: 0 (no name collision)
```

如果准备跑 API/UI 用例，先确认：

- `config/env.yaml` 的目标环境正确
- `TEST_DB_PASSWORD` 已注入（DB 断言需要）
- UI 用例需要 `UI_USERNAME` / `UI_PASSWORD`
- 当前工作区没有对 `.claude/skills` 的本地修改

```bash
git -C .claude/skills status --porcelain
# 必须为空
```

---

## 2. 核心约定

1. **只使用 `.claude/skills` 里的技能**，不要调用 `~/.claude/skills/testcase-*` 的个人旧版。
2. **全流程从 `test-workflow` 进**；单阶段任务才直接调用具体技能。
3. **Skill 不写回技能目录**；产物统一落在项目侧目录。
4. **不要在项目里直接修改 `.claude/skills`**；需要改技能时，在 `qa-skills` 工作副本改，走 PR + tag，再更新 submodule。

技能路由：

| 任务 | Skill |
|---|---|
| 全流程编排 | `test-workflow` |
| 需求补全 / 评审 / 拆分 | `requirement-enrichment` / `review-requirements` / `split-requirements` |
| 用例设计 / 用例评审 | `design-testcases` / `review-testcases` |
| 脚本生成 / 代码评审 | `test-script` / `code-review` |
| 执行 / 报告 / 缺陷 | `run-tests` / `test-report` / `bug-analysis` |
| 手工单全链路 | `manual-order-quote-flow` |

---

## 3. 例子：REQ-004 全流程

### 第 0 步：准备需求文档

把需求原文或补全后的文档放到：

```text
requirements/docs/REQ-004_carrier_x.md
```

如果是 OpenAPI/Swagger，直接准备 JSON 文件即可。

### 第 1 步：启动全流程

在 Claude Code 里输入：

```text
/test-workflow 需求 REQ-004：新增承运商 X 报价，需求文档在 requirements/docs/REQ-004_carrier_x.md
```

`test-workflow` 会按阶段推进，并在每个门禁停下等你确认，不会一口气跑到底。

大致阶段与产物：

| 阶段 | Skill | 主要产出 | 你要确认什么 |
|---|---|---|---|
| 1 需求补全 | `requirement-enrichment` | `requirements/docs/REQ-004_carrier_x.md`、`requirements/changes/REQ-004-pending.md` | 缺失项/Q 清单是否闭环 |
| 2 需求评审 | `review-requirements` | `requirements/reviews/REQ-004-review.md` | 门禁是否 pass/conditional-pass |
| 3 功能拆分 | `split-requirements` | `requirements/decomposition/REQ-004-AC-list.yaml` | AC 编号、验收口径 |
| 4 用例设计 | `design-testcases` | `reports/.skill-workspaces/<时间戳>/output/api_testcases_*.xlsx`，归档到 `testcases/` 或 `knowledge/` | 覆盖矩阵、边界矩阵 |
| 5 用例评审 | `review-testcases` | `requirements/reviews/REQ-004-testcase-review.md` | 无“高”级问题 |
| 6 脚本生成 | `test-script` | `api_clients/`、`data/`、`tests/api/test_*.py` | 用例-脚本映射表 |
| 7 代码评审 | `code-review` | 评审纪要与合并门禁 | 无“高”级问题、无假通过 |
| 8 执行 | `run-tests` | `reports/junit.xml`、`reports/report.html` | 失败归因 |
| 9 报告 | `test-report` | `reports/REQ-004-test-report-<时间>.md` | 数字与 junit 一致 |
| 10 缺陷 | `bug-analysis` | `reports/bugs/REQ-004-defects.md/.xlsx`，源 YAML 在 `testcases/REQ-004/bugs/` | 根因与证据链 |

### 第 2 步：门禁怎么交互

每个阶段结束时，Skill 会给出【产出】【门禁】【未闭环】【下一步】。例如：

```text
Claude：阶段 2 完成，产出 requirements/reviews/REQ-004-review.md
       门禁：conditional-pass，未闭环 Q-01、Q-02
你：Q-02 已确认，继续
Claude：进入阶段 3 ...
```

门禁不通过时要停住，先补需求/补用例/修脚本，不要跳过直接生成下游产物。

---

## 4. 例子：只做其中一个阶段

日常不一定每次走全流程，单阶段可以这样用。

### 只设计 API 用例

```text
/design-testcases 根据 requirements/decomposition/REQ-004-AC-list.yaml 设计 API 用例，
输出到 reports/.skill-workspaces，完成后归档到 testcases/
```

### 只评审用例

```text
/review-testcases 评审 testcases/REQ-004-TC-list.yaml，
输出 requirements/reviews/REQ-004-testcase-review.md
```

### 只生成脚本

```text
/test-script 把评审通过的 REQ-004 用例生成 pytest 接口脚本，
按 api_clients / data / tests/api 分层
```

### 只评审当前代码改动

```text
/code-review 评审当前 git diff，按 code-review 输出问题清单和合并门禁
```

它会检查分层、硬编码、三层断言、假通过、CI 可运行性，并给出“允许合并 / 有条件合并 / 拒绝合并”。

### 只跑 smoke 并出报告

```text
/run-tests 跑 smoke，生成 reports/junit.xml 和 reports/report.html
```

然后：

```text
/test-report 基于 reports/junit.xml 生成 REQ-004 的完整报告
```

### 只分析一条失败用例

```text
/bug-analysis 这条用例失败了，帮我归因并生成缺陷单：
<粘贴 case_id、traceback、请求、响应>
```

它会先判断是环境 / 数据 / 脚本 / 需求 / 真实缺陷，只有排除前四类才建议提缺陷。

### 手工单全链路

```text
/manual-order-quote-flow 创建一张手工订单，审核后检查 0109 是否拦截，
再查 0801 状态和 lsp_quote 计费表
```

该技能读取项目侧业务配置，不把订单参数写进公共库。

---

## 5. 产物落点

按当前 Skill 约定：

```text
requirements/docs/          需求原文/补全文档
requirements/changes/       缺失项与待确认清单
requirements/reviews/       需求/用例/代码/架构评审记录
requirements/decomposition/ AC 清单
testcases/                  用例清单、缺陷源 YAML
reports/.skill-workspaces/  design-testcases 过程工作区（已 gitignore）
reports/junit.xml           执行结果
reports/report.html         pytest-html
reports/REQ-...-test-report-*.md  测试报告
reports/bugs/               缺陷交付物
api_clients/                API 传输层
data/                       测试数据
tests/api/                  用例层
knowledge/Project-LspQuote/UR-*/  归档后的用例/报告
```

注意：

- `.claude/skills` 只读，**不要**把产物写回技能目录。
- `reports/.skill-workspaces/` 是过程目录，已加入 `.gitignore`；最终交付物归档到 `testcases/` 或 `knowledge/`。
- `reports/bugs/` 的入库策略由项目决定：要么归档到 `knowledge/` 后忽略，要么明确提交交付文件。

---

## 6. 日常只需要记住三条

```bash
git submodule update --init --recursive
python scripts/check_skills.py
```

然后在 Claude Code 里：

```text
/test-workflow
```

单阶段按需调用：

```text
/design-testcases
/review-testcases
/test-script
/code-review
/run-tests
/test-report
/bug-analysis
/manual-order-quote-flow
```

---

## 7. CI 的边界

- CI 只跑 `pytest` 时，**不会调用 Skill**。Skill 是 Claude Code 的指令集，不是 pytest 插件。
- 如果 CI 里也要让 Claude Code 做代码评审，先 checkout submodule，再显式执行 `/code-review`。
- GitHub Actions 已有 `submodules: recursive`；Jenkins/GitLab 需要：

```bash
git submodule update --init --recursive
```

GitLab 可设置：

```yaml
variables:
  GIT_SUBMODULE_STRATEGY: recursive
```

项目 CI 已有 `python scripts/check_skills.py` 步骤，用来防止技能库未初始化或被本地改动。

---

## 8. 常见问题

### Skill 找不到

```bash
git submodule status --recursive
git submodule update --init --recursive
python scripts/check_skills.py
ls .claude/skills/test-workflow/SKILL.md
```

确认 Claude Code 打开的是项目根目录，而不是某个子目录。

### 两套技能重名/行为不一致

```bash
python scripts/check_skills.py
```

如果提示用户级技能与项目级重名，先把用户级 `~/.claude/skills/testcase-*` 备份并移走，正式流程只用 `.claude/skills`。

### 产物落错地方

检查：

```bash
git check-ignore -v reports/.skill-workspaces/
```

以及 Skill 实际输出的 `<工作区>/output/`。最终交付物应归档到 `testcases/` 或 `knowledge/`，不要留在技能目录。

### 想改 Skill

不要在项目里直接改 `.claude/skills`。流程是：

```text
qa-skills 工作副本改 → PR → 打 tag → 项目 submodule checkout tag → 更新 CLAUDE.md 的 pinned version
```

---

## 9. 版本更新

```bash
git -C .claude/skills fetch --tags
git -C .claude/skills checkout <tag>
git add .claude/skills
```

然后把 `CLAUDE.md` 里的 `Pinned version` 改成对应 tag/commit，并运行：

```bash
python scripts/check_skills.py
```

---

## 10. 速查表

| 我想做什么 | 调用 | 主要产物 |
|---|---|---|
| 从需求走到报告 | `/test-workflow` | 各阶段产物 |
| 只补需求/评审/拆分 | `/requirement-enrichment` `/review-requirements` `/split-requirements` | `requirements/` |
| 只设计用例 | `/design-testcases` | 工作区 Excel + 归档 |
| 只评审用例 | `/review-testcases` | `requirements/reviews/REQ-*-testcase-review.md` |
| 只生成脚本 | `/test-script` | `api_clients/` `data/` `tests/api/` |
| 只评审代码 | `/code-review` | 评审纪要 + 合并门禁 |
| 只执行 | `/run-tests` | `reports/junit.xml` `reports/report.html` |
| 只出报告 | `/test-report` | `reports/REQ-*-test-report-*.md` |
| 只分析缺陷 | `/bug-analysis` | `reports/bugs/` + 源 YAML |
| 手工单全链路 | `/manual-order-quote-flow` | 0102/0109/0801/lsp_quote 校验结果 |
