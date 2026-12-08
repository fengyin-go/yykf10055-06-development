"""导视安装联 S11 场景种子数据。

同一现场两个导视版本交接的标准剧情：

- V1 为旧纸联版导视，已按「北馆 / 南馆」分区下发纸质安装联；
- V2 为布展终版发布后的新版导视，按版本 + 区域新发电子安装联；
- S-1 旧联已装，V2 的安装位置与指向与 V1 完全相同（同牌体证据可沿认）；
- S-2 旧联已装（按旧指向），V2 改变了指向，必须用 V2 联改装并回传；
- S-3 尚未安装；
- 旧纸联首批半批回传失败，班组重新进入系统后补交的回执仍关联原下发联。

验收脚本可以直接基于这些在册编码驱动，也可以通过发联/回传接口自建数据；
服务层的所有规则都按「联 → 明细 → 回执」的归属关系执行。
"""
from __future__ import annotations

from typing import Any


def _version(
    *,
    vid: int,
    version_code: str,
    version_no: str,
    version_name: str,
    guide_version: str,
    published_at: str,
    final_code: str,
    specs: list[dict[str, Any]],
    remark: str,
) -> dict[str, Any]:
    return {
        "id": vid,
        "status": "已发布",
        "pending": False,
        "abnormal": False,
        "版本编号": version_code,
        "版本号": version_no,
        "版本名称": version_name,
        "导视版本": guide_version,
        "关联布展终版": final_code,
        "发布时间": published_at,
        "负责人": "导视岗·林岚",
        "备注说明": remark,
        "specs": specs,
    }


def _spec(
    *,
    code: str,
    zone: str,
    location: str,
    direction: str,
    gate: str,
    order: int,
    item_id: int,
) -> dict[str, Any]:
    return {
        "明细id": item_id,
        "牌体编号": code,
        "安装区域": zone,
        "安装位置": location,
        "指向区域": direction,
        "关联开放点": gate,
        "序号": order,
    }


def _receipt(
    *,
    receipt_code: str,
    item_id: int,
    sign_code: str,
    location: str,
    direction: str,
    installer: str,
    installed_at: str,
    batch_no: str,
    credential_code: str,
    credential_note: str,
    status: str,
    supplemental: bool,
    remark: str,
) -> dict[str, Any]:
    return {
        "回执编号": receipt_code,
        "明细id": item_id,
        "牌体编号": sign_code,
        "实际安装位置": location,
        "实际指向区域": direction,
        "位置相符": True,
        "指向相符": True,
        "符合版本要求": True,
        "安装人": installer,
        "安装班组": "导视安装一班",
        "回传时间": installed_at,
        "批次号": batch_no,
        "凭据编号": credential_code,
        "凭据说明": credential_note,
        "状态": status,
        "补交": supplemental,
        "备注": remark,
    }


def build_signage_seed() -> dict[str, list[dict[str, Any]]]:
    """返回三个导视安装联集合的初始行：版本牌目、安装联（含回执）、开放申请。"""

    versions: list[dict[str, Any]] = [
        _version(
            vid=1,
            version_code="SIGN-VER-V1",
            version_no="V1",
            version_name="旧版导视（纸质安装联）",
            guide_version="导视版本V1",
            published_at="2026-11-20 09:00",
            final_code="FINA-2026-1120",
            remark="上一版布展终版导视版本，现场沿用纸质分区安装联施工。",
            specs=[
                _spec(item_id=101, code="S-1", zone="北馆", location="北入口",
                      direction="向北直行，进入北馆展厅", gate="北入口", order=1),
                _spec(item_id=102, code="S-2", zone="北馆", location="西入口",
                      direction="东行，通往北馆主通道", gate="西入口", order=2),
                _spec(item_id=103, code="S-3", zone="北馆", location="北馆中厅",
                      direction="向南，通往南馆连廊", gate="中厅通道", order=3),
                _spec(item_id=201, code="S-4", zone="南馆", location="南入口",
                      direction="向北进入南馆展厅", gate="南入口", order=4),
            ],
        ),
        _version(
            vid=2,
            version_code="SIGN-VER-V2",
            version_no="V2",
            version_name="布展终版导视（新版）",
            guide_version="导视版本V2（布展终版）",
            published_at="2026-12-08 08:30",
            final_code="FINA-2026-1208",
            remark="布展终版发布后启用：S-1 位置与指向完全不变；S-2 指向调整；S-3 仍待安装。",
            specs=[
                # S-1：与 V1 逐字一致 —— 同牌体同位置同指向。
                _spec(item_id=301, code="S-1", zone="北馆", location="北入口",
                      direction="向北直行，进入北馆展厅", gate="北入口", order=1),
                # S-2：位置仍在西入口，指向由东行改为西行新动线。
                _spec(item_id=302, code="S-2", zone="北馆", location="西入口",
                      direction="西行，通往西展区新动线", gate="西入口", order=2),
                _spec(item_id=303, code="S-3", zone="北馆", location="北馆中厅",
                      direction="向南，通往南馆连廊", gate="中厅通道", order=3),
                _spec(item_id=401, code="S-4", zone="南馆", location="南入口",
                      direction="向北进入南馆展厅", gate="南入口", order=4),
            ],
        ),
    ]

    slips: list[dict[str, Any]] = [
        {
            "id": 1,
            "status": "部分回传",
            "pending": True,
            "abnormal": False,
            "联编号": "AZL-V1-BEI-001",
            "联名称": "北馆导视安装联（V1旧纸联）",
            "版本编号": "SIGN-VER-V1",
            "版本号": "V1",
            "导视版本": "导视版本V1",
            "安装区域": "北馆",
            "载体形式": "纸质旧联",
            "领用班组": "导视安装一班",
            "领用人": "周建国",
            "联系电话": "138-0000-1101",
            "下发时间": "2026-11-21 08:30",
            "领用时间": "2026-11-21 09:10",
            "备注说明": (
                "旧纸联现场施工。新版刚发布时首批回传半批失败，仅 S-1 回执入账；"
                "班组重新打开导视系统后补交 S-2 回执，补交回执仍关联本原下发联，未另开新联。"
                "S-3 尚未安装。"
            ),
            "items": [
                _spec(item_id=101, code="S-1", zone="北馆", location="北入口",
                      direction="向北直行，进入北馆展厅", gate="北入口", order=1),
                _spec(item_id=102, code="S-2", zone="北馆", location="西入口",
                      direction="东行，通往北馆主通道", gate="西入口", order=2),
                _spec(item_id=103, code="S-3", zone="北馆", location="北馆中厅",
                      direction="向南，通往南馆连廊", gate="中厅通道", order=3),
            ],
            "receipts": [
                _receipt(
                    receipt_code="HZ-V1-BEI-S1-01", item_id=101, sign_code="S-1",
                    location="北入口", direction="向北直行，进入北馆展厅",
                    installer="周建国", installed_at="2026-12-08 09:05",
                    batch_no="PC-V1-BEI-001-FIRST",
                    credential_code="PZ-S1-20261208-01",
                    credential_note="现场安装照片2张、定位打卡",
                    status="已核验", supplemental=False,
                    remark="首批半批回传中成功入账的 S-1 回执。",
                ),
                _receipt(
                    receipt_code="HZ-V1-BEI-S2-01", item_id=102, sign_code="S-2",
                    location="西入口", direction="东行，通往北馆主通道",
                    installer="周建国", installed_at="2026-12-08 09:46",
                    batch_no="PC-V1-BEI-001-SUPPLEMENT",
                    credential_code="PZ-S2-20261208-02",
                    credential_note="旧指向牌面照片3张、安装定位",
                    status="已回传", supplemental=True,
                    remark="首批回传失败后补交，与原下发联 AZL-V1-BEI-001 关联；按 V1 旧指向实装。",
                ),
            ],
        },
        {
            "id": 2,
            "status": "已回传齐",
            "pending": False,
            "abnormal": False,
            "联编号": "AZL-V1-NAN-001",
            "联名称": "南馆导视安装联（V1旧纸联）",
            "版本编号": "SIGN-VER-V1",
            "版本号": "V1",
            "导视版本": "导视版本V1",
            "安装区域": "南馆",
            "载体形式": "纸质旧联",
            "领用班组": "导视安装二班",
            "领用人": "李海",
            "联系电话": "138-0000-2202",
            "下发时间": "2026-11-21 08:40",
            "领用时间": "2026-11-21 09:20",
            "备注说明": "南馆分区旧纸联，S-4 已按 V1 安装回传。",
            "items": [
                _spec(item_id=201, code="S-4", zone="南馆", location="南入口",
                      direction="向北进入南馆展厅", gate="南入口", order=1),
            ],
            "receipts": [
                _receipt(
                    receipt_code="HZ-V1-NAN-S4-01", item_id=201, sign_code="S-4",
                    location="南入口", direction="向北进入南馆展厅",
                    installer="李海", installed_at="2026-11-25 16:20",
                    batch_no="PC-V1-NAN-001-A",
                    credential_code="PZ-S4-20261125-01",
                    credential_note="现场照片2张",
                    status="已核验", supplemental=False, remark="南馆 S-4 按 V1 安装完成。",
                ),
            ],
        },
        {
            "id": 3,
            "status": "已领用",
            "pending": True,
            "abnormal": False,
            "联编号": "AZL-V2-BEI-001",
            "联名称": "北馆导视安装联（V2布展终版）",
            "版本编号": "SIGN-VER-V2",
            "版本号": "V2",
            "导视版本": "导视版本V2（布展终版）",
            "安装区域": "北馆",
            "载体形式": "电子安装联",
            "领用班组": "导视安装一班",
            "领用人": "周建国",
            "联系电话": "138-0000-1101",
            "下发时间": "2026-12-08 08:40",
            "领用时间": "2026-12-08 08:55",
            "备注说明": (
                "布展终版发布后按 V2 + 北馆发联。S-1 规格未变可做本版确认；"
                "S-2 指向已改为西行新动线，必须按本联改装并回传；S-3 待安装。"
            ),
            "items": [
                _spec(item_id=301, code="S-1", zone="北馆", location="北入口",
                      direction="向北直行，进入北馆展厅", gate="北入口", order=1),
                _spec(item_id=302, code="S-2", zone="北馆", location="西入口",
                      direction="西行，通往西展区新动线", gate="西入口", order=2),
                _spec(item_id=303, code="S-3", zone="北馆", location="北馆中厅",
                      direction="向南，通往南馆连廊", gate="中厅通道", order=3),
            ],
            "receipts": [],
        },
        {
            "id": 4,
            "status": "已下发",
            "pending": True,
            "abnormal": False,
            "联编号": "AZL-V2-NAN-001",
            "联名称": "南馆导视安装联（V2布展终版）",
            "版本编号": "SIGN-VER-V2",
            "版本号": "V2",
            "导视版本": "导视版本V2（布展终版）",
            "安装区域": "南馆",
            "载体形式": "电子安装联",
            "领用班组": "导视安装二班",
            "领用人": "李海",
            "联系电话": "138-0000-2202",
            "下发时间": "2026-12-08 08:42",
            "领用时间": "",
            "备注说明": "南馆分区 V2 安装联，等待班组领用。",
            "items": [
                _spec(item_id=401, code="S-4", zone="南馆", location="南入口",
                      direction="向北进入南馆展厅", gate="南入口", order=1),
            ],
            "receipts": [],
        },
    ]

    # 给联内回执补齐与运行时回执一致的归属字段（联编号/版次/区域）。
    for slip in slips:
        for receipt in slip.get("receipts", []):
            receipt.setdefault("联编号", slip["联编号"])
            receipt.setdefault("slip_id", slip["id"])
            receipt.setdefault("版本编号", slip["版本编号"])
            receipt.setdefault("版本号", slip["版本号"])
            receipt.setdefault("安装区域", slip["安装区域"])

    return {
        "signage-version": versions,
        "signage-slip": slips,
        "signage-open": [],
    }
