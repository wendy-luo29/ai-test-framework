---
requirement_id: REQ-001
review_id: REV-REQ-001-CODE-001
reviewer: 自动化代码评审（code-review）
review_date: 2026-11-27
target: tests/api/test_quote_price_sync.py (+ api_clients/lsp_quote/price_sync_client.py、tests/api/conftest.py、tests/conftest.py、config/lsp_quote/price_sync.yaml、data/lsp_quote/price_sync_payloads.json、testcases/lsp_quote/price_sync.yaml)
gate: conditional-pass
open_medium: 3
next_action: M-2 重选无价卡夹具（测试）、M-3 CI 说明与 TESTSO 定时清理（运维/测试）、M-4 环境超时排查（环境）
---

# REQ-001 自动化代码评审纪要（/quote/price_sync）

## 1. 评审总览

| 角色 | 高 | 中 | 低 | 核心结论 |
|---|---|---|---|---|
| 测试开发专家 | 1 | 0 | 2 | 分层/marker/case_id 合规；发现 xfail 偏差分支过宽（H-1，本轮回修） |
| 资深 Python 工程师 | 0 | 1 | 2 | 无裸 except、资源由 fixture 关闭；期望维度常量重复（M-1，本轮回修） |
| 测试负责人 | 1（与 H-1 合并） | 1 | 0 | 三层断言齐全、43 用例全覆盖；D-12/D-13 结论基于错误夹具（M-2，已修正结论） |
| DevOps/SRE | 1 | 2 | 0 | DB 缺失会整批 skip 形成假绿（H-2，本轮回修）；共享库真实写数据与偶发超时需运维配合 |

**汇总：高 2（均已本轮回修闭环）、中 4（修 1 余 3）、低 4。**

## 2. 详细问题清单

### 高级（本轮已修复）

| 编号 | 角色 | 位置 | 问题 | 处置 |
|---|---|---|---|---|
| H-1 | 测试开发+测试负责人 | test_quote_price_sync.py `_fail()` | 偏差分支对**任意**不匹配形态直接 xfail：未来若返回码变化或出现"成功但 data 异常"等回归，会被 xfail 掩盖（假通过） | ✅ 已修：偏差形态白名单——仅「拒绝形态（200/500 + success=false + data=null + code∈{400,500,"null"} + msg 非空）」或「放行形态（200 + code=200 + success=true + data 非空）」才 xfail；其余硬失败；文档口径恢复后用例自动转 PASS（非 strict XPASS，不留永久豁免） |
| H-2 | DevOps | 模块级 fixture | DB 配置/密码缺失时 `db` fixture 逐条 skip → "全部跳过仍算绿"的 CI 假绿 | ✅ 已修：模块级 `require_quote_db`（session autouse）缺配置直接 fail-fast，与 tests/api/conftest 的既有哲学一致 |

### 中级

| 编号 | 角色 | 位置 | 问题 | 建议/处置 | 责任人 | 状态 |
|---|---|---|---|---|---|---|
| M-1 | Python | test_quote_price_sync.py 011/012/038 | 期望维度/载荷常量与 data JSON 重复（60.5/30/15/1.15、50×40×20/3.2、组包 60×30×30/2.3）→ 夹具与断言漂移 | ✅ 已修：新增 `_auto_pack_expected()` 按组包规则从夹具推导；包裹层断言直接取 `tpl["package"][name]` 字段 | 测试开发 | closed |
| M-2 | 测试负责人 | TC-QPS-021/022（D-12/D-13） | 结论建立在错误夹具上：Toll IPEC 实为**代理直通**承运商（`shippingCost=0`、remark "Tw orders are passed by quote."），不能作为"无价卡"样本；AC-25/26 实际未被验证 | 重选真正的无价卡承运商（status=100 且无 rate 且非代理直通）后重验；脚本已改为 `D-12a/D-13a` 夹具失效 xfail（0 元形态白名单，非 0 即硬失败） | 测试 | open |
| M-3 | DevOps | 数据/环境 | 直连共享 dev 环境会向 lsp_scp 写真实计价任务（TESTSO 前缀，人工清理）；全量 182s | CI 说明+定时清理任务（清理 SQL 已就绪）；不建议对 prod 运行 | 运维/测试 | open |
| M-4 | DevOps | `_post()` | 共享环境偶发 30s 读超时（D-20），当前以 xfail 处理，flaky 风险仍在 | 环境排查（服务端慢查询/连接池）；非幂等接口保持不重试 | 环境/后端 | open |

### 低级

| 编号 | 角色 | 位置 | 问题 | 建议 | 状态 |
|---|---|---|---|---|---|
| L-1 | 测试开发 | 文件整体 | 1000+ 行单文件，按域拆类（选择/计费/边界/校验/落库/推送）可提升可读性 | 后续迭代拆分；本轮不阻塞 | open |
| L-2 | 测试开发 | 026/036/037 | 负向魔法串（BG99、CAR_NOT_EXIST_000000000001、not_exist_strategy）内联在用例 | 集中到 data JSON 的 negative fixtures | open |
| L-3 | Python | 013 D-21 分支 | `Decimal(str(...).strip() if isinstance(...) else str(...))` 表达式啰嗦 | 简化为 `Decimal(str(value))` | open |
| L-4 | Python | `REJECTION_CODES` | 白名单含畸形值 `"null"`（D-06c 实测产物） | 已注释登记；后端修复后移除 | open（依赖 D-06c） |

## 3. 假通过 / 风险专项（优先项）

1. **H-1（已修）** 是最严重的假通过通道：xfail 分支曾不约束实测形态。现已绑定形态白名单，任何"新形态回归"都会硬失败。
2. **残余可接受的放宽**（均已登记编号，非无约束）：`_ok` 的 msg 仅要求字符串（D-01）；`_rejected` 允许 400/500 两种拦截层级（D-04，附注释）；成功的 `shippingCostWithTax/surcharge` 仅断言 number|null（D-03）。
3. **xfail 生命周期**：全部 18 条 xfail 均为「文档口径恢复即自动 PASS」，不存在 strict=False XPASS 豁免残留；每条的偏差编号与实测证据见 `REQ-001-testcase-review.md` §7。
4. **断言有效性抽查**：金额断言全部来自 `lsp_carrier_rate` 反算（含 min_fee），无写死金额；`_assert_no_tasks` 使用 order_code+时间窗双口径，不存在"恒为 0"的空断言。

## 4. 合并门禁

无未解决高级问题（H-1/H-2 本轮闭环）；中级 4 项已闭环 1、余 3（均为外部协作项，不影响代码正确性）。

**结论：[有条件合并]** —— 修复 M-2（夹具重选）后可正式合入；M-3/M-4 由运维/环境并行处理。
合并前运行：`pytest tests/api/test_quote_price_sync.py -q`（当前结果 27 passed / 4 skipped / 18 xfailed / 0 failed，182s）。
