"""导视安装联专用接口：发联、领用、单条/批量回传、追溯、终版核验与开放评估。

路径统一在 /api/signage-install 下；业务规则全部在 SignageInstallService 内。
业务校验失败按仓库动作契约返回 HTTP 200 + {ok: false, message}，
资源不存在返回 404。
"""
from __future__ import annotations

import csv
import io
from typing import Any
from urllib.parse import quote

from fastapi import APIRouter, Body, HTTPException, Request
from fastapi.responses import StreamingResponse

from app.services.signage_install import (
    RuleError,
    as_values,
    signage_install_service as svc,
)

router = APIRouter(tags=["导视安装联"])


def _rule_error(exc: RuleError) -> dict[str, Any]:
    return {"ok": False, "message": str(exc)}


def _query(request: Request, *names: str) -> str:
    for name in names:
        value = request.query_params.get(name)
        if value and str(value).strip():
            return str(value).strip()
    return ""


# ---------------------------------------------------------------- 总览/版本

@router.get("/api/signage-install/summary")
def summary() -> dict[str, Any]:
    return svc.summary()


@router.get("/api/signage-install/versions")
def list_versions() -> dict[str, Any]:
    items = svc.versions()
    return {"ok": True, "items": items, "total": len(items)}


@router.post("/api/signage-install/versions")
def create_version(payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    try:
        version = svc.create_version(payload)
    except RuleError as exc:
        return _rule_error(exc)
    return {"ok": True, "message": f"导视版本 {version.get('版本号')} 牌目已登记（草稿），发布后即可发联", "entry": version}


@router.get("/api/signage-install/versions/{version_id}")
def get_version(version_id: int) -> dict[str, Any]:
    version = svc.get_version(version_id)
    if version is None:
        raise HTTPException(status_code=404, detail=f"导视版本 {version_id} 不存在")
    return version


@router.post("/api/signage-install/versions/{version_id}/publish")
def publish_version(version_id: int) -> dict[str, Any]:
    try:
        version = svc.publish_version(version_id)
    except RuleError as exc:
        return _rule_error(exc)
    return {"ok": True, "message": f"导视版本 {version.get('版本号')} 已发布，可按版本 + 安装区域发联", "entry": version}


# ---------------------------------------------------------------- 安装联

@router.get("/api/signage-install/slips")
def list_slips(request: Request) -> dict[str, Any]:
    filters = {
        key: value.strip()
        for key, value in request.query_params.items()
        if key in ("版本号", "版本", "安装区域", "zone", "status", "keyword") and value.strip()
    }
    return svc.list_slips(filters)


@router.post("/api/signage-install/slips")
def issue_slip(payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    try:
        slip = svc.issue_slip(payload)
    except RuleError as exc:
        return _rule_error(exc)
    return {
        "ok": True,
        "message": f"安装联 {slip['联编号']} 已按 {slip['版本号']}·{slip['安装区域']} 下发，"
                   f"含 {len(slip['items'])} 个牌体明细，班组可领用并凭联施工",
        "entry": slip,
        "slip": slip,
    }


@router.get("/api/signage-install/slips/{slip_id}")
def get_slip(slip_id: int) -> dict[str, Any]:
    slip = svc.get_slip(slip_id)
    if slip is None:
        raise HTTPException(status_code=404, detail=f"安装联 {slip_id} 不存在或已归档")
    return slip


@router.get("/api/signage-install/slips/{slip_id}/sheet")
def slip_sheet(slip_id: int) -> StreamingResponse:
    """导出一张可带到现场的分区安装联（版本要求 + 已回传凭据逐牌对照）。"""
    slip = svc.get_slip(slip_id)
    if slip is None:
        raise HTTPException(status_code=404, detail=f"安装联 {slip_id} 不存在或已归档")
    receipts = {r.get("牌体编号"): r for r in slip.get("receipts", [])}
    output = io.StringIO()
    output.write("﻿")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["导视安装联（现场施工与回传凭据）"])
    writer.writerow([
        f"联编号：{slip.get('联编号', '')}",
        f"导视版本：{slip.get('版本号', '')} {slip.get('导视版本', '')}",
        f"安装区域：{slip.get('安装区域', '')}",
        f"载体：{slip.get('载体形式', '')}",
        f"领用班组：{slip.get('领用班组', '')}",
        f"领用人：{slip.get('领用人', '')}",
        f"状态：{slip.get('status', '')}",
    ])
    writer.writerow([
        "序号", "牌体编号", "安装位置（版本要求）", "指向区域（版本要求）", "关联开放点",
        "回执编号", "实际安装位置", "实际指向区域", "是否符合版本要求",
        "安装人", "回传时间", "批次号", "凭据编号", "补交", "备注",
    ])
    for item in slip.get("items", []):
        receipt = receipts.get(item.get("牌体编号")) or {}
        writer.writerow([
            item.get("序号", ""),
            item.get("牌体编号", ""),
            item.get("安装位置", ""),
            item.get("指向区域", ""),
            item.get("关联开放点", ""),
            receipt.get("回执编号", ""),
            receipt.get("实际安装位置", ""),
            receipt.get("实际指向区域", ""),
            "是" if receipt.get("符合版本要求") else ("否" if receipt else "未回传"),
            receipt.get("安装人", ""),
            receipt.get("回传时间", ""),
            receipt.get("批次号", ""),
            receipt.get("凭据编号", ""),
            "是" if receipt.get("补交") else "",
            receipt.get("备注", "") or slip.get("备注说明", ""),
        ])
    encoded_name = quote(f"导视安装联-{slip.get('联编号', slip_id)}.csv")
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f"attachment; filename=\"signage-slip-{slip_id}.csv\"; "
                                    f"filename*=UTF-8''{encoded_name}"
        },
    )


@router.post("/api/signage-install/slips/{slip_id}/claim")
def claim_slip(slip_id: int, payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    try:
        slip = svc.claim_slip(slip_id, payload)
    except RuleError as exc:
        return _rule_error(exc)
    return {"ok": True, "message": f"安装联 {slip['联编号']} 已领用（{slip.get('领用人') or '班组'}）", "entry": slip}


# ---------------------------------------------------------------- 回执回传

@router.post("/api/signage-install/slips/{slip_id}/receipts")
def add_receipt(slip_id: int, payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    try:
        receipt = svc.record_receipt(slip_id, payload)
    except RuleError as exc:
        return _rule_error(exc)
    return {
        "ok": True,
        "message": f"牌体 {receipt['牌体编号']} 的安装凭据已回传并关联原联 {receipt.get('联编号')}"
                   f"（回执 {receipt['回执编号']}）",
        "entry": receipt,
        "receipt": receipt,
    }


@router.post("/api/signage-install/slips/{slip_id}/receipts/batch")
def add_receipt_batch(slip_id: int, payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    body = as_values(payload)
    receipts = body.get("receipts") or body.get("items") or body.get("回执列表") or []
    batch_no = str(body.get("批次号") or body.get("batch_no") or "")
    try:
        return svc.record_batch(slip_id, receipts if isinstance(receipts, list) else [], batch_no)
    except RuleError as exc:
        return _rule_error(exc)


@router.post("/api/signage-install/receipts")
def add_receipt_by_code(payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    """不经过联 id、直接按「联编号」回传（现场系统重新打开后补交的主入口）。"""
    body = as_values(payload)
    ref = body.get("联编号") or body.get("slip_code") or body.get("slip_id") or body.get("联id")
    try:
        receipt = svc.record_receipt(ref, body)
    except RuleError as exc:
        return _rule_error(exc)
    return {
        "ok": True,
        "message": f"牌体 {receipt['牌体编号']} 的补交回执已关联原下发联 {receipt.get('联编号')}"
                   f"（回执 {receipt['回执编号']}）",
        "entry": receipt,
        "receipt": receipt,
    }


@router.get("/api/signage-install/receipts")
def list_receipts(request: Request) -> dict[str, Any]:
    filters = {
        key: value.strip()
        for key, value in request.query_params.items()
        if key in ("版本号", "版本", "联编号", "牌体编号", "安装区域", "状态") and value.strip()
    }
    return svc.list_receipts(filters)


@router.get("/api/signage-install/trace")
def trace_sign(request: Request) -> dict[str, Any]:
    code = _query(request, "牌体编号", "sign_code", "code")
    try:
        return svc.trace_sign(code)
    except RuleError as exc:
        return _rule_error(exc)


# ------------------------------------------------------- 终版核验 / 开放评估

@router.get("/api/signage-install/final-verification")
def final_verification(request: Request) -> dict[str, Any]:
    version_ref = _query(request, "版本号", "版本编号", "version", "版本") or "latest"
    zone = _query(request, "安装区域", "zone")
    try:
        return svc.final_verification(version_ref, zone)
    except RuleError as exc:
        return _rule_error(exc)


@router.get("/api/signage-install/open-evaluation")
def open_evaluation(request: Request) -> dict[str, Any]:
    gate = _query(request, "开放点", "gate", "入口")
    version_ref = _query(request, "版本号", "版本编号", "version") or "latest"
    policy = _query(request, "策略", "policy") or "equivalence"
    try:
        return svc.evaluate_open(gate, version_ref, policy)
    except RuleError as exc:
        return _rule_error(exc)


@router.post("/api/signage-install/open-applications")
def create_application(payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    try:
        application = svc.create_application(payload)
    except RuleError as exc:
        return _rule_error(exc)
    evaluation = application.get("评估结论") or {}
    return {
        "ok": True,
        "message": f"开放申请 {application['申请编号']} 已受理：{evaluation.get('decision', '')}",
        "entry": application,
        "application": application,
        "evaluation": evaluation,
    }


@router.get("/api/signage-install/open-applications")
def list_applications() -> dict[str, Any]:
    items = svc.applications()
    return {"ok": True, "items": items, "total": len(items)}


@router.get("/api/signage-install/open-applications/{app_id}")
def get_application(app_id: int) -> dict[str, Any]:
    application = svc.get_application(app_id)
    if application is None:
        raise HTTPException(status_code=404, detail=f"开放申请 {app_id} 不存在")
    return application


@router.post("/api/signage-install/open-applications/{app_id}/ruling")
def rule_application(app_id: int, payload: dict[str, Any] = Body(default_factory=dict)) -> dict[str, Any]:
    try:
        application = svc.rule_application(app_id, payload)
    except RuleError as exc:
        return _rule_error(exc)
    return {"ok": True, "message": f"开放申请 {application['申请编号']} 裁定为「{application['裁定结论']}」", "entry": application}


# ---------------------------------------------------------------- 演示重置

@router.post("/api/signage-install/reset")
def reset_scenario() -> dict[str, Any]:
    return svc.reset_scenario()
