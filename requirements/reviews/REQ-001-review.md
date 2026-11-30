---
requirement_id: REQ-001
review_id: REV-REQ-001-001
reviewer: 需求评审（review-requirements）
review_date: 2026-11-26
target: knowledge/Project-LspQuote/UR-001-20261126/用户需求/REQ-001_quote_price_sync.md
input_mode: B-1
gate: conditional-pass
blocking_count: 0
next_action: 高/中级及 R-015 全部闭环，可进入 split-requirements；低级 R-016~R-018 随用例设计闭环
---

# REQ-001 需求评审记录 — 新增承运商 AU.TGE.PRIORITY.PRO 接入报价计费（POST /quote/price_sync）

## 1. 评审对象与结论摘要

| 项 | 内容 |
|---|---|
| 评审对象 | knowledge/Project-LspQuote/UR-001-20261126/用户需求/REQ-001_quote_price_sync.md（v1.0，updated_at 2026-11-26） |
| 关联快照 | knowledge/Project-LspQuote/UR-001-20261126/接口文档/quote_price.all.v1.0.0.json（Apifox 导出）；knowledge/Project-LspQuote/UR-001-20261126/版本说明.md（AC-01~AC-06） |
| 上游待确认清单 | 无（未走 requirement-enrichment，本文档自称已按 2026-11-23 实查校准） |
| 结论 | **拒绝 Reject**：高级 2 项、中级 9 项、低级 7 项 |

## 2. 结构盘点

| 检查项 | 结果 | 证据（章节/字段） |
|---|---|---|
| 必填字段检查 | 有条件通过 | OpenAPI `required` 齐全（QuoteTaskDto：ownerId/orderCode/shipTo/warehouse；Address/Warehouse/Package/Sku 嵌套齐全），需求文档逐字段标注一致。例外：`carrierStrategyCode` 源文件带 `@NotBlank` 注解，文档定义为"条件必填"（→ R-004） |
| 命名风格检查 | 通过 | 请求/响应均 camelCase（requestId、bookingCarrierId、shippingCost），无混用；DB snake_case 属库表命名，不计 |
| 基础设施检查 | 通过（已补偿） | OpenAPI 源 `servers: []` 空、无 example、`security: []`；需求文档 §2.1 补齐 Host/鉴权（不鉴权、无 Authorization）、§4/§5 补齐请求响应示例 |
| 枚举值检查 | 不通过 | OpenAPI `pushResultTo` enum 为空数组、`isPushWms` 类型 boolean 且无取值说明，与文档 §2.2 的 integer/100/200 口径冲突（→ R-001）；`lsp_quote_task_job_log.status` 全文无枚举定义且与 §9.3.1 图例数值冲突（→ R-002）；其余（shippingType/closePoboxCheck/calcMode/isBest/bookingCarrierCalc/address.type）均有含义说明 |

## 3. 漏洞清单

| 编号 | 级别 | 位置 | 问题 | 修改建议 | 责任方 |
|---|---|---|---|---|---|
| R-001 | 高 | §2.2 `isPushWms`/`pushResultTo` vs 接口文档 quote_price.all.v1.0.0.json | 契约冲突：文档定义 `isPushWms` 为 **integer**（100 推送/200 不推送，默认 200），OpenAPI 源为 **boolean**；文档定义 `pushResultTo` 为 0/301/200/300（默认 0，100 为旧值等同 301），OpenAPI 源为 0/100/200/300（默认 100）。若后端实为 Boolean，Jackson 把整数 200 反序列化为 true（=推送），测试直调会意外触发 SCP/WMS 推送；若按文档传整数而后端是 boolean 且反序列化严格，全部用例报错。同一 UR 目录内两份契约互相矛盾，测试无法确定请求体形态 | 后端一次性确认实际类型与取值：按文档为准则同步修订接口文档 JSON（isPushWms type=integer + pushResultTo 描述/default）；按源为准则修订 §2.2。确认结论回填 §5.1 的二选一 | 后端 |
| R-002 | 高 | §9.3.1 图例 vs 必断表 `lsp_quote_task_job_log` 行 | 自相矛盾：图例写 "`status` 取值：200=计费成功、300=计费失败、100=进行中"，紧随其后的必断表却要求"成功场景日志 `status=300`"；§9.3.2 又写失败任务 job_log `status=400`。job_log.status 的独立枚举（疑似 300=成功/400=失败，与任务表错位 +100）从未定义。这是必断项，断言值按图例写 200 还是按表写 300 无法确定，成功路径 DB 断言会整体写错 | 实查 lsp_scp 后在 §9.3.1 图例后新增一行："`lsp_quote_task_job_log.status` 为独立枚举：<实查值及含义>"，并把必断行改为确定值；§9.3.2 的 status=400 一并复核 | 后端 |
| R-003 | 中 | §1.1 发布口径 / 版本说明 AC-06 | 发布口径"未知仓库、不存在的 carrierId **未修复**前不可发版"暗示这两项是已知缺陷，但全文未描述现状错误表现（当前实际返回什么、落库什么），也无缺陷单号。AC-06 被标"待验证"，测试只能盲测 500，无法做修复前后对照，发布口径无法执行 | 在 §1.1 发布口径补一句：已知缺陷《…》（单号 TBD，现状：<当前实际响应/落库表现>）修复并经 AC-06 回归通过后方可发版 | 产品/后端 |
| R-004 | 中 | §2.2 `carrierStrategyCode` vs OpenAPI `@NotBlank` | 源文件注解 `@NotBlank(message="carrierStrategyCode must not null")` 表明该字段注解级必填（缺失/空串即 400），文档定义为"条件必填：与 carrierIds 至少传一个"。若注解生效，"仅传 carrierIds"正向用例与"carrierIds 优先级"baseline 用例会得到 400 而非 200，整组期望值反了 | 后端确认注解是否对该字段实际生效（是否自定义校验跳过）；结论回填 §2.2"业务必填"列，并同步 §7.1 流程第 2 步 | 后端 |
| R-005 | 中 | §6 错误码 | 文档规定"字段传空串或非法枚举按 500"，但 `@NotBlank` 类注解对空串同样拦截且文案形如 "must not null"（文档自己引用了该文案）。ownerId/orderCode/嵌套地址字段传空串到底 400 还是 500 未实证，直接影响一整批负向用例的 code 断言 | 后端给出空串/非法枚举的实际返回码矩阵（至少覆盖 ownerId、orderCode、shipTo.*、warehouse[].*、qty=0），回填 §6 触发条件列 | 后端 |
| R-006 | 中 | §3.2 报价行唯一标识 | 自相矛盾：一处写"行级唯一键：bookingCarrierId + calcMode（同一承运商同一 calcMode 只有一条 isBest=2）"暗示同承运商可出现两行（calcMode=1 和 2 各一行），紧接一条却写"不会出现 bookingCarrierId 相同的多条 data[] 行（每承运商只保留内部最优）"，§5 择优图也显示 calcMode=2 被合并不输出。行数断言（data 长度=承运商数还是 ≤2 倍）无法确定 | 删除 (carrierId+calcMode) 键表述，统一为："行级唯一键：bookingCarrierId；两层择优后每承运商仅 1 行，calcMode 为其内部最优模式的取值" | 后端 |
| R-007 | 中 | §7.1 箱规限制 vs §7.1 过滤规则 / §7.2 过滤行 | 适用范围矛盾：§7.1 箱规限制写"最长边>120 / 三边和>120 / >22kg 即为不可发运"（面向所有承运商的通用语气），过滤规则与 §7.2 却只"过滤超箱规的**新增承运商**"且"其余正常（报价）"。按 §7.2 走则 PRO+UBI 超箱规场景 UBI 仍报价（22kg 不拦 UBI），按 §7.1 走则 UBI 也应被拦→整单失败。AC-03 多承运商超箱规用例期望值两读 | 在 §7.1 箱规限制补一句限定："箱规限制为新增承运商（AU.TGE.PRIORITY.PRO）的承运约束；存量承运商沿用系统现有口径（本版本不验证），多承运商场景按 §7.2 过滤" | 产品/后端 |
| R-008 | 中 | §7.2 价卡匹配 / §9.2 | 反算链路缺一环：`from_zone` 标注为"发件仓"映射（§5 示例 BG03→MEL），但 §9.2 只定义了派件 postcode→zone 的 `lsp_carrier_zone` 链路，发件仓→zone 的来源表/列（lsp_warehouse 专列？还是按仓 postcode 反查同表？）未定义。AC-02 金额反算 SQL 无法完整写出，自动化只能硬编码 from_zone='MEL' 无依据 | 后端确认发件仓→zone 的推导来源后，在 §9.2 lsp_carrier_zone 行补充："from_zone 取值：<来源表/列/规则>；反算 SQL 先定 from_zone 再查 lsp_carrier_rate" | 后端 |
| R-009 | 中 | §2.4 warehouse | "数组长度固定为 1"只说了限制，未说违反后果：传 2 个仓是参数校验 500、取第一个、还是整单失败？负向用例无法断言 | 在 §2.4 提示行补："warehouse 数组长度 >1 时：<参数校验失败 HTTP 500 / 取第一个仓 / 其他>（待确认）" | 后端 |
| R-010 | 中 | §2.2 `pushResultTo` / §8 超时 / §10 副作用 | 可测试性缺口：① baseline 要求覆盖 pushResultTo=100（等同 301 推 SCP），但推送是否成功、失败时任务落库口径（status 是否仍 200）、从哪张表/日志观测推送结果均未定义，且共享环境直调会向真实 SCP 写数据；② 超时（30s 整单 500）需慢承运商才能构造，共享环境无注入手段，用例可行性未说明 | ① 后端明确推送结果的观测点（表/日志字段）与推送失败的落库口径；测试侧确认环境是否有 SCP 挡板/影子接收，否则 pushResultTo=100 用例降级为"不报错+任务落库"软断言并注明；② 超时用例标注为不可自动化（人工/专项验证） | 后端+测试 |
| R-011 | 中 | §2.2 / §2.3 / §2.5 / §2.6 / §6 | 一批异常入参后果未定义，负向用例无法断言：① 包裹层/SKU 层尺寸重量传**负数**（§2.5 只定义"全 0 或全 >0"两态）；② `VIR|carrierId` 只带 1 个 ID 是否合法（格式示例均为双 ID）；③ carrierIds 数组混合有效+无效 ID 时整体 500 还是忽略无效项（§6 "carrierId 不存在"未说明粒度）；④ shipTo country 非 AU（如 US）走参数校验 500 还是"无收件区域"过滤分支；⑤ qty=0/缺 qty 的返回码归类；⑥ "找不到发运地址"（§6/§9.3.2）与"未知仓库"的触发差异及如何构造 | 在 §6 后新增"异常入参口径表"，逐项给出：<负数→500>、<VIR 单ID→…>、<混合列表→…>、<非AU→…>、<qty=0→…>、"找不到发运地址"补触发条件（如无法经接口构造则标注不自动化） | 后端 |
| R-012 | 低 | §4 请求示例 | 示例不是合法 JSON：`"carrierStrategyCode": "...", /或者为指定策略，例如 quote_price` 尾部带自由文本注释，直接取用会解析失败 | 把备注移出 JSON 代码块，改为块外说明行："carrierStrategyCode 传 VIR 串或策略编码（如 quote_price）" | 测试（文档维护者） |
| R-013 | 低 | §5 响应示例 | §4 请求派件地为 Sydney NSW 2000，§5 示例 remark/zone 却是 "MEL->ADL"，虽文档已声明 zone 以 DB 实查为准，但示例极易被误读为"悉尼映射到 ADL"或直接照抄 fee=7.87/15.52 断言 | 在 §5 说明行补一句："ADL 为 lsp_carrier_zone 中 NSW 2000 命中的 zone 编码（附实查 SQL），非按城市名推断；示例金额仅供格式参考，断言以反算为准" | 测试（文档维护者） |
| R-014 | 低 | §7.1 计算规则 / §5 | 计费重"有小数向上取整"恒为整数 kg，而段标签为 "1.001~3.0"、匹配式为 `min_weight < 计费重 ≤ max_weight`：边界 (1.0,1.001] 理论落空但实际不可达。反算 SQL 若照抄标签边界（>=1.001）与系统实现（min_weight < w）不一致时会选错段 | 确认 DB 实际段存储与匹配符号后在 §7.1 补一句："计费重恒为整数；段匹配以 DB min_weight/max_weight 与系统实现符号为准，反算 SQL 用 `min_weight < w AND w <= max_weight`" | 后端 |
| R-015 | 低 | §9.3.1 可选快照公式 vs §4 示例 | cube_weight 公式 `round(round(长宽高/1e6,3)*250,3)` 代入 60.5×30×15 = 0.027×250 = **6.75**，示例值却是 **6.806**（= 未先取整的 0.027225×250=6.80625→6.806）。公式与示例二选一错。因该项属"可选快照不校验"，不影响断言但会误导后续快照 SQL | 与后端确认真实落库值后统一：要么改公式为 `round(长宽高/1e6*250,3)`，要么改示例为 6.75 | 后端 |
| R-016 | 低 | §6 失败响应示例 | 两个失败示例只含 code/msg/success/data，未展示 tc/tp/hasMore；失败体包装字段是否恒在未说明，影响三层断言的第二层（结构完整性）写法 | 在 §6 补一句："失败响应包装字段 tc/tp/hasMore 恒在，断言只要求 code/msg/success/data 四键"（或按实际修正确认） | 后端 |
| R-017 | 低 | §3.2 remark | remark 有示例格式（"MEL->ADL / 1.001~3.0kg / fee=7.87 fuel=0.097"）但未说明是否可断言；msg 已明确"不断言文案"，remark 缺同等口径 | 补一句："remark 为系统拼接备注，文案不校验，仅断言非空或不断言" | 产品 |
| R-018 | 低 | §9.3.1 必断表 package 行 | "请求包裹层字段全为 0 时……行数与 package_code 以系统生成为准"写在必断表内但无可执行断言（等于不断言），与"必断"定位冲突 | 改为最小断言："自动组包场景断言 lsp_quote_task_package 行数 ≥1 且 cube/cube_weight 非空；package_code 不校验"，或移入可选快照节 | 测试 |

## 4. 进入下一步前必须澄清清单（高 + 中）

| 编号 | 问题 | 责任方 | 阻塞的用例类型 | 状态（2026-11-27） |
|---|---|---|---|---|
| R-001 | isPushWms 类型（integer vs boolean）与 pushResultTo 取值/默认值（0/301/200/300 vs 0/100/200/300），并同步接口文档 JSON | 后端 | 全部用例的请求体构造；推送相关 baseline 用例 | ✅ closed（轮次2） |
| R-002 | lsp_quote_task_job_log.status 独立枚举含义（成功=300? 失败=400?），消除与 §9.3.1 图例的数值冲突 | 后端 | 成功/失败路径落库必断（自动化 DB 断言层） | ✅ closed（轮次2） |
| R-003 | AC-06 对应缺陷的现状表现与单号，发布口径"修复"的可执行定义 | 产品/后端 | AC-06 异常路径用例、发版判定 | ✅ closed（轮次4：现状=报异常 HTTP 500；发布口径改为「AC-06 回归通过后可发版」；AC-06 按 §6 RestResult 包装断言，执行期若响应体非包装则记缺陷） |
| R-004 | carrierStrategyCode @NotBlank 是否实际生效（仅传 carrierIds 是否 200） | 后端 | 仅传 carrierIds 正向用例、carrierIds 优先级 baseline 用例 | ✅ closed（轮次3：仅传 carrierIds 正常计费） |
| R-005 | 空串/非法枚举的返回码矩阵（400 vs 500 归类） | 后端 | 参数校验负向用例 | ✅ closed（轮次3：空串=500） |
| R-006 | data[] 行唯一键与行数口径（每承运商 1 行？） | 后端 | 响应结构/行数断言（第二层断言） | ✅ closed（轮次4：每承运商仅 1 行——内部择优后在响应展示，行级唯一键 bookingCarrierId+calcMode） |
| R-007 | 箱规限制适用范围（PRO 专属还是全承运商通用） | 产品/后端 | AC-03 多承运商超箱规过滤用例 | ✅ closed（轮次3：仅约束 PRO） |
| R-008 | 发件仓→from_zone 的推导来源（表/列/规则） | 后端 | AC-02 PRO 计费金额反算 SQL 与断言 | ✅ closed（轮次3：from_zone 来自 lsp_carrier_zone，按发件仓 postcode 映射） |
| R-009 | warehouse 数组长度 >1 的后果 | 后端 | 仓库负向用例 | ✅ closed（轮次3：不校验、结果可能不正确，用例仅构造单仓） |
| R-010 | 推送结果观测点与推送失败落库口径；超时用例构造手段 | 后端+测试 | pushResultTo=100 baseline 用例、超时用例 | ✅ closed（轮次4：观测点 = `lsp_quote_task.push_result_to`；推送失败口径与 SCP 挡板留联调确认、超时用例标人工/专项验证，均不阻塞用例设计） |
| R-011 | 负数值/VIR 单 ID/混合 carrierIds/非 AU country/qty=0/"找不到发运地址" 六项异常入参口径 | 后端 | 边界与异常负向用例 | ✅ closed（轮次4：负数=500；VIR 单 ID 合法仅按该承运商计费；carrierIds 含无效 ID 整单 500；非 AU 在 lsp_carrier_zone 无 zone 按无收件区域口径；qty≤0=500；找不到发运地址=zone 关系缺失或不匹配；已固化到需求文档 §6 异常入参口径表） |

### 4.1 轮次 3 待澄清问题（2026-11-27 重新表述）

- **R-006**（data 行数口径）：文档两处矛盾——§3.2 写「行级唯一键 = bookingCarrierId + calcMode（同一承运商同一 calcMode 只有一条 isBest=2）」暗示同一承运商可出现 calcMode=1 与 calcMode=2 两行；下一句又写「不会出现 bookingCarrierId 相同的多条 data[] 行（两层择优后每承运商只保留内部最优）」。请确认：PRO + UBI 两个承运商都算出结果时，`data[]` 行数是否恒等于参与承运商数（每家恰 1 行，calcMode 为其内部最优模式的取值）？
- **R-010**（需求方询问需补充内容，请后端/测试提供三点）：
  1. 推送观测点：isPushWms=100 且 pushResultTo=301 推送 SCP 后，从哪个表/日志能观察到推送结果？推送失败时 `lsp_quote_task.status` 是否仍为 200？
  2. 环境手段：测试环境有无 SCP 挡板/影子接收？若无，pushResultTo=100/301 用例降级为「不报错 + 任务落库」软断言。
  3. 超时构造：能否在共享环境模拟慢承运商（mock/sleep）？若不能，超时用例标注人工/专项验证，不进自动化。
- **R-011**（异常入参六问，逐条给预期返回码/行为即可）：
  1. 包裹层或 SKU 层尺寸/重量传**负数**（如 weight=-5）→ 返回码是什么？
  2. `carrierStrategyCode` 传 `VIR|CAR2025062611067266788`（**只有 1 个 ID**）→ 合法可计费吗？
  3. `carrierIds` 传 `["有效ID","无效ID"]` → 整单 500，还是忽略无效项继续计费？
  4. `shipTo.country` 传 `"US"` → 参数校验 500，还是走「无收件区域」过滤分支？
  5. `qty` 传 0 或缺失 → 400 还是 500？
  6. 「找不到发运地址」（§6/§9.3.2）由什么输入触发、测试如何构造？
- **R-003 收尾一问**：报异常 500 的响应体是标准 RestResult 包装（`code="500"`、`success=false`、`msg` 非空）还是原始异常响应（非包装体）？决定 AC-06 第二层结构断言能否执行；另如属缺陷请补缺陷单号。

## 5. 具体修改内容

### 5.1 §2.2 isPushWms / pushResultTo（R-001，后端确认后二选一）

- 现状：文档 `isPushWms | integer | 100 推送 | 200 不推送 | 默认 200`、`pushResultTo | 0|301|200|300 | 默认 0`；接口文档 JSON `isPushWms type=boolean`、`pushResultTo default=100 且描述为 0|100 SCP|200 WMS|300 ERP`。
- 若确认以文档为准，改为（并同步修订 quote_price.all.v1.0.0.json）：
  - JSON：`"isPushWms": { "type": "integer", "description": "100 推送 | 200 不推送，默认 200；为 100 时按 pushResultTo 推送" }`；`"pushResultTo": { "type": "integer", "enum": [0, 301, 200, 300], "default": 0, "description": "0 不推送 | 301 SCP | 200 WMS | 300 ERP；100 为旧值，等同 301" }`
  - §2.2 两行加"（2026-11-26 后端确认，OpenAPI 导出为旧值）"标注。
- 若确认以源为准，反向修订 §2.2 两行，并复核 baseline 中 pushResultTo=100 用例的语义（SCP→旧值分支是否还需覆盖）。

### 5.2 §9.3.1 图例与 job_log 必断行（R-002）

- 现状："`status` 取值：`200`=计费成功、`300`=计费失败、`100`=进行中。成功路径的断言分两级："；必断行"`lsp_quote_task_job_log` | `action=calc` 至少 1 行；成功场景日志 `status=300`"。
- 改为：
  - 图例后追加一行："`lsp_quote_task_job_log.status` 为独立枚举，与任务表不同值：<实查确认：如 300=计算完成、400=计算失败>。"
  - 必断行改为："`lsp_quote_task_job_log` | `action=calc` 至少 1 行；成功场景日志 `status=<实查值>`"。§9.3.2 的 "status=400" 同步复核。

### 5.3 §1.1 发布口径（R-003）

- 现状："> **发布口径**：acceptance 用例全部通过（skip/xfail 不算通过），baseline 回归无新增失败。未知仓库、不存在的 carrierId 未修复前不可发版。"
- 改为："> **发布口径**：acceptance 用例全部通过（skip/xfail 不算通过），baseline 回归无新增失败。已知缺陷《未知仓库/不存在的 carrierId 错误响应》（单号：<TBD>；现状：<当前实际 HTTP 码/code/落库表现>）修复并经 AC-06 用例回归通过后方可发版。"

### 5.4 §3.2 行级唯一标识（R-006）

- 现状："行级唯一键：`bookingCarrierId + calcMode`（同一承运商同一 calcMode 只有一条 isBest=2 的内部最优行）"与"不会出现 `bookingCarrierId` 相同的多条 data[] 行"并存。
- 改为（替换前一条）："行级唯一键：`bookingCarrierId`；两层择优后每承运商仅 1 行，`calcMode` 为其内部最优模式的取值，同一承运商不会同时出现 calcMode=1 与 calcMode=2 两行。"

### 5.5 §7.1 箱规限制（R-007）

- 现状："**箱规限制（不可发）**：最长边 >120cm或三边之和 >120cm或**原始称重（向上取整前）>22kg**，任一条件满足，即为不可发运；**箱规按单包裹逐个判定**。"
- 改为（追加一句）："……箱规按单包裹逐个判定。**该限制为新增承运商 AU.TGE.PRIORITY.PRO 的承运约束**；存量承运商沿用系统现有口径（本版本不验证），多承运商场景仅按 §7.2 过滤规则过滤 PRO，其余承运商正常报价。"

### 5.6 §9.2 lsp_carrier_zone 行（R-008）

- 现状："`lsp_carrier_zone` (收件地址表) | 收件地址 → 承运商 zone 的映射 | 确认收件 postcode 映射到正确的 zone……"
- 改为：追加说明行——"`from_zone` 取值来源：<lsp_warehouse 专列 / 按仓 postcode 复用 lsp_carrier_zone 反查 / 其他>（待后端确认）；反算 SQL 先定 from_zone，再按 `from_zone + to_zone + min_weight < 计费重 ≤ max_weight` 查 `lsp_carrier_rate`。"

### 5.7 §2.4 warehouse 提示行（R-009）

- 现状："**本接口暂不支持多仓：`warehouse` 数组长度固定为 1。**"
- 改为："**本接口暂不支持多仓：`warehouse` 数组长度固定为 1；长度 >1 时 <参数校验失败 HTTP 500 / 取第一个仓 / 其他>（待后端确认）。**"

### 5.8 §6 新增异常入参口径表（R-011）

- 现状：仅两张错误码总表，负数/VIR 单 ID/混合 carrierIds/非 AU/qty=0 无口径。
- 改为（§6 末尾新增表）：

| 入参 | 预期 | 待确认 |
|---|---|---|
| 包裹层/SKU 层尺寸或重量为负数 | HTTP <500/…>，code <"500"/…> | 是 |
| `VIR\|carrierId` 仅 1 个 ID | <合法并按单承运商计费 / 500> | 是 |
| carrierIds 混合有效+无效 ID | <整体 500 / 忽略无效项> | 是 |
| shipTo country 非 AU | <参数校验 500 / 无收件区域分支> | 是 |
| qty=0 或缺失 qty | <400 / 500> | 是 |
| "找不到发运地址"触发条件 | <定义触发输入> | 是 |

## 6. 门禁结论

**[拒绝 Reject]**。存在 2 项高级问题（R-001 契约类型/取值冲突影响全部请求体构造与推送副作用；R-002 必断 DB 断言值自相矛盾），不解决则自动化断言层无法可靠编写。禁止进入 `split-requirements`。

放行路径：后端按 §5.1/§5.2 确认并回填 R-001、R-002 → 修订需求文档与接口 JSON → 本文件追加复审记录，`gate` 改为 `conditional-pass` 且 `blocking_count: 0` → 进入 `split-requirements`；中级 R-003~R-011 可随复审一并确认闭环，低级项不阻塞。按规则，本轮不写知识库《业务规则》。

## 7. 复审记录

| 轮次 | 日期 | 结论 | 已闭环 | 仍阻塞 |
|---|---|---|---|---|
| 1 | 2026-11-26 | Reject（REV-REQ-001-001） | — | R-001、R-002（高）；R-003~R-011（中） |
| 2 | 2026-11-26 | 有条件通过（blocking_count=0） | **R-001 closed**：以需求文档为准——isPushWms integer（100 推送/200 不推送，默认 200）；pushResultTo 默认 0、301 为现行 SCP 枚举、旧值 100 兼容等同 301；接口文档 JSON 为改造前旧导出，保留原样仅作快照，契约以需求文档 §2.2 为准。**R-002 closed**：job_log.status 与 lsp_quote_task.status 属两套枚举（库枚举 vs 接口响应口径），成功场景=300、失败任务=400，维持原文档取值；§9.3.1 图例已限定适用范围并补独立口径说明 | R-003~R-011（中，产品/后端确认后闭环） |
| 3 | 2026-11-27 | 有条件通过（维持） | **R-004 closed**：仅传 `carrierIds` 可正常计费（`@NotBlank` 不拦截该场景）。**R-005 closed**：必填字段传空串按 HTTP 500 + code="500"（非 400）。**R-007 closed**：箱规限制仅约束 PRO，存量承运商不适用，多承运商场景过滤 PRO、其余正常报价。**R-008 closed**：from_zone 来自 `lsp_carrier_zone`（发件仓 postcode 映射，与 to_zone 同链路）。**R-009 closed**：warehouse>1 不校验、计费结果可能不正确，用例仅构造单仓。**R-003 部分闭环**：现状=该类传参报异常 HTTP 500，发布口径改为「AC-06 回归通过后可发版」。需求文档 §1.1/§2.2/§2.4/§6/§7.1/§9.2 已同步回填确认标注 | R-003（响应体形态+单号）、R-006、R-010、R-011（重新表述见 §4.1） |
| 4 | 2026-11-27 | 有条件通过（高级/中级全部闭环） | **R-006 closed**：每承运商仅 1 行（内部择优后展示，行级唯一键 bookingCarrierId+calcMode），§3.2 矛盾表述已修订。**R-010 closed**：推送观测点 = `lsp_quote_task.push_result_to`（§9.3 关键列已补）；推送失败落库口径与 SCP 挡板留联调确认、超时用例标人工/专项验证，不阻塞用例设计。**R-011 closed**：六项口径全部确认（负数=500 / VIR 单 ID 合法 / 混合无效 ID 整单 500 / 非 AU 无 zone 按无收件区域口径 / qty≤0=500 / 找不到发运地址=zone 关系缺失或不匹配），固化到需求文档 §6 异常入参口径表。**R-003 closed**：现状=报异常 HTTP 500，发布口径可执行；500 响应体按 §6 RestResult 包装断言，执行期偏差记缺陷。顺带闭环 R-012（§4 示例改合法 JSON）、R-013（§5 补 ADL zone 说明）。需求文档 §2.2/§2.3/§2.5/§2.6/§3.2/§4/§5/§6/§9.3 已回填 | 无阻塞；低级 R-015（cube_weight 公式 vs 示例 6.75/6.806）、R-016~R-018 开放不阻塞 |
| 5 | 2026-11-27 | 有条件通过（维持） | **R-015 closed**：后端确认落库以公式为准（cube_weight = round(round(长宽高/1e6,3)×250,3)），需求文档 §4 示例 cubeWeight 已修正 6.806→6.75，§9.3.1 公式加确认标注。仅剩 R-016~R-018（低级，用例设计阶段定） | R-016~R-018（低级，不阻塞） |

> 轮次 2 确认来源：需求 owner 于 2026-11-26 评审对话中直接确认（R-001 旧默认 100 系旧逻辑、新枚举生效、旧值兼容；R-002 两套枚举不冲突）。需求文档 §2.2（isPushWms/pushResultTo 两行）、§9.3.1（status 图例）已同步回填确认标注；接口文档 JSON 按快照证据保留未改。中级项 R-003~R-011 闭环后，如需沉淀为通用规则，可按流程写回知识库《业务规则》并跑 knowledge_guard。
