# REQ-001 缺陷汇总（共 9 条）

> 生成时间：2026-11-30 10:53｜同一需求的确认缺陷合并记录于本文件。

## 缺陷一览

| 缺陷编号 | 标题 | 严重度 / 优先级 | 状态 | 关联 AC | 关联用例 |
|---|---|---|---|---|---|
| BUG-REQ001-001 | 同一请求 packageCode 重复未被校验，重复包裹照常计费 | S2 / P1 | 新建 | AC-33 | TC-QPS-031 |
| BUG-REQ001-002 | 未知仓库 BG99 未判失败：成功出价且未落 status=300 失败行 | S2 / P1 | 新建 | AC-38 / AC-45（版本说明 AC-06，发版前置） | TC-QPS-036 |
| BUG-REQ001-003 | 参数校验多项规则未生效：非法枚举/包裹部分为 0/负数与低于下限/qty≤0 均成功出价 | S2 / P1 | 新建 | AC-31 / AC-34 / AC-35 / AC-36 | TC-QPS-029、TC-QPS-032、TC-QPS-033、TC-QPS-034 |
| BUG-REQ001-004 | 自动组包“高”未按规则累加（取单件最大值），多 SKU 箱规判定失真 | S2 / P1 | 新建 | AC-14 | TC-QPS-011、TC-QPS-043 |
| BUG-REQ001-005 | 错误响应状态/包装层与已确认口径不符：业务失败 HTTP 200、空入口 code 为字符串 "null" | S3 / P2 | 待确认 | AC-24/27/39/30/08 响应口径 | TC-QPS-015、TC-QPS-028、TC-QPS-007 |
| BUG-REQ001-006 | 多 SKU 组包包裹级 cube_weight 按聚合尺寸计算（13.125），与「按 SKU 累加」口径（11.25）不一致 | S4 / P3 | 待确认 | AC-16 | TC-QPS-013 |
| BUG-REQ001-007 | 成功响应/落库四处字段与文档不符：msg 空串、bookingCarrierCode/predict_carrier_code 复合值、税与附加费已返回数值 | S3 / P2 | 待确认 | AC-21 / AC-22 / AC-40 | TC-QPS-001、TC-QPS-038 |
| BUG-REQ001-008 | order_code 落库追加序号后缀：文档上界 32 实际不可用（>24 即报错），且 DB 驱动异常信息透出到 msg | S3 / P2 | 待确认 | AC-10 / AC-32（SC-01） | TC-QPS-008、TC-QPS-030 |
| BUG-REQ001-009 | 文档缺记载：min_fee（最低收费）按承运商计费公式适用（新增承运商 PRO 不适用） | S4 / P3 | 待确认 | AC-02 反算口径 | TC-QPS-001 |

---

# [BUG-REQ001-001] 同一请求 packageCode 重复未被校验，重复包裹照常计费

| 字段 | 内容 |
|---|---|
| 缺陷编号 | BUG-REQ001-001 |
| 状态 | 新建 |
| 严重度 / 优先级 | S2 / P1 |
| 发现版本 | commit 8743554 / master（工作区未提交：tests/api/test_quote_price_sync.py 等） |
| 提交人 / 时间 | wendy-luo29 / 2026-11-30 10:05 |
| 关联需求 | REQ-001 |

## 1. 环境
- 环境：测试（dev）
- Base URL：http://192.168.1.71:13100
- 部署版本：未获取

## 2. 地址
- 方法：POST
- 路径：/quote/price_sync
- 完整 URL：http://192.168.1.71:13100/quote/price_sync

## 3. 请求传参
```json
{
  "requestId": "SAC20261130095209205775",
  "ownerId": "BG",
  "orderCode": "TESTSO202611300952092057",
  "carrierStrategyCode": "VIR|CAR2025062611067266788",
  "shipTo": {
    "country": "AU",
    "state": "NSW",
    "suburb": "Haymarket",
    "postcode": "2000",
    "address1": "456 George Street",
    "address2": ""
  },
  "warehouse": [
    {
      "warehouseCode": "BG03",
      "shipmentCode": "TESTBG20261130095209205775",
      "country": "AU",
      "state": "VIC",
      "suburb": "Maidstone",
      "postcode": "3012",
      "address1": "C 35-77 Emu Road",
      "packages": [
        {
          "length": 60.5,
          "width": 30,
          "height": 15,
          "weight": 1.15,
          "items": [
            {
              "sku": "SKU-WIDGET-AU-001",
              "qty": 1,
              "length": 60.5,
              "width": 30,
              "height": 15,
              "weight": 1.15
            }
          ],
          "packageCode": "QTP20261130095209205775-001"
        },
        {
          "length": 50,
          "width": 40,
          "height": 30,
          "weight": 10.4,
          "items": [
            {
              "sku": "SKU-WIDGET-AU-001",
              "qty": 1,
              "length": 60,
              "width": 30,
              "height": 15,
              "weight": 1.15
            }
          ],
          "packageCode": "QTP20261130095209205775-001"
        }
      ]
    }
  ],
  "isPushWms": 200,
  "pushResultTo": 0,
  "shippingType": 100,
  "closePoboxCheck": 200
}
```
- Headers：Content-Type: application/json
- 复现命令：`python -m pytest "tests/api/test_quote_price_sync.py::test_package_code_dup" -q`

## 4. 返回结果
- HTTP 状态：200
- 耗时：—
- 响应体：
```json
{
  "code": "200",
  "msg": "",
  "success": true,
  "data_rows": 1,
  "PRO_row": {
    "calcMode": 1,
    "canShipping": true,
    "agentCode": "ubi",
    "agentName": "UBI",
    "channelCode": "toll",
    "channelName": "Team Global Express",
    "carrierCode": "AU.TGE.PRIORITY.PRO",
    "carrierName": "UBI Team Global Express Priority",
    "bookingCarrierId": "CAR2025062611067266788",
    "bookingCarrierCode": "ubi-toll-AU.TGE.PRIORITY.PRO",
    "bookingCarrierCalc": "1",
    "remark": "Only 1 Package:QTP20261130095209205775-001\n[ShipmentCost:26.956BaseFreight:15.52\tNo service charge.\tSurcharge: 0.0()\tOnforwarding:0.0\tHandlerFee: 0.0\tFuel:4.44\tTax:1.996\tExtra:5.0]\nPackage:QTP20261130095209205775-001\n[ShipmentCost:41.16BaseFreight:25.56\tNo service charge.\tSurcharge: 0.0()\tOnforwarding:0.0\tHandlerFee: 0.0\tFuel:7.313\tTax:3.287\tExtra:5.0]\n",
    "shippingCost": 52.833,
    "choiceShippingCost": null,
    "shippingCostWithTax": 58.116,
    "surcharge": 0.0,
    "closePoboxCheck": 200,
    "isBest": 1
  },
  "note": "2026-11-27 复现（PRO+UBI 双承运商重复 packageCode 仍出 2 行报价 25.151/52.833）"
}
```
- request-id：
- 日志：reports/.skill-workspaces/20261127_133211/output/pytest_quote_run3b.log

## 5. 预期结果
- 引用 AC：AC-33
- 需求原文：需求 §2.5：packageCode 同一请求内唯一，重复按参数校验失败（HTTP 500）
- 实际 vs 预期：预期 HTTP 500 拒绝，实际 HTTP 200 成功计费

## 6. 关联用例
| case_id | 用例标题 | AC | 优先级 | 来源 |
|---|---|---|---|---|
| TC-QPS-031 | packageCode 重复 → 500 | AC-33 | P0 | testcases/lsp_quote/price_sync.yaml |

## 7. 附件
- reports/bugs/attachments/BUG-REQ001-007-dup-packageCode.json

## 8. 原因分析
- 现象：两包裹 packageCode 相同，接口正常返回报价并落库
- 直接原因：请求校验层未实现 packageCode 唯一性校验
- 根本原因：需求 §2.5 的唯一性校验分支缺失，重复包裹均参与计费与落库
- 证据：pytest xfail D-07（2026-11-27/11-30 稳定）；探针 code=200 出价成功（见附件）
- 待确认：无

## 9. 影响范围
- 受影响范围：任意同请求重复 packageCode 的订单；重复包裹均计费，下游按包裹号对账/申报会错位
- 是否偶现：稳定复现：2026-11-27 首轮 + 2026-11-30 复跑一致（pytest 断言与独立探针双路径）
- 关联功能：报价计费、包裹落库、下游对账

## 10. 修复建议 / 验证建议
- 建议：进入计费前对 warehouse[].packages[].packageCode 做请求内唯一性校验，重复按 §6 返回 500 拒绝
- 回归范围：TC-QPS-031（xfail 自动转 PASS）

---

# [BUG-REQ001-002] 未知仓库 BG99 未判失败：成功出价且未落 status=300 失败行

| 字段 | 内容 |
|---|---|
| 缺陷编号 | BUG-REQ001-002 |
| 状态 | 新建 |
| 严重度 / 优先级 | S2 / P1 |
| 发现版本 | commit 8743554 / master（工作区未提交：tests/api/test_quote_price_sync.py 等） |
| 提交人 / 时间 | wendy-luo29 / 2026-11-30 10:05 |
| 关联需求 | REQ-001 |

## 1. 环境
- 环境：测试（dev）
- Base URL：http://192.168.1.71:13100
- 部署版本：未获取

## 2. 地址
- 方法：POST
- 路径：/quote/price_sync
- 完整 URL：http://192.168.1.71:13100/quote/price_sync

## 3. 请求传参
```json
{
  "requestId": "SAC20261130095026740223",
  "ownerId": "BG",
  "orderCode": "TESTSO202611300950267402",
  "carrierStrategyCode": "",
  "shipTo": {
    "country": "AU",
    "state": "NSW",
    "suburb": "Haymarket",
    "postcode": "2000",
    "address1": "456 George Street",
    "address2": ""
  },
  "warehouse": [
    {
      "warehouseCode": "BG99",
      "shipmentCode": "TESTBG20261130095026740223",
      "country": "AU",
      "state": "VIC",
      "suburb": "Maidstone",
      "postcode": "3012",
      "address1": "C 35-77 Emu Road",
      "packages": [
        {
          "length": 60.5,
          "width": 30,
          "height": 15,
          "weight": 1.15,
          "items": [
            {
              "sku": "SKU-WIDGET-AU-001",
              "qty": 1,
              "length": 60.5,
              "width": 30,
              "height": 15,
              "weight": 1.15
            }
          ],
          "packageCode": "QTP20261130095026740223-001"
        }
      ]
    }
  ],
  "isPushWms": 200,
  "pushResultTo": 0,
  "shippingType": 100,
  "closePoboxCheck": 200,
  "carrierIds": [
    "CAR2025062611067266788"
  ]
}
```
- Headers：Content-Type: application/json
- 复现命令：`python -m pytest "tests/api/test_quote_price_sync.py::test_unknown_warehouse" -q`

## 4. 返回结果
- HTTP 状态：200
- 耗时：3.10s
- 响应体：
```json
{
  "code": "200",
  "msg": "",
  "success": true,
  "PRO_row": {
    "calcMode": 1,
    "canShipping": true,
    "agentCode": "ubi",
    "agentName": "UBI",
    "channelCode": "toll",
    "channelName": "Team Global Express",
    "carrierCode": "AU.TGE.PRIORITY.PRO",
    "carrierName": "UBI Team Global Express Priority",
    "bookingCarrierId": "CAR2025062611067266788",
    "bookingCarrierCode": "ubi-toll-AU.TGE.PRIORITY.PRO",
    "bookingCarrierCalc": "1",
    "remark": "Only 1 Package:QTP20261130095026740223-001\n[ShipmentCost:26.956BaseFreight:15.52\tNo service charge.\tSurcharge: 0.0()\tOnforwarding:0.0\tHandlerFee: 0.0\tFuel:4.44\tTax:1.996\tExtra:5.0]\n",
    "shippingCost": 19.96,
    "choiceShippingCost": null,
    "shippingCostWithTax": 21.956,
    "surcharge": 0.0,
    "closePoboxCheck": 200,
    "isBest": 1
  }
}
```
- request-id：
- 日志：reports/.skill-workspaces/20261127_133211/output/pytest_quote_run3b.log

## 5. 预期结果
- 引用 AC：AC-38 / AC-45（版本说明 AC-06，发版前置）
- 需求原文：需求 §9.2/§7.2：warehouseCode 不在 lsp_warehouse 时按计费失败处理 → HTTP 500 + lsp_quote_task 落 1 行 status=300、predict_price=0
- 实际 vs 预期：预期 500 + 落失败行，实际 200 成功出价且无任务行

## 6. 关联用例
| case_id | 用例标题 | AC | 优先级 | 来源 |
|---|---|---|---|---|
| TC-QPS-036 | 未知仓库 BG99 → 500 + status=300 | AC-38, AC-45 | P0 | testcases/lsp_quote/price_sync.yaml |

## 7. 附件
- reports/bugs/attachments/BUG-REQ001-018-unknown-warehouse.json

## 8. 原因分析
- 现象：warehouseCode=BG99（lsp_warehouse 无记录）仍返回 PRO 正常报价
- 直接原因：未校验仓库主数据存在性
- 根本原因：需求 §9.2 准入校验（读 lsp_warehouse）未实现，未知仓库未按计费失败分支处理
- 证据：lsp_warehouse 无 BG99（SQL 实查）；pytest xfail D-18（2026-11-27/11-30 稳定）；status=300 失败行不存在
- 待确认：无

## 9. 影响范围
- 受影响范围：任意未建仓 warehouseCode；错误报价继续流转，发版口径 AC-06 阻塞
- 是否偶现：稳定复现：2026-11-27 首轮 + 2026-11-30 复跑一致（pytest 断言与独立探针双路径）
- 关联功能：报价计费、仓库主数据

## 10. 修复建议 / 验证建议
- 建议：计费前校验 lsp_warehouse，未命中按计费失败：HTTP 500 + 落 status=300 行
- 回归范围：TC-QPS-036；发版口径 AC-06 回归

---

# [BUG-REQ001-003] 参数校验多项规则未生效：非法枚举/包裹部分为 0/负数与低于下限/qty≤0 均成功出价

| 字段 | 内容 |
|---|---|
| 缺陷编号 | BUG-REQ001-003 |
| 状态 | 新建 |
| 严重度 / 优先级 | S2 / P1 |
| 发现版本 | commit 8743554 / master（工作区未提交：tests/api/test_quote_price_sync.py 等） |
| 提交人 / 时间 | wendy-luo29 / 2026-11-30 10:05 |
| 关联需求 | REQ-001 |

## 1. 环境
- 环境：测试（dev）
- Base URL：http://192.168.1.71:13100
- 部署版本：未获取

## 2. 地址
- 方法：POST
- 路径：/quote/price_sync
- 完整 URL：http://192.168.1.71:13100/quote/price_sync

## 3. 请求传参
```json
{
  "requestId": "SAC20261130095039476034",
  "ownerId": "BG",
  "orderCode": "TESTSO202611300950394760",
  "carrierStrategyCode": "",
  "shipTo": {
    "country": "AU",
    "state": "NSW",
    "suburb": "Haymarket",
    "postcode": "2000",
    "address1": "456 George Street",
    "address2": ""
  },
  "warehouse": [
    {
      "warehouseCode": "BG03",
      "shipmentCode": "TESTBG20261130095039476034",
      "country": "AU",
      "state": "VIC",
      "suburb": "Maidstone",
      "postcode": "3012",
      "address1": "C 35-77 Emu Road",
      "packages": [
        {
          "length": 60.5,
          "width": 30,
          "height": 15,
          "weight": 1.15,
          "items": [
            {
              "sku": "SKU-WIDGET-AU-001",
              "qty": 1,
              "length": -1,
              "width": 30,
              "height": 15,
              "weight": 1.15
            }
          ],
          "packageCode": "QTP20261130095039476034-001"
        }
      ]
    }
  ],
  "isPushWms": 200,
  "pushResultTo": 0,
  "shippingType": 100,
  "closePoboxCheck": 200,
  "carrierIds": [
    "CAR2025062611067266788"
  ]
}
```
- Headers：Content-Type: application/json
- 复现命令：`python -m pytest "tests/api/test_quote_price_sync.py::test_invalid_enum" "tests/api/test_quote_price_sync.py::test_partial_zero" "tests/api/test_quote_price_sync.py::test_negative_and_low" "tests/api/test_quote_price_sync.py::test_qty_invalid" -q`

## 4. 返回结果
- HTTP 状态：200
- 耗时：3.12s
- 响应体：
```json
{
  "code": "200",
  "success": true,
  "data_rows": 1,
  "note": "四类非法入参均为 code=200 成功出价；负数 SKU 另落库 cube=0.0、cube_weight=-0.112 脏数据（DB 实查）"
}
```
- request-id：
- 日志：reports/.skill-workspaces/20261127_133211/output/pytest_quote_run3b.log

## 5. 预期结果
- 引用 AC：AC-31 / AC-34 / AC-35 / AC-36
- 需求原文：需求 §2.2（isPushWms∈{100,200}、pushResultTo∈{0,100,301,200,300}）、§2.5（包裹层四字段同时为 0 或同时 >0）、§2.6（尺寸重量 ≥0.01；2026-11-27 确认负数→500、qty≤0→500）——均应 HTTP 500 拒绝
- 实际 vs 预期：四类非法入参全部 code=200 成功出价，未拦截

## 6. 关联用例
| case_id | 用例标题 | AC | 优先级 | 来源 |
|---|---|---|---|---|
| TC-QPS-029 | 非法枚举 → 500 | AC-31 | P1 | testcases/lsp_quote/price_sync.yaml |
| TC-QPS-032 | 包裹层部分为 0 → 500 | AC-34 | P1 | testcases/lsp_quote/price_sync.yaml |
| TC-QPS-033 | 负数/低于下限 → 500 | AC-35 | P1 | testcases/lsp_quote/price_sync.yaml |
| TC-QPS-034 | qty=0/缺失 → 500 | AC-36 | P1 | testcases/lsp_quote/price_sync.yaml |

## 7. 附件
- reports/bugs/attachments/BUG-REQ001-014-invalid-isPushWms.json
- reports/bugs/attachments/BUG-REQ001-015-partial-zero.json
- reports/bugs/attachments/BUG-REQ001-016-negative-sku-length.json
- reports/bugs/attachments/BUG-REQ001-017-qty-zero.json

## 8. 原因分析
- 现象：枚举外取值（isPushWms=300 / pushResultTo=999）、包裹层 60×0×0×0、SKU length=-1 与 0.005、qty=0 均正常出价
- 直接原因：对应参数校验规则未实现/未启用
- 根本原因：参数校验层仅覆盖必填缺失，枚举/数值约束/组合规则未落地
- 证据：pytest xfail D-14/15/16/17（2026-11-27/11-30 稳定）；负数 SKU 落库 cube=0.0、cube_weight=-0.112（DB 实查）
- 待确认：无

## 9. 影响范围
- 受影响范围：上述四类非法入参全部放行；负数产生脏落库数据，非法枚举值透传下游可能误触发推送/申报
- 是否偶现：稳定复现：2026-11-27 首轮 + 2026-11-30 复跑一致（pytest 断言与独立探针双路径）
- 关联功能：报价计费、落库数据质量、下游推送

## 10. 修复建议 / 验证建议
- 建议：补齐四类校验并按 §6 返回 500 拒绝；已落库的负数快照数据建议排查清理
- 回归范围：TC-QPS-029/032/033/034

---

# [BUG-REQ001-004] 自动组包“高”未按规则累加（取单件最大值），多 SKU 箱规判定失真

| 字段 | 内容 |
|---|---|
| 缺陷编号 | BUG-REQ001-004 |
| 状态 | 新建 |
| 严重度 / 优先级 | S2 / P1 |
| 发现版本 | commit 8743554 / master（工作区未提交：tests/api/test_quote_price_sync.py 等） |
| 提交人 / 时间 | wendy-luo29 / 2026-11-30 10:05 |
| 关联需求 | REQ-001 |

## 1. 环境
- 环境：测试（dev）
- Base URL：http://192.168.1.71:13100
- 部署版本：未获取

## 2. 地址
- 方法：POST
- 路径：/quote/price_sync
- 完整 URL：http://192.168.1.71:13100/quote/price_sync

## 3. 请求传参
```json
{
  "requestId": "SAC20261130095045711141",
  "ownerId": "BG",
  "orderCode": "TESTSO202611300950457111",
  "carrierStrategyCode": "",
  "shipTo": {
    "country": "AU",
    "state": "NSW",
    "suburb": "Haymarket",
    "postcode": "2000",
    "address1": "456 George Street",
    "address2": ""
  },
  "warehouse": [
    {
      "warehouseCode": "BG03",
      "shipmentCode": "TESTBG20261130095045711141",
      "country": "AU",
      "state": "VIC",
      "suburb": "Maidstone",
      "postcode": "3012",
      "address1": "C 35-77 Emu Road",
      "packages": [
        {
          "length": 0,
          "width": 0,
          "height": 0,
          "weight": 0,
          "items": [
            {
              "sku": "SKU-MULTI-A",
              "qty": 1,
              "length": 50,
              "width": 30,
              "height": 20,
              "weight": 1.0
            },
            {
              "sku": "SKU-MULTI-B",
              "qty": 1,
              "length": 40,
              "width": 25,
              "height": 15,
              "weight": 1.5
            }
          ],
          "packageCode": "QTP20261130095045711141-001"
        }
      ]
    }
  ],
  "isPushWms": 200,
  "pushResultTo": 0,
  "shippingType": 100,
  "closePoboxCheck": 200,
  "carrierIds": [
    "CAR2025062611067266788"
  ]
}
```
- Headers：Content-Type: application/json
- 复现命令：`python -m pytest "tests/api/test_quote_price_sync.py::test_auto_pack_qty" "tests/api/test_quote_price_sync.py::test_multi_sku_pack" -q`

## 4. 返回结果
- HTTP 状态：200
- 耗时：3.14s
- 响应体：
```json
{
  "code": "200",
  "success": true,
  "data_rows": 1,
  "note": "组包落库行 height=15（单 SKU 60×30×15 ×2，规则应为 30）与 20（双 SKU 20+15，规则应为 35），重量累加正确（2.3/2.5）"
}
```
- request-id：
- 日志：reports/.skill-workspaces/20261127_133211/output/pytest_quote_run5.log

## 5. 预期结果
- 引用 AC：AC-14
- 需求原文：需求 §7.1 组包规则：累加高（所有 SKU 高度求和）、qty>1 按 qty 个相同 SKU 参与计算 → 单 SKU×2 应 60×30×30/2.3kg；双 SKU 应 50×35×30/2.5kg
- 实际 vs 预期：实测高取单件最大值（15/20），未按 SKU 数量与件数累加；重量维度累加正确

## 6. 关联用例
| case_id | 用例标题 | AC | 优先级 | 来源 |
|---|---|---|---|---|
| TC-QPS-011 | 包裹层全 0 qty=2 组包 60×30×30 | AC-14 | P1 | testcases/lsp_quote/price_sync.yaml |
| TC-QPS-043 | 多 SKU 组包 50×35×30/2.5kg | AC-14 | P1 | testcases/lsp_quote/price_sync.yaml |

## 7. 附件
- reports/bugs/attachments/BUG-REQ001-011-multi-sku-pack.json

## 8. 原因分析
- 现象：组包落库行 height 等于单件最大高（15/20），非累加值（30/35）
- 直接原因：组包算法高维度取 max 而非累加
- 根本原因：与需求 §7.1「累加高」不符，组包实现与规则存在偏差（重量维度实现正确）
- 证据：pytest xfail D-11（2026-11-27/11-30）：实测 (60.0,30.0,15.0,2.3)，按规则推导 (60.0,30.0,30.0,2.3)
- 待确认：若产品确认组包规则应为“高取 max”，需同步修订 §7.1（当前以需求原文为准判定为缺陷）

## 9. 影响范围
- 受影响范围：所有包裹层全 0（回退 SKU 组包）的多件订单；三边和/最长边判定失真 → 箱规过滤与计费可能错误
- 是否偶现：稳定复现：2026-11-27 首轮 + 2026-11-30 复跑一致（pytest 断言与独立探针双路径）
- 关联功能：组包、箱规校验、计费

## 10. 修复建议 / 验证建议
- 建议：组包高度按 SKU 高度×qty 累加；修复后 TC-QPS-011/043 自动转 PASS
- 回归范围：TC-QPS-011/043 及箱规相关 TC-QPS-014~017

---

# [BUG-REQ001-005] 错误响应状态/包装层与已确认口径不符：业务失败 HTTP 200、空入口 code 为字符串 "null"

| 字段 | 内容 |
|---|---|
| 缺陷编号 | BUG-REQ001-005 |
| 状态 | 待确认 |
| 严重度 / 优先级 | S3 / P2 |
| 发现版本 | commit 8743554 / master（工作区未提交：tests/api/test_quote_price_sync.py 等） |
| 提交人 / 时间 | wendy-luo29 / 2026-11-30 10:05 |
| 关联需求 | REQ-001 |

## 1. 环境
- 环境：测试（dev）
- Base URL：http://192.168.1.71:13100
- 部署版本：未获取

## 2. 地址
- 方法：POST
- 路径：/quote/price_sync
- 完整 URL：http://192.168.1.71:13100/quote/price_sync

## 3. 请求传参
```json
{
  "requestId": "SAC20261130095051950447",
  "ownerId": "BG",
  "orderCode": "TESTSO202611300950519504",
  "carrierStrategyCode": "",
  "shipTo": {
    "country": "AU",
    "state": "NSW",
    "suburb": "Haymarket",
    "postcode": "2000",
    "address1": "456 George Street",
    "address2": ""
  },
  "warehouse": [
    {
      "warehouseCode": "BG03",
      "shipmentCode": "TESTBG20261130095051950447",
      "country": "AU",
      "state": "VIC",
      "suburb": "Maidstone",
      "postcode": "3012",
      "address1": "C 35-77 Emu Road",
      "packages": [
        {
          "length": 60.5,
          "width": 30,
          "height": 15,
          "weight": 1.15,
          "items": [
            {
              "sku": "SKU-WIDGET-AU-001",
              "qty": 1,
              "length": 60.5,
              "width": 30,
              "height": 15,
              "weight": 1.15
            }
          ],
          "packageCode": "QTP20261130095051950447-001"
        }
      ]
    }
  ],
  "isPushWms": 200,
  "pushResultTo": 0,
  "shippingType": 100,
  "closePoboxCheck": 200
}
```
- Headers：Content-Type: application/json
- 复现命令：`python -m pytest "tests/api/test_quote_price_sync.py::test_girth_over_single_carrier_fail" "tests/api/test_quote_price_sync.py::test_empty_strings" "tests/api/test_quote_price_sync.py::test_selection_entry_missing_or_invalid_vir" -q`

## 4. 返回结果
- HTTP 状态：200
- 耗时：0.03s
- 响应体：
```json
{
  "业务失败（超箱规/无收件区域/carrierId 不存在）": {
    "http": 200,
    "code": "500",
    "msg": "quote failed , quote task is calc error.quote ubi-toll-AU.TG"
  },
  "必填空串": {
    "http": 200,
    "code": "400",
    "msg": "Validate failed, [ownerId]: OwnerId must not null"
  },
  "空入口（两字段均不传）": {
    "http": 200,
    "code": "null",
    "msg": "carrierStrategyCode and carrierIds cannot null at the same time"
  }
}
```
- request-id：
- 日志：reports/bugs/attachments/BUG-REQ001-006c-null-entry.json

## 5. 预期结果
- 引用 AC：AC-24/27/39/30/08 响应口径
- 需求原文：需求 §6：code=400 → HTTP 200；code=500 → HTTP 500；2026-11-27 确认必填空串 → HTTP 500；code 恒为字符串状态码
- 实际 vs 预期：业务失败全部 HTTP 200（文档 500）；空串 HTTP 200+400（确认口径 500）；空入口 code 为字符串 "null"（非法包装值）

## 6. 关联用例
| case_id | 用例标题 | AC | 优先级 | 来源 |
|---|---|---|---|---|
| TC-QPS-015 | 三边和 120.01 仅 PRO 整单 500 | AC-24 | P0 | testcases/lsp_quote/price_sync.yaml |
| TC-QPS-028 | 必填空串 → 500 | AC-30 | P0 | testcases/lsp_quote/price_sync.yaml |
| TC-QPS-007 | 入口缺失/VIR 非法 → 500 | AC-08, AC-09 | P1 | testcases/lsp_quote/price_sync.yaml |

## 7. 附件
- reports/bugs/attachments/BUG-REQ001-006-girth-120p01.json
- reports/bugs/attachments/BUG-REQ001-006b-empty-ownerId.json
- reports/bugs/attachments/BUG-REQ001-006c-null-entry.json

## 8. 原因分析
- 现象：三类拒绝场景 HTTP 状态与包装 code 均与 §6 不一致，空入口 code 序列化为字符串 "null"
- 直接原因：全局异常/校验处理器未按 §6 状态码映射；code 字段未做空值序列化防护
- 根本原因：响应包装层实现与需求 §6 状态码约定不一致
- 证据：pytest xfail D-06/D-06b/D-06c（2026-11-27/11-30 稳定）；探针响应原文见附件
- 待确认：若「HTTP 200 + 业务码」为既定实现约定，应反向修订 §6 并复议空串=500 的确认结论

## 9. 影响范围
- 受影响范围：所有失败场景的调用方状态判断（按 HTTP 状态重试/告警会误判）
- 是否偶现：稳定复现：2026-11-27 首轮 + 2026-11-30 复跑一致（pytest 断言与独立探针双路径）
- 关联功能：错误码契约、调用方重试逻辑

## 10. 修复建议 / 验证建议
- 建议：二选一并同步文档：① 按 §6 修正状态映射（500 类返回 HTTP 500）；② 确认 200 口径后修订 §6 与确认结论；另修复 code="null" 序列化
- 回归范围：TC-QPS-007/015/017/019/023/028/037

---

# [BUG-REQ001-006] 多 SKU 组包包裹级 cube_weight 按聚合尺寸计算（13.125），与「按 SKU 累加」口径（11.25）不一致

| 字段 | 内容 |
|---|---|
| 缺陷编号 | BUG-REQ001-006 |
| 状态 | 待确认 |
| 严重度 / 优先级 | S4 / P3 |
| 发现版本 | commit 8743554 / master（工作区未提交：tests/api/test_quote_price_sync.py 等） |
| 提交人 / 时间 | wendy-luo29 / 2026-11-30 10:05 |
| 关联需求 | REQ-001 |

## 1. 环境
- 环境：测试（dev）
- Base URL：http://192.168.1.71:13100
- 部署版本：未获取

## 2. 地址
- 方法：POST
- 路径：/quote/price_sync
- 完整 URL：http://192.168.1.71:13100/quote/price_sync

## 3. 请求传参
```json
标准 1.15kg 单包裹（SKU 60.5×30×15）分别以「包裹层有值」与「包裹层全 0 自动组包」两种形态提交
```
- Headers：Content-Type: application/json
- 复现命令：`python -m pytest "tests/api/test_quote_price_sync.py::test_cube_snapshot_formula" -q`

## 4. 返回结果
- HTTP 状态：200
- 耗时：—
- 响应体：
```json
{
  "口径已确认（2026-11-30 需求方）": "体积重按 SKU 自身尺寸 LWH/4000 计算；组包时按 SKU 累计体积计算包裹级",
  "实测（受控实验，2026-11-30）": [
    {
      "场景": "单 SKU 显式包裹 60.5×30×15",
      "SKU级cw": 6.806,
      "包裹级cw": 6.806,
      "结论": "符合"
    },
    {
      "场景": "qty=2 自动组包 60×30×15",
      "SKU级cw": 6.75,
      "包裹级cw": 13.5,
      "结论": "符合（=6.75×2 累计）"
    },
    {
      "场景": "双 SKU 自动组包（50×30×20 + 40×25×15）",
      "SKU级cw": [
        7.5,
        3.75
      ],
      "包裹级cw": 13.125,
      "结论": "偏离：Σ SKU 值 = 11.25，实测 13.125（=聚合尺寸 50×35×30 / 4000）"
    }
  ],
  "原“6.806 vs 6.75 漂移”结论": "作废——先前对比的是不同尺寸 SKU（60.5×30×15 vs 60×30×15），均符合 LWH/4000"
}
```
- request-id：
- 日志：knowledge/Project-LspQuote/UR-001-20261126/测试用例/脚本文件/pytest_quote_run_20261127.log

## 5. 预期结果
- 引用 AC：AC-16
- 需求原文：2026-11-30 确认：SKU 级 cube_weight = round(LWH/4000,3)；组包时先按 SKU 计算体积重再累加得到包裹级（qty=2 实测 13.5 已验证）
- 实际 vs 预期：多 SKU 组包包裹级实测 13.125（按聚合尺寸 50×35×30 计算），按口径应为 Σ SKU 值 = 11.25

## 6. 关联用例
| case_id | 用例标题 | AC | 优先级 | 来源 |
|---|---|---|---|---|
| TC-QPS-013 | cube/cube_weight 公式快照 | AC-16 | P2 | testcases/lsp_quote/price_sync.yaml |

## 7. 附件
- reports/bugs/attachments/BUG-REQ001-021-cube-snapshot.json

## 8. 原因分析
- 现象：双 SKU 自动组包时包裹级 cube_weight 与「SKU 累加」口径不一致（13.125 vs 11.25）
- 直接原因：多 SKU 组包路径下包裹级体积按聚合三维尺寸计算，未按 SKU 体积累加
- 根本原因：qty 路径已验证按体积累加（13.5=6.75×2），多 SKU 路径未对齐同一口径
- 证据：受控实验（2026-11-30，见 attachments/BUG-REQ001-021-cube-snapshot.json 及本记录实验表）；单 SKU/qty2 场景均符合口径
- 待确认：确认多 SKU 组包包裹级口径后统一实现（若不参与计价，仅影响展示/对账，可低优先级）

## 9. 影响范围
- 受影响范围：包裹层全 0 且含多个不同 SKU 的订单的包裹级体积重展示/对账；单 SKU 与 qty>1 场景已符合口径
- 是否偶现：稳定复现（2026-11-30 受控实验）
- 关联功能：落库快照、下游展示（cube_weight 不参与计价）

## 10. 修复建议 / 验证建议
- 建议：多 SKU 组包包裹级 cube_weight 改为 Σ(SKU LWH/4000 × qty)，与 qty 路径对齐
- 回归范围：TC-QPS-013（单 SKU 已 PASS）/ TC-QPS-043（多 SKU）

---

# [BUG-REQ001-007] 成功响应/落库四处字段与文档不符：msg 空串、bookingCarrierCode/predict_carrier_code 复合值、税与附加费已返回数值

| 字段 | 内容 |
|---|---|
| 缺陷编号 | BUG-REQ001-007 |
| 状态 | 待确认 |
| 严重度 / 优先级 | S3 / P2 |
| 发现版本 | commit 8743554 / master（工作区未提交：tests/api/test_quote_price_sync.py 等） |
| 提交人 / 时间 | wendy-luo29 / 2026-11-30 10:05 |
| 关联需求 | REQ-001 |

## 1. 环境
- 环境：测试（dev）
- Base URL：http://192.168.1.71:13100
- 部署版本：未获取

## 2. 地址
- 方法：POST
- 路径：/quote/price_sync
- 完整 URL：http://192.168.1.71:13100/quote/price_sync

## 3. 请求传参
```json
标准 1.15kg 单包裹（PRO 单询或 PRO+UBI 双询，样例见附件 018 探针 request）
```
- Headers：Content-Type: application/json
- 复现命令：`python -m pytest "tests/api/test_quote_price_sync.py::test_vir_two_carriers_two_layer_best" "tests/api/test_quote_price_sync.py::test_five_table_contract" -q`

## 4. 返回结果
- HTTP 状态：200
- 耗时：—
- 响应体：
```json
{
  "msg": "实测空串（文档 success）",
  "bookingCarrierCode": "实测 ubi-toll-AU.TGE.PRIORITY.PRO 复合值（文档=carrierCode，下游申报唯一编码）",
  "predict_carrier_code": "落库同为复合值（同上）",
  "shippingCostWithTax_surcharge": "实测 21.956/0.0 已返回数值（文档：暂未启用返回 null）"
}
```
- request-id：
- 日志：reports/.skill-workspaces/20261127_133211/output/pytest_quote_run5.log

## 5. 预期结果
- 引用 AC：AC-21 / AC-22 / AC-40
- 需求原文：需求 §3.1/§3.2：msg=success；bookingCarrierCode=carrierCode；shippingCostWithTax/surcharge 暂未启用返回 null
- 实际 vs 预期：四处字段均与文档定义不符

## 6. 关联用例
| case_id | 用例标题 | AC | 优先级 | 来源 |
|---|---|---|---|---|
| TC-QPS-001 | 双承运商择优结构 | AC-01, AC-19, AC-20, AC-21 | P0 | testcases/lsp_quote/price_sync.yaml |
| TC-QPS-038 | 五表落库契约 | AC-22, AC-40, AC-41, AC-42, AC-43, AC-44 | P0 | testcases/lsp_quote/price_sync.yaml |

## 7. 附件
- reports/bugs/attachments/BUG-REQ001-018-unknown-warehouse.json

## 8. 原因分析
- 现象：msg 空串；bookingCarrierCode/predict_carrier_code 为 agent-channel-carrier 拼接复合值；税/附加费字段已启用
- 直接原因：响应组装与落库实现未按文档字段定义
- 根本原因：文档与实现代际差异（文档基于早期契约）
- 证据：pytest 27 passed 用例的实测响应（D-01/02/03/08）；复合值样例 ubi-toll-AU.TGE.PRIORITY.PRO
- 待确认：重点确认 bookingCarrierCode 下游申报消费的编码；若复合值为既定口径，修订 §3.2/§9.3 文档

## 9. 影响范围
- 受影响范围：全部成功响应的调用方解析与下游申报编码消费；msg 断言口径
- 是否偶现：稳定复现：2026-11-27 首轮 + 2026-11-30 复跑一致（pytest 断言与独立探针双路径）
- 关联功能：响应契约、下游申报

## 10. 修复建议 / 验证建议
- 建议：确认 bookingCarrierCode 口径后统一实现或修订 §3.2；msg/surcharge 口径一并裁决并更新文档
- 回归范围：TC-QPS-001/003/038

---

# [BUG-REQ001-008] order_code 落库追加序号后缀：文档上界 32 实际不可用（>24 即报错），且 DB 驱动异常信息透出到 msg

| 字段 | 内容 |
|---|---|
| 缺陷编号 | BUG-REQ001-008 |
| 状态 | 待确认 |
| 严重度 / 优先级 | S3 / P2 |
| 发现版本 | commit 8743554 / master（工作区未提交：tests/api/test_quote_price_sync.py 等） |
| 提交人 / 时间 | wendy-luo29 / 2026-11-30 10:05 |
| 关联需求 | REQ-001 |

## 1. 环境
- 环境：测试（dev）
- Base URL：http://192.168.1.71:13100
- 部署版本：未获取

## 2. 地址
- 方法：POST
- 路径：/quote/price_sync
- 完整 URL：http://192.168.1.71:13100/quote/price_sync

## 3. 请求传参
```json
{
  "requestId": "SAC20261130095209142772",
  "ownerId": "BG",
  "orderCode": "TESTSO20261130095209142772",
  "carrierStrategyCode": "VIR|CAR2025062611067266788",
  "shipTo": {
    "country": "AU",
    "state": "NSW",
    "suburb": "Haymarket",
    "postcode": "2000",
    "address1": "456 George Street",
    "address2": ""
  },
  "warehouse": [
    {
      "warehouseCode": "BG03",
      "shipmentCode": "TESTBG20261130095209142772",
      "country": "AU",
      "state": "VIC",
      "suburb": "Maidstone",
      "postcode": "3012",
      "address1": "C 35-77 Emu Road",
      "packages": [
        {
          "length": 60.5,
          "width": 30,
          "height": 15,
          "weight": 1.15,
          "items": [
            {
              "sku": "SKU-WIDGET-AU-001",
              "qty": 1,
              "length": 60.5,
              "width": 30,
              "height": 15,
              "weight": 1.15
            }
          ],
          "packageCode": "QTP20261130095209142772-001"
        }
      ]
    }
  ],
  "isPushWms": 200,
  "pushResultTo": 0,
  "shippingType": 100,
  "closePoboxCheck": 200
}
```
- Headers：Content-Type: application/json
- 复现命令：`python -m pytest "tests/api/test_quote_price_sync.py::test_length_overflow" -q`

## 4. 返回结果
- HTTP 状态：200
- 耗时：—
- 响应体：
```json
{
  "code": "400",
  "msg": "\n### Error updating database.  Cause: com.mysql.cj.jdbc.exceptions.MysqlDataTruncation: Data truncation: Data too long for column 'order_code' at row ",
  "note": "msg 原文透出 \"### Error updating database. Cause: com.mysql.cj...MysqlDataTruncation: Data truncation: Data too long for column 'order_code'\""
}
```
- request-id：
- 日志：reports/bugs/attachments/BUG-REQ001-004a-ordercode-26chars.json

## 5. 预期结果
- 引用 AC：AC-10 / AC-32（SC-01）
- 需求原文：需求 §2.2：orderCode 最大长度 32（JSON+DB varchar(32) 一致）；§6：msg 为非空业务错误信息（不应透出驱动异常）
- 实际 vs 预期：26 字符（文档上界内）即触发 Data truncation，且异常原文透出

## 6. 关联用例
| case_id | 用例标题 | AC | 优先级 | 来源 |
|---|---|---|---|---|
| TC-QPS-008 | 基础计费双 zone（orderCode 上界） | AC-10, AC-11 | P0 | testcases/lsp_quote/price_sync.yaml |
| TC-QPS-030 | 长度越界 → 500 | AC-32 | P1 | testcases/lsp_quote/price_sync.yaml |

## 7. 附件
- reports/bugs/attachments/BUG-REQ001-004a-ordercode-26chars.json
- reports/bugs/attachments/BUG-REQ001-004b-ordercode-33chars.json

## 8. 原因分析
- 现象：落库 order_code = 入参 + "-<序号>"（约 7 字符，如 TS-001-000027）；输入 >24 字符即 DB 截断异常
- 直接原因：落库前对 order_code 追加序号后缀且未做长度预校验；DB 异常未包装直接透出
- 根本原因：后缀规则未记载于文档（§2.2 称 JSON+DB 均为 32），且缺少入参长度预校验与异常包装
- 证据：2026-11-27 直调探针 + 2026-11-30 探针复现（26/33 字符均 DataTruncation）；DB 实查 order_code varchar(32)、现网最大长度 32
- 待确认：确认后缀规则的业务目的与保留口径（补文档 or 移除后缀）

## 9. 影响范围
- 受影响范围：orderCode 长度 25~32 的合法入参（按文档可传却必然失败）；异常信息泄露内部栈结构
- 是否偶现：稳定复现：2026-11-27 首轮 + 2026-11-30 复跑一致（pytest 断言与独立探针双路径）
- 关联功能：订单号契约、错误信息规范

## 10. 修复建议 / 验证建议
- 建议：① 文档补记后缀规则并把有效上界改为 24/25（或移除后缀）；② 入参长度预校验返回业务错误信息，禁止透出驱动异常
- 回归范围：TC-QPS-008/030

---

# [BUG-REQ001-009] 文档缺记载：min_fee（最低收费）按承运商计费公式适用（新增承运商 PRO 不适用）

| 字段 | 内容 |
|---|---|
| 缺陷编号 | BUG-REQ001-009 |
| 状态 | 待确认 |
| 严重度 / 优先级 | S4 / P3 |
| 发现版本 | commit 8743554 / master（工作区未提交：tests/api/test_quote_price_sync.py 等） |
| 提交人 / 时间 | wendy-luo29 / 2026-11-30 10:05 |
| 关联需求 | REQ-001 |

## 1. 环境
- 环境：测试（dev）
- Base URL：http://192.168.1.71:13100
- 部署版本：未获取

## 2. 地址
- 方法：POST
- 路径：/quote/price_sync
- 完整 URL：http://192.168.1.71:13100/quote/price_sync

## 3. 请求传参
```json
PRO+UBI 1.15kg 单包裹（VIR|CAR2025062611067266788|CAR1772558358570467347）
```
- Headers：Content-Type: application/json
- 复现命令：`python -m pytest "tests/api/test_quote_price_sync.py::test_vir_two_carriers_two_layer_best" -q`

## 4. 返回结果
- HTTP 状态：200
- 耗时：—
- 响应体：
```json
{
  "UBI 行": {
    "shippingCost": 19.074,
    "remark": "BaseFreight:14.76（=min_fee，高于 fee 计算值 11.83）",
    "DB": "lsp_carrier_rate: fee=11.83, per_kilogram_fee=0.35, min_fee=14.76, fuel_rate=0.2923"
  }
}
```
- request-id：
- 日志：reports/.skill-workspaces/20261127_133211/output/pytest_quote_run5.log

## 5. 预期结果
- 引用 AC：AC-02 反算口径
- 需求原文：需求 §7.1：min_fee 是否参与基础运费计算**取决于各承运商自己的计费公式/价卡配置**（参与时 BaseFreight=max(计算值,min_fee)，如 UBI=14.76 生效）；**本轮新增承运商 AU.TGE.PRIORITY.PRO 不适用最低运费**（各段 min_fee=0，2026-11-30 确认）；已于 2026-11-30 补记 §7.1 附注
- 实际 vs 预期：实际 BaseFreight = max(fee 计算值, min_fee)，按文档公式无法复算金额

## 6. 关联用例
| case_id | 用例标题 | AC | 优先级 | 来源 |
|---|---|---|---|---|
| TC-QPS-001 | 双承运商择优结构 | AC-02 | P0 | testcases/lsp_quote/price_sync.yaml |

## 7. 附件
- reports/bugs/attachments/BUG-REQ001-011-multi-sku-pack.json

## 8. 原因分析
- 现象：UBI 基础运费 14.76 = min_fee 而非 fee 11.83
- 直接原因：计费实现含 min_fee 下限保护
- 根本原因：需求文档计费公式未记载 min_fee 语义与适用条件（按承运商公式决定；PRO 各段 min_fee=0 故新增承运商场景不暴露）；2026-11-30 已确认适用边界并补记
- 证据：UBI remark BaseFreight:14.76 与 lsp_carrier_rate 实查一致（2026-11-27/11-30）；测试反算按 max(fee, min_fee) 适配后 PASS
- 待确认：无需实现改动：PRO 各段 min_fee=0 即天然不适用；文档附注已补

## 9. 影响范围
- 受影响范围：配了 min_fee 的承运商（现网 UBI 系）计费金额反算与对账
- 是否偶现：稳定复现：2026-11-27 首轮 + 2026-11-30 复跑一致（pytest 断言与独立探针双路径）
- 关联功能：计费公式、文档完整性

## 10. 修复建议 / 验证建议
- 建议：文档已补记（§7.1 附注：min_fee 是否适用取决于承运商计费公式；新增承运商 PRO 不适用）；实现无需改动
- 回归范围：TC-QPS-001/009

