"""跨模块业务链路 API：串联多个领域服务。"""
from __future__ import annotations

from fastapi import APIRouter, Body, HTTPException, Query, Request

from app.services import SERVICES
from app.services.signage_install import RuleError, as_values, signage_install_service

router = APIRouter(prefix="/api/business", tags=["跨模块业务"])


@router.get("/booth-materials/{booth_id}")
def booth_to_material(booth_id: int):
    """展位分配 → 物料需求计算"""
    svc = SERVICES.get("booth")
    if not svc:
        raise HTTPException(500, "booth 服务未就绪")
    result = svc.compute_materials(booth_id)
    if not result.get("ok"):
        raise HTTPException(404, result.get("error", "计算失败"))
    return result


@router.get("/transport-zones/{booth_id}")
def transport_to_booth(booth_id: int):
    """物流排期 → 卸货区域匹配"""
    svc = SERVICES.get("transport")
    if not svc:
        raise HTTPException(500, "transport 服务未就绪")
    result = svc.match_unloading_zones(booth_id)
    if not result.get("ok"):
        raise HTTPException(404, result.get("error", "匹配失败"))
    return result


@router.get("/contractor-inspections/{team_id}")
def contractor_to_inspect(team_id: int):
    """搭建团队完成 → 生成验收项"""
    svc = SERVICES.get("contractor")
    if not svc:
        raise HTTPException(500, "contractor 服务未就绪")
    result = svc.generate_inspections(team_id)
    if not result.get("ok"):
        raise HTTPException(404, result.get("error", "生成失败"))
    return result


@router.get("/change-hold-final")
def change_hold_final():
    """变更签收 → 布展终版 action_hold 阻塞检查"""
    svc = SERVICES.get("change")
    if not svc:
        raise HTTPException(500, "change 服务未就绪")
    return svc.check_hold_final()


@router.get("/electric-booth-limits")
def electric_booth_limits():
    """电力配置 → 展位用电限制汇总"""
    svc = SERVICES.get("electric")
    if not svc:
        raise HTTPException(500, "electric 服务未就绪")
    return svc.booth_power_limits()


@router.get("/progress-dashboard")
def progress_dashboard():
    """进度看板 → 汇总所有模块状态"""
    svc = SERVICES.get("progress")
    if not svc:
        raise HTTPException(500, "progress 服务未就绪")
    return svc.aggregate_all_modules()


@router.get("/daily-aggregate")
def daily_aggregate(date: str = Query(default="")):
    """布展日报 → 汇总当日事项"""
    svc = SERVICES.get("report")
    if not svc:
        raise HTTPException(500, "report 服务未就绪")
    return svc.aggregate_daily(date)


@router.get("/handover-freeze")
def handover_freeze():
    """策展交接 → 冻结未完成项"""
    svc = SERVICES.get("handover")
    if not svc:
        raise HTTPException(500, "handover 服务未就绪")
    return svc.freeze_incomplete()


# ---------------------------------------------------------------------------
# 导视安装联（S11）跨模块业务别名：与 /api/signage-install/* 同一领域服务，
# 方便按既有 /api/business/<链路> 约定接入验收脚本与工作台联动。
# ---------------------------------------------------------------------------

def _signage_query(request: Request, *names: str) -> str:
    for name in names:
        value = request.query_params.get(name)
        if value and str(value).strip():
            return str(value).strip()
    return ""


@router.get("/signage-summary")
def signage_summary():
    """导视安装联台账总览。"""
    return signage_install_service.summary()


@router.get("/signage-versions")
def signage_versions():
    """导视版本及各版本分区牌目。"""
    items = signage_install_service.versions()
    return {"ok": True, "items": items, "total": len(items)}


@router.get("/signage-slips")
def signage_slips(request: Request):
    """按版本/区域/状态查询导视安装联（含明细与回执）。"""
    filters = {
        key: value.strip()
        for key, value in request.query_params.items()
        if key in ("版本号", "版本", "安装区域", "zone", "status", "keyword") and value.strip()
    }
    return signage_install_service.list_slips(filters)


@router.post("/signage-slip-issue")
def signage_slip_issue(payload: dict = Body(default_factory=dict)):
    """布展终版发布后按导视版本 + 安装区域发联（领用单生成）。"""
    try:
        slip = signage_install_service.issue_slip(payload)
    except RuleError as exc:
        return {"ok": False, "message": str(exc)}
    return {"ok": True, "message": f"安装联 {slip['联编号']} 已下发", "entry": slip, "slip": slip}


@router.post("/signage-receipt-return")
def signage_receipt_return(payload: dict = Body(default_factory=dict)):
    """现场单条回传安装凭据；body 须含联编号（或 slip_id）与牌体编号。"""
    body = as_values(payload)
    ref = body.get("联编号") or body.get("slip_code") or body.get("slip_id") or body.get("联id")
    try:
        receipt = signage_install_service.record_receipt(ref, body)
    except RuleError as exc:
        return {"ok": False, "message": str(exc)}
    return {"ok": True, "message": f"牌体 {receipt['牌体编号']} 回执已关联原联 {receipt.get('联编号')}",
            "entry": receipt, "receipt": receipt}


@router.post("/signage-receipt-batch")
def signage_receipt_batch(payload: dict = Body(default_factory=dict)):
    """批量/半批回传：逐条返回成功或失败原因，失败条目可凭原联补交。"""
    body = as_values(payload)
    ref = body.get("联编号") or body.get("slip_code") or body.get("slip_id") or body.get("联id")
    receipts = body.get("receipts") or body.get("items") or body.get("回执列表") or []
    batch_no = str(body.get("批次号") or body.get("batch_no") or "")
    try:
        return signage_install_service.record_batch(ref, receipts if isinstance(receipts, list) else [], batch_no)
    except RuleError as exc:
        return {"ok": False, "message": str(exc)}


@router.get("/signage-receipts")
def signage_receipts(request: Request):
    """按实际下发版次回查全部安装回执。"""
    filters = {
        key: value.strip()
        for key, value in request.query_params.items()
        if key in ("版本号", "版本", "联编号", "牌体编号", "安装区域", "状态") and value.strip()
    }
    return signage_install_service.list_receipts(filters)


@router.get("/signage-trace")
def signage_trace(request: Request):
    """同一牌体跨版本回执追溯。"""
    code = _signage_query(request, "牌体编号", "sign_code", "code")
    try:
        return signage_install_service.trace_sign(code)
    except RuleError as exc:
        return {"ok": False, "message": str(exc)}


@router.get("/signage-final-verification")
def signage_final_verification(request: Request):
    """布展终版凭分区安装联核实各展区本版布设情况。"""
    version_ref = _signage_query(request, "版本号", "版本编号", "version") or "latest"
    zone = _signage_query(request, "安装区域", "zone")
    try:
        return signage_install_service.final_verification(version_ref, zone)
    except RuleError as exc:
        return {"ok": False, "message": str(exc)}


@router.get("/signage-open-evaluation")
def signage_open_evaluation(request: Request):
    """入口开放评估：等价沿认旧牌证据或严格要求新版联确认。"""
    gate = _signage_query(request, "开放点", "gate", "入口")
    version_ref = _signage_query(request, "版本号", "版本编号", "version") or "latest"
    policy = _signage_query(request, "策略", "policy") or "equivalence"
    try:
        return signage_install_service.evaluate_open(gate, version_ref, policy)
    except RuleError as exc:
        return {"ok": False, "message": str(exc)}


@router.post("/signage-open-application")
def signage_open_application(payload: dict = Body(default_factory=dict)):
    """馆方提交入口开放申请并留存评估结论。"""
    try:
        application = signage_install_service.create_application(payload)
    except RuleError as exc:
        return {"ok": False, "message": str(exc)}
    return {"ok": True, "message": f"开放申请 {application['申请编号']} 已受理",
            "entry": application, "application": application, "evaluation": application.get("评估结论")}


@router.get("/signage-open-applications")
def signage_open_applications():
    """开放申请台账。"""
    items = signage_install_service.applications()
    return {"ok": True, "items": items, "total": len(items)}