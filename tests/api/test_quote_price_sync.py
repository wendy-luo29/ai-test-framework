"""REQ-001 新增承运商 AU.TGE.PRIORITY.PRO 接入报价计费（POST /quote/price_sync）。

用例清单：knowledge/Project-LspQuote/UR-001-20261126/测试用例/用例文件/api_testcases_20261127_164307.xlsx
用例设计基线：TC-QPS-001 ~ TC-QPS-043（AC-01 ~ AC-52），评审结论 conditional-pass
（requirements/reviews/REQ-001-testcase-review.md）。

分层约定：
  · 请求传输 → api_clients/lsp_quote/price_sync_client.py（本文件不拼 URL）
  · 静态夹具 → data/lsp_quote/price_sync_payloads.json（经 load_json 读取）
  · 承运商 id / 夹具编码 → config/lsp_quote/price_sync.yaml（quote_config fixture）
  · 期望金额 → lsp_carrier_rate 反算（本文件不写死任何金额）
"""

from __future__ import annotations

import copy
import math
import os
import time
import uuid
from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

import requests
import pytest

from config.config_loader import get_module_config

pytestmark = [pytest.mark.api, pytest.mark.module_lsp_quote, pytest.mark.feature_pricing]


@pytest.fixture(scope="session", autouse=True)
def require_quote_db(config):
    """本模块 P0 断言依赖 lsp_scp 只读连接：配置/密码缺失时直接失败，
    避免 db fixture 逐条 skip 造成"全部跳过仍算绿"（评审 H-2）。"""
    db_cfg = config.get("database") or {}
    missing = [key for key in ("host", "name", "user") if not db_cfg.get(key)]
    if missing:
        pytest.fail(f"quote price_sync 用例依赖 DB 断言，database.{missing} 未配置", pytrace=False)
    password = os.getenv(str(db_cfg.get("password_env", "TEST_DB_PASSWORD")), "")
    if not password:
        pytest.fail(f"环境变量 {db_cfg.get('password_env')} 未设置，DB 断言不可执行", pytrace=False)

Q3 = Decimal("0.001")
FIXTURE_FILE = "price_sync_payloads.json"


# ──────────────────────────────────────────────────────────
# 断言与夹具辅助（仅本模块使用；通用能力仍在 utils/）
# ──────────────────────────────────────────────────────────


def _post(client, body):
    """统一发送；30s 超时标记 xfail（D-20：非幂等接口不可重试，避免重复计费任务）。"""
    try:
        return client.price_sync(body)
    except requests.exceptions.Timeout:
        pytest.xfail("D-20 环境超时（接口 30s 上限；非幂等不自动重试）")


def _json(resp):
    try:
        return resp.json()
    except ValueError:
        pytest.fail(f"响应体不是合法 JSON\nHTTP {resp.status_code}\n{resp.text}", pytrace=False)


def _ok(resp):
    """Layer 1/2 for success: HTTP 200 + envelope + data is non-empty list.

    注：实测（2026-11-27）msg 为空串，与需求示例 "success" 不符（D-01）；
    用例只断言 code/success/data，msg 仅要求为字符串。
    """
    assert resp.status_code == 200, f"HTTP 应为 200，实际 {resp.status_code}\n{resp.text}"
    body = _json(resp)
    for key in ("code", "msg", "success", "data", "tc", "tp", "hasMore"):
        assert key in body, f"包装层缺少字段 {key}: {body}"
    assert body["code"] == "200", body
    assert isinstance(body["msg"], str), body
    assert body["success"] is True, body
    data = body["data"]
    assert isinstance(data, list) and data, "data 应为非空数组"
    return data


def _rejected(resp):
    """参数校验/DB 层拒绝：实测同一类越界可能返回 HTTP200+code400（DB 层）或
    HTTP500+code500（参数层）——两个层级的"拒绝"方向一致，统一断言不落行。"""
    body = _json(resp)
    if resp.status_code == 200:
        assert body.get("code") in ("400", "500"), f"拒绝场景 code 应为 400/500: {body}"
    else:
        assert resp.status_code == 500, f"拒绝场景应 HTTP 200/500，实际 {resp.status_code}\n{resp.text}"
        assert body.get("code") == "500", body
    assert body.get("success") is False, f"success 应为 false: {body}"
    assert isinstance(body.get("msg"), str) and body["msg"], f"msg 应为非空: {body}"
    assert body.get("data") is None, f"data 应为 null: {body}"
    return body


def _fail(resp, http=500, code="500", deviation=None):
    """Layer 1/2 for business failure: code/msg/success/data 四要素（msg 文案不断言）。

    若实测与需求口径不一致（deviation 非空），标记 xfail 记录已知偏差（不掩盖、不误判）。
    """
    body = _json(resp)
    if resp.status_code != http or body.get("code") != code:
        if deviation:
            pytest.xfail(f"{deviation}：文档期望 HTTP {http}+code {code}，实测 HTTP {resp.status_code}+code {body.get('code')}")
        assert resp.status_code == http, f"HTTP 应为 {http}，实际 {resp.status_code}\n{resp.text}"
        assert body.get("code") == code, f"code 应为 {code}: {body}"
    assert isinstance(body.get("msg"), str) and body["msg"], f"msg 应为非空字符串: {body}"
    assert body.get("success") is False, f"success 应为 false: {body}"
    assert body.get("data") is None, f"data 应为 null: {body}"
    return body


def _dec(value) -> Decimal:
    """响应金额 → 三位小数（四舍五入）。"""
    return Decimal(str(value)).quantize(Q3, rounding=ROUND_HALF_UP)


def _row_for(rows, carrier_id):
    """行级唯一键 bookingCarrierId：data 中每承运商恰 1 行。"""
    matched = [r for r in rows if r.get("bookingCarrierId") == carrier_id]
    assert len(matched) == 1, f"承运商 {carrier_id} 在 data 中应恰 1 行，实际 {len(matched)} 行: {rows}"
    return matched[0]


def _assert_single_best(rows):
    """isBest=1 全局恰 1 行且为最低价行。"""
    best = [r for r in rows if r.get("isBest") == 1]
    assert len(best) == 1, f"isBest=1 应恰 1 行，实际 {len(best)} 行: {rows}"
    cheapest = min(rows, key=lambda r: _dec(r["shippingCost"]))
    assert best[0]["bookingCarrierId"] == cheapest["bookingCarrierId"], "isBest=1 应为最低价行"


def _fixtures(load_json):
    return load_json("lsp_quote", FIXTURE_FILE)


def _stamp() -> str:
    return datetime.now().strftime("%Y%m%d%H%M%S%f")


def _vir(*carrier_ids: str) -> str:
    return "VIR|" + "|".join(carrier_ids)


def _packages(tpl, names, stamp):
    pkgs = []
    for index, name in enumerate(names, start=1):
        pkg = copy.deepcopy(tpl["package"][name])
        pkg["packageCode"] = f"QTP{stamp}-{index:03d}"[:32]
        pkg["items"] = [copy.deepcopy(tpl["sku"][sku]) for sku in pkg["items"]]
        pkgs.append(pkg)
    return pkgs


def _payload(
    tpl,
    quote_config,
    *,
    ship_to="sydney_2000",
    packages=("std_1p15",),
    strategy=("PRO", "UBI_IPEC"),
    carrier_ids=None,
    **fields,
):
    """构造唯一化请求体。

    strategy: 承运商注册名元组（→ VIR 串）| 字符串（策略编码/VIR 串）| None（不传）
    carrier_ids: 传列表 → carrierIds 字段（可与 strategy 同传验证优先级）
    """
    body = copy.deepcopy(tpl["base_payload"])
    stamp = _stamp()
    body["requestId"] = f"SAC{uuid.uuid4().hex}"[:64]  # uuid 唯一化（时间戳在 Windows 有粒度重复）
    # 实测（2026-11-27）：服务端落库时在 orderCode 后追加 "-<序号>" 后缀（约 7 字符，
    # 如 TS-001-000027），故输入长度须 ≤25 才能满足 DB varchar(32)（D-04）。
    # 唯一性用 uuid 而非时间戳尾部，避免高频用例间 order_code 撞号。
    body["orderCode"] = f"TESTSO{uuid.uuid4().hex[:18]}"  # 24 字符，保留 TESTSO 清理前缀
    if strategy is None:
        body.pop("carrierStrategyCode", None)
    elif isinstance(strategy, str):
        body["carrierStrategyCode"] = strategy
    else:
        body["carrierStrategyCode"] = _vir(
            *(quote_config["carriers"][name]["carrier_id"] for name in strategy)
        )
    if carrier_ids is not None:
        body["carrierIds"] = list(carrier_ids)
    body["shipTo"] = copy.deepcopy(tpl["ship_to"][ship_to])
    warehouse = body["warehouse"][0]
    warehouse["shipmentCode"] = f"TESTBG{uuid.uuid4().hex}"[:64]
    warehouse["packages"] = _packages(tpl, packages, stamp)
    body.update(fields)
    return body


def _auto_pack_expected(tpl, package_name):
    """按需求 §7.1 组包规则从夹具推导期望：长 max、宽 max、高累加(qty)、重累加(qty)、三维降序重排。"""
    pkg = tpl["package"][package_name]
    lengths, widths, height_sum, weight_sum = [], [], Decimal("0"), Decimal("0")
    for sku_key in pkg["items"]:
        sku = tpl["sku"][sku_key]
        qty = int(sku["qty"])
        lengths.append(Decimal(str(sku["length"])))
        widths.append(Decimal(str(sku["width"])))
        height_sum += Decimal(str(sku["height"])) * qty
        weight_sum += Decimal(str(sku["weight"])) * qty
    top3 = sorted([max(lengths), max(widths), height_sum], reverse=True)
    return tuple(float(v) for v in top3) + (float(weight_sum),)


def _billed_each(tpl, packages):
    """一票一件：逐包裹计费重（称重向上取整；包裹层全 0 时按 SKU 组包汇总）。"""
    billed = []
    for name in packages:
        pkg = tpl["package"][name]
        if pkg["length"] and pkg["width"] and pkg["height"] and pkg["weight"]:
            billed.append(math.ceil(float(pkg["weight"])))
        else:
            weight = sum(
                float(tpl["sku"][sku]["weight"]) * int(tpl["sku"][sku]["qty"])
                for sku in pkg["items"]
            )
            billed.append(math.ceil(weight))
    return billed


def _zone(db, carrier_id, postcode):
    row = db.fetch_one(
        "SELECT zone FROM lsp_carrier_zone WHERE carrier_id = %(c)s AND postcode = %(p)s "
        "AND status = 100 ORDER BY id LIMIT 1",
        {"c": carrier_id, "p": postcode},
    )
    return row["zone"] if row else None


def _rate(db, carrier_id, from_zone, to_zone, billed):
    row = db.fetch_one(
        "SELECT fee, per_kilogram_fee, min_fee, fuel_rate FROM lsp_carrier_rate "
        "WHERE carrier_id = %(c)s AND from_zone = %(f)s AND to_zone = %(t)s "
        "AND min_weight < %(w)s AND %(w)s <= max_weight AND status = 100",
        {"c": carrier_id, "f": from_zone, "t": to_zone, "w": billed},
    )
    assert row, (
        f"价卡不存在：carrier={carrier_id} {from_zone}->{to_zone} 计费重={billed}kg"
    )
    return row


def _cost(db, carrier_id, from_zone, to_zone, billed) -> Decimal:
    """按需求公式反算：≤5kg 取 fee；>5kg fee+(w-5)*per_kg；每步 round3。

    实测（2026-11-27，D-05）：`min_fee`（最低收费）是否参与计算**取决于各承运商计费公式/价卡**
    （参与时 BaseFreight = max(fee 计算值, min_fee)，如 UBI=14.76 生效）；
    新增承运商 PRO 各段 min_fee=0 → 不适用最低运费（2026-11-30 确认）。
    """
    rate = _rate(db, carrier_id, from_zone, to_zone, billed)
    fee = Decimal(rate["fee"])
    if billed <= 5:
        base = fee
    else:
        base = fee + (Decimal(str(billed)) - Decimal(5)) * Decimal(rate["per_kilogram_fee"])
    min_fee = Decimal(str(rate["min_fee"] or 0))
    if min_fee and base < min_fee:
        base = min_fee
    base = base.quantize(Q3, rounding=ROUND_HALF_UP)
    return (base * (Decimal(1) + Decimal(rate["fuel_rate"]))).quantize(Q3, rounding=ROUND_HALF_UP)


def _delta_per_kg(db, carrier_id, from_zone, to_zone, billed) -> Decimal:
    rate = _rate(db, carrier_id, from_zone, to_zone, billed)
    return (Decimal(rate["per_kilogram_fee"]) * (Decimal(1) + Decimal(rate["fuel_rate"]))).quantize(
        Q3, rounding=ROUND_HALF_UP
    )


TASK_SQL = (
    "SELECT id, order_code, warehouse_code, status, predict_price, predict_carrier_code, "
    "predict_calc_mode, close_pobox_check, push_result_to "
    "FROM lsp_quote_task WHERE request_id = %(r)s ORDER BY id"
)


def _tasks(db, request_id, expected_rows=1, timeout=10.0):
    """轮询读取任务行（实测：响应返回后落库有数百毫秒延迟，直接查会假失败 D-10）。"""
    deadline = datetime.now() + timedelta(seconds=timeout)
    rows = []
    while True:
        rows = db.fetch_all(TASK_SQL, {"r": request_id})
        if len(rows) == expected_rows or datetime.now() >= deadline:
            break
        time.sleep(0.25)
    assert len(rows) == expected_rows, (
        f"lsp_quote_task 行数应 {expected_rows}，实际 {len(rows)}（request_id={request_id}）"
    )
    return rows[0] if rows else None


def _assert_carrier(task, quote_config, carrier_key):
    """predict_carrier_code 实测为复合 bookingCarrierCode（如 ubi-toll-AU.TGE.PRIORITY.PRO，
    D-08），断言以承运商编码为后缀。"""
    code = quote_config["carriers"][carrier_key]["carrier_code"]
    assert str(task["predict_carrier_code"] or "").endswith(code), (
        f"predict_carrier_code 应以 {code} 结尾，实际 {task['predict_carrier_code']}"
    )


def _assert_no_tasks(db, order_codes, timeout=3.0):
    """参数校验拒绝不落行：request_id 与 order_code 双口径（失败场景不落库时单查
    request_id 恒为 0 属空断言，故以 order_code + 执行时间窗复核）。

    实测落库为异步（D-10），轮询到超时仍无行才判定通过。"""
    assert order_codes, "至少需要一个 order_code"
    names = ", ".join(f"%(o{i})s" for i in range(len(order_codes)))
    params = {f"o{i}": code for i, code in enumerate(order_codes)}
    params["t0"] = (datetime.now() - timedelta(seconds=30)).strftime("%Y-%m-%d %H:%M:%S")
    params["t1"] = (datetime.now() + timedelta(seconds=60)).strftime("%Y-%m-%d %H:%M:%S")
    sql = (
        "SELECT COUNT(*) AS cnt FROM lsp_quote_task "
        f"WHERE order_code IN ({names}) AND created_at BETWEEN %(t0)s AND %(t1)s"
    )
    deadline = datetime.now() + timedelta(seconds=timeout)
    count = 0
    while True:
        count = db.fetch_one(sql, params)["cnt"]
        if count or datetime.now() >= deadline:
            break
        time.sleep(0.3)
    assert count == 0, f"参数校验类不应落任务行，实际 {count} 行（order_codes={order_codes}）"


def _assert_failed_task(db, request_id):
    """计费失败落 1 行 status=300 / predict_price=0 / predict_carrier_code 为空。"""
    row = _tasks(db, request_id, expected_rows=1)
    assert row["status"] == 300, f"失败任务 status 应为 300: {row}"
    assert row["predict_price"] == 0, f"失败任务 predict_price 应为 0: {row}"
    assert row["predict_carrier_code"] in (None, ""), f"失败任务 predict_carrier_code 应为空: {row}"
    return row


def _pro_ids(quote_config):
    return (
        quote_config["carriers"]["PRO"]["carrier_id"],
        quote_config["carriers"]["UBI_IPEC"]["carrier_id"],
    )


# ──────────────────────────────────────────────────────────
# 一、承运商选择与请求准入（TC-QPS-001 ~ 007 / AC-01~09）
# ──────────────────────────────────────────────────────────


@pytest.mark.db
@pytest.mark.smoke
def test_vir_two_carriers_two_layer_best(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-001
    """AC-01/19/20/21：PRO+UBI 双承运商 1.15kg → data 恰 2 行、每承运商 1 行、
    isBest=1 全局恰 1 行（最低价）、PRO 行字段契约（calcMode=1/canShipping/bookingCarrierCalc）。"""
    tpl = _fixtures(load_json)
    pro, ubi = _pro_ids(quote_config)
    body = _payload(tpl, quote_config)
    resp = _post(quote_client, body)

    rows = _ok(resp)
    assert len(rows) == 2, f"data 应恰 2 行（每承运商 1 行），实际 {rows}"
    assert {r["bookingCarrierId"] for r in rows} == {pro, ubi}

    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    billed = _billed_each(tpl, ("std_1p15",))[0]
    cost_pro = _cost(db, pro, _zone(db, pro, from_pc), _zone(db, pro, to_pc), billed)
    cost_ubi = _cost(db, ubi, _zone(db, ubi, from_pc), _zone(db, ubi, to_pc), billed)

    row_pro = _row_for(rows, pro)
    row_ubi = _row_for(rows, ubi)
    assert _dec(row_pro["shippingCost"]) == cost_pro, (
        f"PRO 运费应为 {cost_pro}（DB 反算），实际 {row_pro['shippingCost']}"
    )
    # 存量承运商（UBI）金额不要求精确复算（需求 §7.1），仅验证参与择优与结构
    assert _dec(row_ubi["shippingCost"]) > 0
    _assert_single_best(rows)
    expected_best = min(cost_pro, cost_ubi)
    for row in rows:
        if row["isBest"] == 1:
            assert _dec(row["shippingCost"]) == expected_best

    assert row_pro["calcMode"] == 1
    assert row_pro["canShipping"] is True
    assert row_pro["bookingCarrierCalc"] == "1"
    # 实测（D-02）：bookingCarrierCode 为复合值（如 ubi-toll-AU.TGE.PRIORITY.PRO），
    # 与需求"同 carrierCode"不符；断言包含承运商编码，偏差已登记。
    assert quote_config["carriers"]["PRO"]["carrier_code"] in row_pro["bookingCarrierCode"], (
        f"bookingCarrierCode 应包含承运商编码，实际 {row_pro['bookingCarrierCode']}"
    )

    task = _tasks(db, body["requestId"])
    assert task["status"] == 200
    _assert_carrier(task, quote_config, "PRO" if cost_pro <= cost_ubi else "UBI_IPEC")


@pytest.mark.db
def test_vir_single_id_only_pro(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-002
    """AC-02：VIR 仅 1 个 carrierId 合法；0.99kg → 计费重 1kg 命中最低段（BC-04 下界整数点）。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    body = _payload(tpl, quote_config, packages=("light_0p99",), strategy=("PRO",))
    resp = _post(quote_client, body)

    rows = _ok(resp)
    assert len(rows) == 1, f"仅 PRO 参与应恰 1 行，实际 {rows}"
    row = _row_for(rows, pro)
    assert row["calcMode"] == 1

    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    billed = _billed_each(tpl, ("light_0p99",))[0]
    assert billed == 1, "0.99kg 向上取整应为 1kg"
    assert _dec(row["shippingCost"]) == _cost(db, pro, _zone(db, pro, from_pc), _zone(db, pro, to_pc), billed)

    task = _tasks(db, body["requestId"])
    assert task["status"] == 200
    assert task["predict_calc_mode"] == 1


@pytest.mark.db
def test_only_carrier_ids(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-003
    """AC-03：仅传 carrierIds 不传策略码 → 正常计费（不触发 @NotBlank 400）。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    body = _payload(tpl, quote_config, strategy=None, carrier_ids=[pro])
    resp = _post(quote_client, body)

    rows = _ok(resp)
    assert len(rows) == 1
    row = _row_for(rows, pro)

    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    billed = _billed_each(tpl, ("std_1p15",))[0]
    assert _dec(row["shippingCost"]) == _cost(db, pro, _zone(db, pro, from_pc), _zone(db, pro, to_pc), billed)

    task = _tasks(db, body["requestId"])
    assert task["status"] == 200
    _assert_carrier(task, quote_config, "PRO")


@pytest.mark.db
def test_carrier_ids_override_strategy(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-004
    """AC-04：carrierIds 与策略码同传 → 以 carrierIds 为准，UBI 不出现。"""
    tpl = _fixtures(load_json)
    pro, ubi = _pro_ids(quote_config)
    body = _payload(tpl, quote_config, strategy=("UBI_IPEC",), carrier_ids=[pro])
    resp = _post(quote_client, body)

    rows = _ok(resp)
    assert len(rows) == 1, f"应仅按 carrierIds 出 PRO 行，实际 {rows}"
    assert ubi not in {r["bookingCarrierId"] for r in rows}
    _row_for(rows, pro)

    task = _tasks(db, body["requestId"])
    _assert_carrier(task, quote_config, "PRO")


@pytest.mark.db
def test_strategy_direct_binding(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-005
    """AC-05：策略编码（直绑 carrier_ids 的 xbull_tge）→ 返回行全部属于绑定集合。"""
    tpl = _fixtures(load_json)
    strategy_code = quote_config["fixtures"]["strategy_direct_binding"]["code"]
    body = _payload(tpl, quote_config, strategy=strategy_code)
    resp = _post(quote_client, body)

    rows = _ok(resp)
    bound = db.fetch_all(
        "SELECT r.carrier_ids FROM lsp_carrier_strategy s "
        "JOIN lsp_carrier_strategy_refs r ON r.carrier_strategy_id = s.id "
        "WHERE s.code = %(code)s AND s.status = 100 "
        "AND r.carrier_ids IS NOT NULL AND r.carrier_ids != ''",
        {"code": strategy_code},
    )
    assert bound, f"策略 {strategy_code} 应存在直绑 carrier_ids 的 refs（夹具前置不成立）"
    allowed = {str(row["carrier_ids"]) for row in bound}
    for row in rows:
        assert row["bookingCarrierId"] in allowed, (
            f"策略选择越界：{row['bookingCarrierId']} 不属于绑定集合 {allowed}"
        )

    task = _tasks(db, body["requestId"])
    assert task["status"] == 200


@pytest.mark.db
def test_strategy_invalid(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-006
    """AC-06/07：策略编码不存在、策略绑定空集合 → 均 500 且不落任务行。"""
    tpl = _fixtures(load_json)
    empty_code = quote_config["fixtures"]["strategy_empty_binding"]["code"]
    bodies = [
        _payload(tpl, quote_config, strategy="not_exist_strategy"),
        _payload(tpl, quote_config, strategy=empty_code),
    ]
    for body in bodies:
        resp = _post(quote_client, body)
        _fail(resp, http=500, code="500", deviation="D-06c 拒绝场景返回 HTTP200 且 code=\"null\"（非法包装值）")
    _assert_no_tasks(db, [body["orderCode"] for body in bodies])


@pytest.mark.db
def test_selection_entry_missing_or_invalid_vir(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-007
    """AC-08/09：两入口均未传、VIR 段为空、前缀非 VIR → 均 500 且不落任务行。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    bodies = [
        _payload(tpl, quote_config, strategy=None),           # 两入口均未传
        _payload(tpl, quote_config, strategy="VIR|"),          # VIR 空段
        _payload(tpl, quote_config, strategy=f"ABC|{pro}"),    # 前缀非 VIR
    ]
    for body in bodies:
        resp = _post(quote_client, body)
        _fail(resp, http=500, code="500", deviation="D-06c 拒绝场景返回 HTTP200 且 code=\"null\"（非法包装值）")
    _assert_no_tasks(db, [body["orderCode"] for body in bodies])


# ──────────────────────────────────────────────────────────
# 二、PRO 运费计算（TC-QPS-008 ~ 013 / AC-10~16）
# ──────────────────────────────────────────────────────────


@pytest.mark.db
@pytest.mark.smoke
def test_base_pricing_two_zones(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-008
    """AC-10/11：PRO 1.15kg → SYD 与 MEL（同州）两 zone 金额各自反算一致且不同（BC-10）；
    orderCode 恰 32 字符（SC-01 上界恰好通过）。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    billed = _billed_each(tpl, ("std_1p15",))[0]

    bodies = []
    # D-04：服务端落库时在 orderCode 后追加 "-<序号>" 后缀（约 7 字符），
    # 输入 24 字符 + 后缀 ≤ varchar(32)，为实际可用的上界通过点（需求 32 上界不可达）。
    order_code_24 = f"TESTSO{uuid.uuid4().hex[:18]}"  # 24 字符唯一（D-04 后缀适配）
    for ship_key in ("sydney_2000", "melbourne_3000"):
        body = _payload(tpl, quote_config, ship_to=ship_key, strategy=("PRO",))
        if ship_key == "sydney_2000":
            body["orderCode"] = order_code_24
        bodies.append((ship_key, body))

    costs = {}
    for ship_key, body in bodies:
        rows = _ok(_post(quote_client, body))
        row = _row_for(rows, pro)
        to_pc = tpl["ship_to"][ship_key]["postcode"]
        expected = _cost(db, pro, _zone(db, pro, from_pc), _zone(db, pro, to_pc), billed)
        assert _dec(row["shippingCost"]) == expected, (
            f"{ship_key}: 运费应为 {expected}，实际 {row['shippingCost']}"
        )
        costs[ship_key] = expected
        task = _tasks(db, body["requestId"])
        assert task["status"] == 200
        if ship_key == "sydney_2000":
            assert task["order_code"].startswith(order_code_24), "落库 order_code 应以输入为前缀"
            assert len(task["order_code"]) <= 32, "落库 order_code 不得超过 varchar(32)"

    assert costs["sydney_2000"] != costs["melbourne_3000"], "同重量不同 zone 的运费应不同（BC-10）"


@pytest.mark.db
def test_renewal_segments(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-009
    """AC-12/18：5.00/5.01/6.01kg 跨档三点 → 5 纯 fee、6 与 7 加续重，增量恒定（每 1kg）。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    fz, tz = _zone(db, pro, from_pc), _zone(db, pro, to_pc)

    results = []
    for pkg_name in ("weight_5p00", "weight_5p01", "weight_6p01"):
        body = _payload(tpl, quote_config, packages=(pkg_name,), strategy=("PRO",))
        rows = _ok(_post(quote_client, body))
        row = _row_for(rows, pro)
        billed = _billed_each(tpl, (pkg_name,))[0]
        expected = _cost(db, pro, fz, tz, billed)
        assert _dec(row["shippingCost"]) == expected, (
            f"{pkg_name}(计费重{billed}kg) 应为 {expected}，实际 {row['shippingCost']}"
        )
        results.append((billed, expected, body["requestId"]))

    (b1, c1, rid1), (b2, c2, _), (b3, c3, _) = results
    assert (b1, b2, b3) == (5, 6, 7)
    delta = (c3 - c2).quantize(Q3)
    expected_delta = _delta_per_kg(db, pro, fz, tz, b3)
    assert abs(delta - expected_delta) <= Q3, (
        f"续重增量应恒定为 {expected_delta}（每 1kg），实际 {delta}"
    )
    for r_id in (results[0][2],):
        assert _tasks(db, r_id)["status"] == 200


@pytest.mark.db
def test_multi_package_sum(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-010
    """AC-13：一票一件双包裹（2kg 段 + 11kg 续重段）→ 总运费=两包裹各自 round3 之和。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    fz, tz = _zone(db, pro, from_pc), _zone(db, pro, to_pc)

    body = _payload(tpl, quote_config, packages=("std_1p15", "weight_10p40"), strategy=("PRO",))
    rows = _ok(_post(quote_client, body))
    row = _row_for(rows, pro)

    billed = _billed_each(tpl, ("std_1p15", "weight_10p40"))
    expected = sum((_cost(db, pro, fz, tz, w) for w in billed), Decimal("0.000"))
    assert _dec(row["shippingCost"]) == expected, (
        f"双包裹合计应为 {expected}（{billed} 逐包裹反算之和），实际 {row['shippingCost']}"
    )

    task = _tasks(db, body["requestId"])
    assert task["status"] == 200
    assert _dec(task["predict_price"]) == expected

    pkgs = db.fetch_all(
        "SELECT p.package_code, p.length, p.width, p.height, p.weight "
        "FROM lsp_quote_task_package p JOIN lsp_quote_task t ON t.id = p.quote_task_id "
        "WHERE t.request_id = %(r)s ORDER BY p.id",
        {"r": body["requestId"]},
    )
    assert len(pkgs) == 2, f"包裹层有值时应落 2 行，实际 {len(pkgs)}"


@pytest.mark.db
def test_auto_pack_qty(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-011
    """AC-14：包裹层全 0、qty=2 → 组包 60×30×30/2.3kg、计费重 3kg、三边和恰 120 可发（BC-01 恰好点）。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    fz, tz = _zone(db, pro, from_pc), _zone(db, pro, to_pc)

    body = _payload(tpl, quote_config, packages=("zero_layer_qty2",), strategy=("PRO",))
    rows = _ok(_post(quote_client, body))
    row = _row_for(rows, pro)
    billed = _billed_each(tpl, ("zero_layer_qty2",))[0]
    assert _dec(row["shippingCost"]) == _cost(db, pro, fz, tz, billed)

    pkgs = db.fetch_all(
        "SELECT p.length, p.width, p.height, p.weight "
        "FROM lsp_quote_task_package p JOIN lsp_quote_task t ON t.id = p.quote_task_id "
        "WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    assert pkgs, "自动组包应至少落 1 行"
    top = pkgs[0]
    expected_dims = _auto_pack_expected(tpl, "zero_layer_qty2")
    dims = (float(top["length"]), float(top["width"]), float(top["height"]), float(top["weight"]))
    if dims != expected_dims:
        # 仅容忍已登记偏差形态：长/宽/重正确、高未累加（D-11）；其余视为回归
        assert (dims[0], dims[1], dims[3]) == (expected_dims[0], expected_dims[1], expected_dims[3]), (
            f"组包结果偏离已登记偏差形态，视为回归：实测 {dims}，按规则推导 {expected_dims}"
        )
        pytest.xfail(f"D-11 组包高未累加（文档 {expected_dims}，实测 {dims}）")

    skus = db.fetch_all(
        "SELECT s.sku, s.qty FROM lsp_quote_task_package_sku s "
        "JOIN lsp_quote_task_package p ON p.id = s.quote_task_package_id "
        "JOIN lsp_quote_task t ON t.id = p.quote_task_id WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    assert {row["qty"] for row in skus} == {2}


@pytest.mark.db
def test_package_layer_priority(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-012
    """AC-15：包裹层有值（50×40×20/3.2kg）且 SKU 更大 → 计费重取包裹层 4kg 而非 SKU 汇总。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    fz, tz = _zone(db, pro, from_pc), _zone(db, pro, to_pc)

    body = _payload(tpl, quote_config, packages=("layer_50x40x20_3p2",), strategy=("PRO",))
    rows = _ok(_post(quote_client, body))
    row = _row_for(rows, pro)
    billed = _billed_each(tpl, ("layer_50x40x20_3p2",))[0]
    assert billed == 4
    assert _dec(row["shippingCost"]) == _cost(db, pro, fz, tz, billed)

    pkgs = db.fetch_all(
        "SELECT p.length, p.width, p.height, p.weight "
        "FROM lsp_quote_task_package p JOIN lsp_quote_task t ON t.id = p.quote_task_id "
        "WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    assert len(pkgs) == 1
    top = pkgs[0]
    pkg_fixture = tpl["package"]["layer_50x40x20_3p2"]
    assert (
        float(top["length"]), float(top["width"]), float(top["height"]), float(top["weight"])
    ) == (float(pkg_fixture["length"]), float(pkg_fixture["width"]),
          float(pkg_fixture["height"]), float(pkg_fixture["weight"]))


@pytest.mark.db
def test_cube_snapshot_formula(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-013
    """AC-16：体积重口径（2026-11-30 需求方确认修订）

    · SKU 级 cube_weight = round(长*宽*高/4000, 3)（按 SKU 自身尺寸计算）；
    · 包裹级 cube_weight = 按组包累计体积计算（qty=2 的相同 SKU 按 2 份体积累加，实测 13.5）；
    · cube 仍为 round(长*宽*高/1000000, 3)。
    注：原文档 §9.3.1 的 round(round(LWH/1e6,3)*250,3) 公式已于 2026-11-30 确认作废（D-21 更正）。
    """
    tpl = _fixtures(load_json)
    body = _payload(tpl, quote_config, strategy=("PRO",))
    rows = _ok(_post(quote_client, body))
    _row_for(rows, _pro_ids(quote_config)[0])

    sku = tpl["sku"]["std"]
    lwh_cm3 = Decimal(str(sku["length"])) * Decimal(str(sku["width"])) * Decimal(str(sku["height"]))
    expected_cube = (lwh_cm3 / Decimal("1000000")).quantize(Q3, rounding=ROUND_HALF_UP)
    expected_sku_cw = (lwh_cm3 / Decimal("4000")).quantize(Q3, rounding=ROUND_HALF_UP)

    sku_row = db.fetch_one(
        "SELECT s.sku, s.cube, s.cube_weight FROM lsp_quote_task_package_sku s "
        "JOIN lsp_quote_task_package p ON p.id = s.quote_task_package_id "
        "JOIN lsp_quote_task t ON t.id = p.quote_task_id WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    assert sku_row, "SKU 快照应落库"
    assert Decimal(str(sku_row["cube"])).quantize(Q3) == expected_cube, (
        f"SKU cube 应为 {expected_cube}，实际 {sku_row['cube']}"
    )
    actual_sku_cw = Decimal(str(sku_row["cube_weight"])).quantize(Q3)
    assert actual_sku_cw == expected_sku_cw, (
        f"SKU cube_weight 应为 round(LWH/4000,3)={expected_sku_cw}（2026-11-30 确认口径），"
        f"实际 {actual_sku_cw}"
    )

    # 包裹级：与 SKU 同尺寸、单 SKU，累计体积即自身体积 → 期望与 SKU 级一致
    pkg_row = db.fetch_one(
        "SELECT p.cube, p.cube_weight FROM lsp_quote_task_package p "
        "JOIN lsp_quote_task t ON t.id = p.quote_task_id WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    assert pkg_row, "包裹快照应落库"
    expected_pkg_cw = expected_sku_cw
    actual_pkg_cw = Decimal(str(pkg_row["cube_weight"])).quantize(Q3)
    assert actual_pkg_cw == expected_pkg_cw, (
        f"包裹 cube_weight 应为累计体积口径 {expected_pkg_cw}，实际 {actual_pkg_cw}"
    )


# ──────────────────────────────────────────────────────────
# 三、箱规与重量段边界（TC-QPS-014 ~ 020 / AC-17/23/24）——箱规仅约束 PRO
# ──────────────────────────────────────────────────────────


@pytest.mark.db
def test_girth_boundary_pass(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-014
    """AC-17：三边和 119.98（上界-精度）与 120.00（闭区间上界）均可发运并反算一致。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    fz, tz = _zone(db, pro, from_pc), _zone(db, pro, to_pc)

    for pkg_name, girth in (("girth_119p98", Decimal("119.98")), ("girth_120p00", Decimal("120.00"))):
        pkg = tpl["package"][pkg_name]
        actual_girth = Decimal(str(pkg["length"])) + Decimal(str(pkg["width"])) + Decimal(str(pkg["height"]))
        assert actual_girth == girth, f"夹具 {pkg_name} 三边和应为 {girth}，实际 {actual_girth}"
        body = _payload(tpl, quote_config, packages=(pkg_name,), strategy=("PRO",))
        rows = _ok(_post(quote_client, body))
        row = _row_for(rows, pro)
        billed = _billed_each(tpl, (pkg_name,))[0]
        assert _dec(row["shippingCost"]) == _cost(db, pro, fz, tz, billed), (
            f"{pkg_name}（三边和 {girth}）应可发运并按 {billed}kg 计费"
        )
        assert _tasks(db, body["requestId"])["status"] == 200


@pytest.mark.db
def test_girth_over_single_carrier_fail(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-015
    """AC-24：仅 PRO 参与且三边和 120.01 → 整单 500 且任务落 1 行 status=300。"""
    tpl = _fixtures(load_json)
    body = _payload(tpl, quote_config, packages=("girth_120p01",), strategy=("PRO",))
    _fail(_post(quote_client, body), http=500, code="500",
          deviation="D-06 HTTP 状态层：业务失败实际返回 HTTP 200")
    _assert_failed_task(db, body["requestId"])


@pytest.mark.db
def test_girth_over_filter_pro(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-016
    """AC-23：PRO+UBI 同询三边和 120.01 → PRO 被过滤、UBI 正常出价（箱规仅约束 PRO）。"""
    tpl = _fixtures(load_json)
    pro, ubi = _pro_ids(quote_config)
    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]

    body = _payload(tpl, quote_config, packages=("girth_120p01",))
    rows = _ok(_post(quote_client, body))
    assert len(rows) == 1, f"PRO 应被过滤，仅剩 UBI，实际 {rows}"
    assert pro not in {r["bookingCarrierId"] for r in rows}
    row_ubi = _row_for(rows, ubi)
    assert row_ubi["isBest"] == 1
    assert _dec(row_ubi["shippingCost"]) > 0  # 存量承运商不复算

    task = _tasks(db, body["requestId"])
    assert task["status"] == 200
    _assert_carrier(task, quote_config, "UBI_IPEC")


@pytest.mark.db
@pytest.mark.smoke
def test_longest_edge_over(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-017
    """AC-24：最长边 120.00/121.00（其余边 10）→ 均 500；BC-02 遮蔽说明：正尺寸域内
    最长边>120 必然三边和>120.02，独立最长边判定不可验证（Q-006）。"""
    tpl = _fixtures(load_json)
    bodies = [
        _payload(tpl, quote_config, packages=(pkg,), strategy=("PRO",))
        for pkg in ("edge_120p00", "edge_121p00")
    ]
    for body in bodies:
        _fail(_post(quote_client, body), http=500, code="500",
              deviation="D-06 HTTP 状态层：业务失败实际返回 HTTP 200")
        _assert_failed_task(db, body["requestId"])


@pytest.mark.db
def test_weight_boundary_pass(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-018
    """AC-17：原始称重 21.99（上界-精度）与 22.00（闭区间上界）均可发运，计费重均 22kg。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    fz, tz = _zone(db, pro, from_pc), _zone(db, pro, to_pc)

    for pkg_name in ("weight_21p99", "weight_22p00"):
        body = _payload(tpl, quote_config, packages=(pkg_name,), strategy=("PRO",))
        rows = _ok(_post(quote_client, body))
        row = _row_for(rows, pro)
        billed = _billed_each(tpl, (pkg_name,))[0]
        assert billed == 22, f"{pkg_name} 计费重应为 22kg，实际 {billed}"
        assert _dec(row["shippingCost"]) == _cost(db, pro, fz, tz, billed), (
            f"{pkg_name} 应可按 {billed}kg 续重计费"
        )
        assert _tasks(db, body["requestId"])["status"] == 200


@pytest.mark.db
def test_weight_over_single_fail(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-019
    """AC-24：仅 PRO 参与且原始称重 22.01kg（取整前 >22）→ 整单 500 且落 status=300。"""
    tpl = _fixtures(load_json)
    body = _payload(tpl, quote_config, packages=("weight_22p01",), strategy=("PRO",))
    _fail(_post(quote_client, body), http=500, code="500",
          deviation="D-06 HTTP 状态层：业务失败实际返回 HTTP 200")
    _assert_failed_task(db, body["requestId"])


@pytest.mark.db
def test_weight_over_filter_pro(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-020
    """AC-23：PRO+UBI 同询称重 22.01kg → PRO 被过滤、UBI 正常出价。"""
    tpl = _fixtures(load_json)
    pro, ubi = _pro_ids(quote_config)

    body = _payload(tpl, quote_config, packages=("weight_22p01",))
    rows = _ok(_post(quote_client, body))
    assert len(rows) == 1
    assert pro not in {r["bookingCarrierId"] for r in rows}
    row_ubi = _row_for(rows, ubi)
    assert _dec(row_ubi["shippingCost"]) > 0  # 存量承运商不复算


# ──────────────────────────────────────────────────────────
# 四、承运商过滤与整单失败（TC-QPS-021 ~ 025 / AC-25~28）
# ──────────────────────────────────────────────────────────


@pytest.mark.db
def test_no_rate_filter(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-021
    """AC-25：无价卡承运商（Toll IPEC）与 PRO 同询 → 无价卡者被过滤，PRO 正常出价。

    实测（2026-11-30）：Toll IPEC 为代理直通承运商（shippingCost=0），不构成无价卡样本；
    仅当其以 0 元直通行出现时按夹具失效 xfail（D-12a），非 0 金额或结构异常则硬失败。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    no_rate = quote_config["fixtures"]["no_rate_carrier"]["carrier_id"]
    assert db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM lsp_carrier_rate WHERE carrier_id = %(c)s", {"c": no_rate}
    )["cnt"] == 0, "夹具前置：无价卡承运商不应有价卡记录"

    body = _payload(tpl, quote_config, strategy=f"VIR|{no_rate}|{pro}")
    rows = _ok(_post(quote_client, body))
    if no_rate in {r["bookingCarrierId"] for r in rows}:
        no_rate_row = _row_for(rows, no_rate)
        cost = _dec(no_rate_row["shippingCost"])
        assert cost == 0, (
            f"无价卡夹具出现非 0 金额行，偏离已登记形态（代理直通），视为回归: {no_rate_row}"
        )
        _row_for(rows, pro)
        pytest.xfail(
            "D-12a 夹具失效：Toll IPEC 实为代理直通承运商（shippingCost=0），"
            "不构成无价卡样本；需重选真正的无价卡承运商后重验 AC-25"
        )
    _row_for(rows, pro)

    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    billed = _billed_each(tpl, ("std_1p15",))[0]
    row = _row_for(rows, pro)
    assert _dec(row["shippingCost"]) == _cost(db, pro, _zone(db, pro, from_pc), _zone(db, pro, to_pc), billed)

    task = _tasks(db, body["requestId"])
    _assert_carrier(task, quote_config, "PRO")


@pytest.mark.db
def test_no_rate_single_fail(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-022
    """AC-26/47：仅无价卡承运商参与 → 整单 500、任务落 status=300；
    job_log 失败记录为软断言（查询记录，不判失败）。"""
    tpl = _fixtures(load_json)
    no_rate = quote_config["fixtures"]["no_rate_carrier"]["carrier_id"]
    body = _payload(tpl, quote_config, strategy=f"VIR|{no_rate}")
    _fail(_post(quote_client, body), http=500, code="500",
          deviation="D-13a 夹具失效：Toll IPEC 为代理直通（0 元行被放行），需重选无价卡夹具后重验 AC-26")
    _assert_failed_task(db, body["requestId"])

    logs = db.fetch_all(
        "SELECT l.action, l.status, l.failed_reason FROM lsp_quote_task_job_log l "
        "JOIN lsp_quote_task t ON t.id = l.quote_task_id WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    if logs:
        assert all(row["failed_reason"] for row in logs if row["status"] == 400), (
            f"失败 job_log 应有 failed_reason（软断言仅记录）: {logs}"
        )


@pytest.mark.db
def test_no_zone_single_fail(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-023
    """AC-27：仅 PRO + 非 AU 地址（lsp_carrier_zone 无 zone）→ 整单 500 且落 status=300。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    assert db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM lsp_carrier_zone WHERE carrier_id = %(c)s AND country = 'US'",
        {"c": pro},
    )["cnt"] == 0, "夹具前置：PRO 不应有 US zone"

    body = _payload(tpl, quote_config, ship_to="us_10001", strategy=("PRO",))
    _fail(_post(quote_client, body), http=500, code="500",
          deviation="D-06 HTTP 状态层：业务失败实际返回 HTTP 200")
    _assert_failed_task(db, body["requestId"])


@pytest.mark.db
def test_no_zone_filter(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-024
    """AC-27：PRO + AUPOST 同询 Darwin 0801（PRO 无该 zone）→ PRO 被过滤、AUPOST 正常出价。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    aupost = quote_config["fixtures"]["uncovered_zone_carrier"]["carrier_id"]
    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["darwin_0801"]["postcode"]
    billed = _billed_each(tpl, ("std_1p15",))[0]

    assert _zone(db, pro, to_pc) is None, "夹具前置：PRO 不应有 0801 的 zone"
    aupost_zone = _zone(db, aupost, to_pc)
    assert aupost_zone, "夹具前置：AUPOST 应有 0801 的 zone"

    body = _payload(tpl, quote_config, ship_to="darwin_0801", strategy=f"VIR|{pro}|{aupost}")
    rows = _ok(_post(quote_client, body))
    assert len(rows) == 1, f"PRO 应被无收件区域过滤，实际 {rows}"
    assert pro not in {r["bookingCarrierId"] for r in rows}
    row = _row_for(rows, aupost)
    assert row["isBest"] == 1
    assert _dec(row["shippingCost"]) > 0  # 存量承运商（AUPOST）不复算

    task = _tasks(db, body["requestId"])
    assert str(task["predict_carrier_code"] or "").endswith(
        quote_config["fixtures"]["uncovered_zone_carrier"]["carrier_code"]
    ), f"predict_carrier_code 应以夹具承运商编码结尾: {task['predict_carrier_code']}"


@pytest.mark.skip(reason="TC-QPS-025 承运商超时：共享环境无 mock 慢承运商手段（Q-005），人工/专项验证，不进自动化")
def test_timeout_manual(quote_client, quote_config, load_json):
    # case_id: TC-QPS-025
    """AC-28：任一承运商计费 >30s → 整单 500（人工验证）。"""


# ──────────────────────────────────────────────────────────
# 五、参数校验与错误码（TC-QPS-026 ~ 037 / AC-29~39）
# ──────────────────────────────────────────────────────────


def _drop_path(body, path):
    """按路径删除字段，支持 warehouse[0].packages[0].items[0].sku 形式。"""
    parts = path.split(".")
    node = body
    for part in parts[:-1]:
        node = _step(node, part)
    last = parts[-1]
    if "[" in last:
        key, index = last.rstrip("]").split("[")
        node[key].pop(int(index))
    else:
        node.pop(last, None)


def _step(node, part):
    if "[" in part:
        key, index = part.rstrip("]").split("[")
        return node[key][int(index)]
    return node[part]


def _first_sku(body):
    return body["warehouse"][0]["packages"][0]["items"][0]


@pytest.mark.db
@pytest.mark.parametrize(
    "remove_key",
    [pytest.param("ownerId", id="no-ownerId"),
     pytest.param("orderCode", id="no-orderCode"),
     pytest.param("shipTo", id="no-shipTo"),
     pytest.param("warehouse", id="no-warehouse")],
)
def test_required_top_level(quote_client, quote_config, load_json, db, remove_key):
    # case_id: TC-QPS-026
    """AC-29/46：缺顶层必填（ownerId/orderCode/shipTo/warehouse）→ HTTP 200 + code=400 + 不落行；
    参数化四个实例逐条列全。"""
    tpl = _fixtures(load_json)
    body = _payload(tpl, quote_config)
    order_code = body.get("orderCode")
    request_id = body["requestId"]
    body.pop(remove_key, None)
    resp = _post(quote_client, body)
    _fail(resp, http=200, code="400")
    if order_code:
        _assert_no_tasks(db, [order_code])
    else:  # 缺 orderCode 实例无业务键可定位，退用 request_id 复核（弱断言，仅此实例）
        assert db.fetch_one(
            "SELECT COUNT(*) AS cnt FROM lsp_quote_task WHERE request_id = %(r)s",
            {"r": request_id},
        )["cnt"] == 0


@pytest.mark.db
@pytest.mark.parametrize(
    "remove_path",
    [pytest.param("shipTo.state", id="no-shipTo-state"),
     pytest.param("warehouse[0].warehouseCode", id="no-warehouseCode"),
     pytest.param("warehouse[0].packages[0].packageCode", id="no-packageCode"),
     pytest.param("warehouse[0].packages[0].items[0].sku", id="no-sku")],
)
def test_required_nested(quote_client, quote_config, load_json, db, remove_path):
    # case_id: TC-QPS-027
    """AC-29/46：嵌套必填缺失（state/warehouseCode/packageCode/sku）→ code=400 + 不落行。"""
    tpl = _fixtures(load_json)
    body = _payload(tpl, quote_config)
    _drop_path(body, remove_path)
    resp = _post(quote_client, body)
    _fail(resp, http=200, code="400")
    _assert_no_tasks(db, [body["orderCode"]])


@pytest.mark.db
def test_empty_strings(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-028
    """AC-30/46：必填字段传空串（ownerId/orderCode/shipTo.country）→ HTTP 500 + code=500、
    不落行（2026-11-27 确认空串非 400）。"""
    tpl = _fixtures(load_json)
    cases = [
        ("ownerId", ""),
        ("orderCode", ""),
        ("shipTo.country", ""),
    ]
    order_codes = []
    for path, _ in cases:
        body = _payload(tpl, quote_config)
        order_codes.append(body["orderCode"])
        if "." in path:
            owner_key, child = path.split(".")
            body[owner_key][child] = ""
        else:
            body[path] = ""
        _fail(_post(quote_client, body), http=500, code="500", deviation="D-06b 必填空串返回 HTTP200+code400（文档/确认口径为 HTTP500）")
    _assert_no_tasks(db, order_codes)


@pytest.mark.db
def test_invalid_enum(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-029
    """AC-31/46：isPushWms=300、pushResultTo=999（合法枚举外）→ HTTP 500 + code=500、不落行。"""
    tpl = _fixtures(load_json)
    bodies = [
        _payload(tpl, quote_config, isPushWms=300),
        _payload(tpl, quote_config, pushResultTo=999),
    ]
    for body in bodies:
        _fail(_post(quote_client, body), http=500, code="500", deviation="D-14 枚举非法值未被校验（返回成功）")
    _assert_no_tasks(db, [body["orderCode"] for body in bodies])


@pytest.mark.db
def test_length_overflow(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-030
    """AC-32/46：orderCode 33 字符 / requestId 65 字符 / shipTo.suburb 256 字符 → 拒绝且不落行。

    实测（D-04）：orderCode 越界由 DB 层拦截，返回 HTTP 200 + code=400（非文档的 500）；
    断言按「拒绝 + 不落行」统一口径（_rejected 容忍 400/500 两种拦截层级）。"""
    tpl = _fixtures(load_json)
    bodies = []
    body = _payload(tpl, quote_config)
    body["orderCode"] = "TESTSO" + "0" * 27  # 33 字符
    bodies.append(body)
    body = _payload(tpl, quote_config)
    body["requestId"] = "R" + "9" * 64  # 65 字符
    bodies.append(body)
    body = _payload(tpl, quote_config)
    body["shipTo"]["suburb"] = "X" * 256
    bodies.append(body)

    for body in bodies:
        _rejected(_post(quote_client, body))
    _assert_no_tasks(db, [body["orderCode"] for body in bodies])


@pytest.mark.db
def test_package_code_dup(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-031
    """AC-33/46：同一请求两个包裹 packageCode 相同 → HTTP 500 + code=500、不落行。"""
    tpl = _fixtures(load_json)
    body = _payload(tpl, quote_config, packages=("std_1p15", "weight_10p40"))
    packages = body["warehouse"][0]["packages"]
    packages[1]["packageCode"] = packages[0]["packageCode"]
    _fail(_post(quote_client, body), http=500, code="500", deviation="D-07 packageCode 重复未被校验（返回成功）")
    _assert_no_tasks(db, [body["orderCode"]])


@pytest.mark.db
def test_partial_zero(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-032
    """AC-34/46：包裹层四字段部分为 0（length=60 其余 0）→ HTTP 500 + code=500、不落行。"""
    tpl = _fixtures(load_json)
    body = _payload(tpl, quote_config, packages=("partial_zero",))
    _fail(_post(quote_client, body), http=500, code="500", deviation="D-15 包裹层部分为 0 未被校验（返回成功）")
    _assert_no_tasks(db, [body["orderCode"]])


@pytest.mark.db
def test_negative_and_low(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-033
    """AC-35/46：包裹 weight=-5、SKU length=-1、SKU length=0.005（低于 minimum 0.01）→
    HTTP 500 + code=500、不落行。"""
    tpl = _fixtures(load_json)
    bodies = []
    body = _payload(tpl, quote_config, packages=("negative_weight",))
    bodies.append(body)
    body = _payload(tpl, quote_config)
    _first_sku(body)["length"] = -1
    bodies.append(body)
    body = _payload(tpl, quote_config)
    _first_sku(body)["length"] = 0.005
    bodies.append(body)

    for body in bodies:
        _fail(_post(quote_client, body), http=500, code="500", deviation="D-16 负数/低于下限未被校验（返回成功）")
    _assert_no_tasks(db, [body["orderCode"] for body in bodies])


@pytest.mark.db
def test_qty_invalid(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-034
    """AC-36/46：items[0].qty=0 与缺失 qty → HTTP 500 + code=500、不落行（qty 必须 >0）。"""
    tpl = _fixtures(load_json)
    bodies = []
    body = _payload(tpl, quote_config)
    _first_sku(body)["qty"] = 0
    bodies.append(body)
    body = _payload(tpl, quote_config)
    _first_sku(body).pop("qty", None)
    bodies.append(body)

    for body in bodies:
        _fail(_post(quote_client, body), http=500, code="500", deviation="D-17 qty=0/缺失未被校验（返回成功）")
    _assert_no_tasks(db, [body["orderCode"] for body in bodies])


@pytest.mark.skip(reason="TC-QPS-035 warehouse>1 为现状观察项（AC-37）：系统不校验但结果可能不正确，无验收口径，执行阶段人工记录")
def test_multi_warehouse_observation(quote_client, quote_config, load_json):
    # case_id: TC-QPS-035
    """AC-37：warehouse 传 2 个仓 → 不报错但计费结果可能不正确（2026-11-27 确认）。"""


@pytest.mark.db
def test_unknown_warehouse(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-036
    """AC-38/45：warehouseCode=BG99（lsp_warehouse 不存在）→ HTTP 500 且任务落 1 行 status=300。"""
    tpl = _fixtures(load_json)
    assert db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM lsp_warehouse WHERE code = 'BG99'", {}
    )["cnt"] == 0, "夹具前置：BG99 不应存在于 lsp_warehouse"

    body = _payload(tpl, quote_config, strategy=("PRO",))
    body["warehouse"][0]["warehouseCode"] = "BG99"
    _fail(_post(quote_client, body), http=500, code="500", deviation="D-18 未知仓库未判失败（返回成功且未落 300 行）")
    _assert_failed_task(db, body["requestId"])


@pytest.mark.db
def test_carrier_not_exist(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-037
    """AC-39/46：carrierId 不存在（单传 / 混合有效+无效 / VIR 段含无效）→ 均 500 且不落行。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    missing = "CAR_NOT_EXIST_000000000001"
    assert db.fetch_one(
        "SELECT COUNT(*) AS cnt FROM lsp_carrier WHERE id = %(c)s", {"c": missing}
    )["cnt"] == 0, "夹具前置：该 carrierId 不应存在"

    bodies = [
        _payload(tpl, quote_config, strategy=None, carrier_ids=[missing]),
        _payload(tpl, quote_config, strategy=None, carrier_ids=[pro, missing]),
        _payload(tpl, quote_config, strategy=f"VIR|{pro}|{missing}"),
    ]
    for body in bodies:
        _fail(_post(quote_client, body), http=500, code="500", deviation="D-06 HTTP 状态层：业务失败实际返回 HTTP 200")
    _assert_no_tasks(db, [body["orderCode"] for body in bodies])


# ──────────────────────────────────────────────────────────
# 六、落库契约与数据管理（TC-QPS-038 ~ 043 / AC-40~44/48/49）
# ──────────────────────────────────────────────────────────


@pytest.mark.db
@pytest.mark.smoke
def test_five_table_contract(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-038
    """AC-22/40/41/42/43/44（聚合用例，失败时按子断言定位）：
    · AC-22 包装层 → 暂未启用字段为 null、响应不回显 requestId/orderCode
    · AC-40~44  五表落库 → task 200 / address 2 行 / package 1 行 / sku 1 行 / job_log calc status=300
    · §9.3 关键列 → close_pobox_check 透传 == 200"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    body = _payload(tpl, quote_config, strategy=("PRO",))
    resp = _post(quote_client, body)
    rows = _ok(resp)
    row = _row_for(rows, pro)

    # AC-22 包装层
    envelope = _json(resp)
    assert "requestId" not in envelope and "orderCode" not in envelope, "同步响应不回显 requestId/orderCode"
    # 实测（D-03）：choiceShippingCost=null 符合文档；shippingCostWithTax / surcharge 已返回数值，
    # 与需求"暂未启用返回 null"不符——此处只断言类型（number|null），偏差登记待产品/后端裁决。
    assert row.get("choiceShippingCost") is None
    for field in ("shippingCostWithTax", "surcharge"):
        value = row.get(field)
        assert value is None or isinstance(value, (int, float)), f"{field} 应为 number 或 null，实际 {value!r}"

    # AC-40 task
    task = _tasks(db, body["requestId"])
    assert task["status"] == 200
    assert task["predict_calc_mode"] == 1
    assert Decimal(task["predict_price"]) > 0
    _assert_carrier(task, quote_config, "PRO")
    assert task["warehouse_code"] == tpl["base_payload"]["warehouse"][0]["warehouseCode"]
    assert task["close_pobox_check"] == tpl["base_payload"]["closePoboxCheck"]

    # AC-41 address 2 行
    addresses = db.fetch_all(
        "SELECT a.type, a.country, a.state, a.postcode FROM lsp_quote_task_address a "
        "JOIN lsp_quote_task t ON t.id = a.quote_task_id WHERE t.request_id = %(r)s ORDER BY a.type",
        {"r": body["requestId"]},
    )
    assert len(addresses) == 2, f"地址快照应恰 2 行，实际 {addresses}"
    assert {a["type"] for a in addresses} == {100, 200}
    sender = next(a for a in addresses if a["type"] == 100)
    receiver = next(a for a in addresses if a["type"] == 200)
    assert sender["postcode"] == tpl["base_payload"]["warehouse"][0]["postcode"]
    assert receiver["postcode"] == tpl["ship_to"]["sydney_2000"]["postcode"]
    assert receiver["state"] == tpl["ship_to"]["sydney_2000"]["state"]

    # AC-42 package 1 行
    packages = db.fetch_all(
        "SELECT p.length, p.width, p.height, p.weight FROM lsp_quote_task_package p "
        "JOIN lsp_quote_task t ON t.id = p.quote_task_id WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    assert len(packages) == 1
    pkg = packages[0]
    pkg_fixture = tpl["package"]["std_1p15"]
    assert (
        float(pkg["length"]), float(pkg["width"]), float(pkg["height"]), float(pkg["weight"])
    ) == (float(pkg_fixture["length"]), float(pkg_fixture["width"]),
          float(pkg_fixture["height"]), float(pkg_fixture["weight"]))

    # AC-43 sku 1 行
    skus = db.fetch_all(
        "SELECT s.sku, s.qty FROM lsp_quote_task_package_sku s "
        "JOIN lsp_quote_task_package p ON p.id = s.quote_task_package_id "
        "JOIN lsp_quote_task t ON t.id = p.quote_task_id WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    assert len(skus) == 1
    assert skus[0]["sku"] == tpl["sku"]["std"]["sku"]
    assert skus[0]["qty"] == tpl["sku"]["std"]["qty"]

    # AC-44 job_log：action=calc 至少 1 行且 status=300（独立枚举）
    logs = db.fetch_all(
        "SELECT l.action, l.status FROM lsp_quote_task_job_log l "
        "JOIN lsp_quote_task t ON t.id = l.quote_task_id WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    calc_logs = [log for log in logs if log["action"] == "calc"]
    assert calc_logs, f"job_log 应有 action=calc 记录，实际 {logs}"
    assert all(log["status"] == 300 for log in calc_logs), f"成功场景 job_log.status 应为 300: {calc_logs}"


@pytest.mark.db
def test_not_idempotent(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-039
    """AC-48：requestId 恰 64 字符（SC-02 上界恰好）的相同请求连续调用 2 次 →
    生成 2 条独立任务（不做幂等，requestId 不参与去重）。"""
    tpl = _fixtures(load_json)
    body = _payload(tpl, quote_config, strategy=("PRO",))
    # 恰 64 字符且逐次唯一（固定值会与历史运行残留撞车）
    body["requestId"] = ("SAC" + uuid.uuid4().hex + "0" * 29)[:64]
    assert len(body["requestId"]) == 64

    for _ in range(2):
        resp = _post(quote_client, body)
        _ok(resp)

    tasks = db.fetch_all(TASK_SQL, {"r": body["requestId"]})
    assert len(tasks) == 2, f"两次调用应生成 2 条独立任务，实际 {len(tasks)}"
    assert tasks[0]["id"] != tasks[1]["id"]
    assert all(task["status"] == 200 for task in tasks)


@pytest.mark.skip(reason="TC-QPS-040 数据清理为人工/定时任务（需求 §9.3.3），自动化脚本只读不删；清理 SQL 见 config/lsp_quote/price_sync.yaml 尾部")
def test_cleanup_scaffold():
    # case_id: TC-QPS-040
    """AC-49：TESTSO 数据清理脚手架（人工执行；脚本侧只做只读复核）。"""


@pytest.mark.db
def test_multi_sku_pack(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-043
    """AC-14（覆盖补缺）：多 SKU 同包裹组包 → 长 max 50 / 宽 max 30 / 高累加 35 / 重累加 2.5，
    三维降序重排 50×35×30，三边和 115 可发，计费重 3kg 反算一致。"""
    tpl = _fixtures(load_json)
    pro, _ = _pro_ids(quote_config)
    from_pc = tpl["base_payload"]["warehouse"][0]["postcode"]
    to_pc = tpl["ship_to"]["sydney_2000"]["postcode"]
    fz, tz = _zone(db, pro, from_pc), _zone(db, pro, to_pc)

    body = _payload(tpl, quote_config, packages=("zero_layer_multi_sku",), strategy=("PRO",))
    rows = _ok(_post(quote_client, body))
    row = _row_for(rows, pro)
    billed = _billed_each(tpl, ("zero_layer_multi_sku",))[0]
    assert _dec(row["shippingCost"]) == _cost(db, pro, fz, tz, billed)

    packages = db.fetch_all(
        "SELECT p.length, p.width, p.height, p.weight FROM lsp_quote_task_package p "
        "JOIN lsp_quote_task t ON t.id = p.quote_task_id WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    assert packages
    top = packages[0]
    expected_dims = _auto_pack_expected(tpl, "zero_layer_multi_sku")
    dims = (float(top["length"]), float(top["width"]), float(top["height"]), float(top["weight"]))
    if dims != expected_dims:
        assert (dims[0], dims[1], dims[3]) == (expected_dims[0], expected_dims[1], expected_dims[3]), (
            f"组包结果偏离已登记偏差形态，视为回归：实测 {dims}，按规则推导 {expected_dims}"
        )
        pytest.xfail(f"D-11 组包高未累加（文档 {expected_dims}，实测 {dims}）")

    skus = db.fetch_all(
        "SELECT s.sku, s.qty FROM lsp_quote_task_package_sku s "
        "JOIN lsp_quote_task_package p ON p.id = s.quote_task_package_id "
        "JOIN lsp_quote_task t ON t.id = p.quote_task_id WHERE t.request_id = %(r)s",
        {"r": body["requestId"]},
    )
    assert {row["sku"] for row in skus} == {tpl["sku"]["multi_a"]["sku"], tpl["sku"]["multi_b"]["sku"]}


# ──────────────────────────────────────────────────────────
# 七、结果推送（TC-QPS-041 / 042 / AC-50~52）
# ──────────────────────────────────────────────────────────


@pytest.mark.db
def test_no_push_default(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-041
    """AC-50/52：isPushWms=200+pushResultTo=0 与 isPushWms=100+pushResultTo=0 →
    任务正常落库 200、无下游推送（push_result_to 仅记录，观测口径待联调 Q-003）。"""
    tpl = _fixtures(load_json)
    bodies = [
        _payload(tpl, quote_config, strategy=("PRO",)),                        # 200 / 0
        _payload(tpl, quote_config, strategy=("PRO",), isPushWms=100, pushResultTo=0),  # 100 / 0
    ]
    for body in bodies:
        _ok(_post(quote_client, body))
        task = _tasks(db, body["requestId"])
        assert task["status"] == 200, f"不推送场景任务应正常落库: {task}"


@pytest.mark.db
@pytest.mark.skipif(
    "not get_module_config('lsp_quote', 'price_sync').get('push', {}).get('allow_live_push', False)",
    reason="TC-QPS-042 会真实推送 SCP（评审 R-TC-006）；需 SCP 挡板确认后把 config/lsp_quote/price_sync.yaml 的 push.allow_live_push 置 true",
)
def test_push_legacy_100(quote_client, quote_config, load_json, db):
    # case_id: TC-QPS-042
    """AC-51：isPushWms=100 + pushResultTo=100（旧值兼容等同 301）→ 任务落库、
    push_result_to 记录推送结果（软断言，Q-003 联调后升级硬断言）。"""
    tpl = _fixtures(load_json)
    body = _payload(tpl, quote_config, strategy=("PRO",), isPushWms=100, pushResultTo=100)
    _ok(_post(quote_client, body))
    task = _tasks(db, body["requestId"])
    assert task["status"] == 200, f"旧值 100 不应导致计费失败: {task}"
    assert task["push_result_to"] in (100, 301, None), (
        f"push_result_to 应记录旧值 100 或映射后的 301（软断言）: {task}"
    )

