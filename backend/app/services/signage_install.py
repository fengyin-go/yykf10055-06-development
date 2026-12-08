"""导视安装联领域服务。

业务链路：布展终版发布 → 按「导视版本 + 安装区域」发分区安装联 → 班组领用 →
凭联施工并回传安装凭据（可批量、可补交，回执始终关联原下发联）→ 布展终版按
分区联核验本版布设 → 入口开放评估（同规格旧牌证据可沿认，变更牌必须新版确认）。

所有规则只在本服务内实现，路由层不做业务判断（与仓库约定一致）。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any, Callable

from app.services.base import BaseModuleService
from app.signage_scenario import build_signage_seed
from app.store import store

VERSION_KEY = "signage-version"
SLIP_KEY = "signage-slip"
OPEN_KEY = "signage-open"

SLIP_STATUS_ORDER = [
    "待领用",
    "已下发",
    "已领用",
    "回传中",
    "部分回传",
    "已回传齐",
    "已核验",
    "已撤回",
]

ZONE_CODES = {"北馆": "BEI", "南馆": "NAN", "东馆": "DONG", "西馆": "XI", "中厅": "ZT"}

# 开放评估策略：equivalence 允许沿认「同牌体 + 同位置 + 同指向」的旧版确认证据；
# strict 只认目标版本安装联上的本版回执。
POLICY_EQUIVALENCE = "equivalence"
POLICY_STRICT = "strict"


class RuleError(Exception):
    """业务规则不满足；路由统一转成 {ok: false, message}（HTTP 200，与既有动作契约一致）。"""


def now_text() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def norm_text(value: Any) -> str:
    """归一化规格文本：去空白与常见标点，便于比较位置/指向是否完全一致。"""
    text = str(value or "")
    for ch in (" ", "　", "\t", "\n", "\r", "，", ",", "。", "、", "；", ";", "（", "）", "(", ")", "·", "-", "—"):
        text = text.replace(ch, "")
    return text.strip().casefold()


def spec_equal(left: Any, right: Any) -> bool:
    """两条版本牌目在「安装位置 + 指向区域」上是否完全相同。"""
    return norm_text(left) and norm_text(left) == norm_text(right)


def actual_matches_requirement(actual: Any, required: Any) -> bool:
    """现场实装文本是否满足联面要求。

    受控的版本牌目用精确归一化比较；现场回填可能带括号补充说明，
    因此允许归一化后的包含关系，避免把「北入口（门区内右侧）」误判为不符。
    """
    a = norm_text(actual)
    r = norm_text(required)
    if not r:
        return True
    if not a:
        return False
    return a == r or r in a or a in r


def as_values(payload: Any) -> dict[str, Any]:
    """兼容 {values: {...}} 与直接扁平 body 两种请求形态。"""
    if isinstance(payload, dict) and isinstance(payload.get("values"), dict):
        merged = dict(payload["values"])
        for key, value in payload.items():
            if key != "values" and key not in merged:
                merged[key] = value
        return merged
    return dict(payload or {})


def first_present(values: dict[str, Any], *keys: str, default: Any = "") -> Any:
    for key in keys:
        if key in values and str(values.get(key) or "").strip():
            return values[key]
    return default


def next_id(rows: list[dict[str, Any]]) -> int:
    return max((int(row.get("id", 0) or 0) for row in rows), default=0) + 1


def zone_code(zone: str) -> str:
    zone = str(zone or "").strip()
    if zone in ZONE_CODES:
        return ZONE_CODES[zone]
    if zone:
        return "Z" + str(abs(hash(zone)) % 1000).zfill(3)
    return "ZONE"


def trailing_seq(code: str) -> int:
    digits = ""
    for ch in reversed(str(code)):
        if ch.isdigit():
            digits = ch + digits
        elif digits:
            break
    return int(digits or 0)


class SignageInstallService(BaseModuleService):
    """导视安装联模块服务：通用资源接口以 SLIP_KEY 为集合，富业务走专用方法。"""

    MODULE = SLIP_KEY
    ENTITY = "导视安装联"
    LIST_FIELDS = [
        "联编号", "联名称", "版本编号", "版本号", "导视版本", "安装区域",
        "载体形式", "领用班组", "领用人", "下发时间", "领用时间", "备注说明",
    ]
    REQUIRED_FIELDS = ["联编号", "版本号", "安装区域"]
    STATUS_ORDER = SLIP_STATUS_ORDER
    ACTION_RULES = {
        "下发安装联": "已下发",
        "领用安装联": "已领用",
        "核验安装联": "已核验",
        "撤回安装联": "已撤回",
    }
    NEGATIVE_ACTIONS = ["撤回安装联"]

    # ------------------------------------------------------------------ 读取

    def create_entry(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, list[str]]:
        """通用资源接口 POST /api/{signage-slip...} 的入口：同样走完整发联逻辑。

        路由层约定返回 (entry, missing)；业务规则错误以单条 missing 信息回传，
        由资源路由包装成 {ok: false, message}。
        """
        try:
            slip = self.issue_slip(values)
        except RuleError as exc:
            return None, [str(exc)]
        return slip, []

    def versions(self) -> list[dict[str, Any]]:
        return list(store.rows(VERSION_KEY))

    def slips(self) -> list[dict[str, Any]]:
        return list(store.rows(SLIP_KEY))

    def applications(self) -> list[dict[str, Any]]:
        return list(store.rows(OPEN_KEY))

    def get_version(self, ref: Any) -> dict[str, Any] | None:
        return self._resolve_version(ref, self.versions())

    def get_slip(self, ref: Any) -> dict[str, Any] | None:
        return self._resolve_slip(ref, self.slips())

    def get_application(self, app_id: int) -> dict[str, Any] | None:
        return store.find(OPEN_KEY, app_id)

    def _resolve_version(self, ref: Any, versions: list[dict[str, Any]]) -> dict[str, Any] | None:
        if ref is None or str(ref).strip() in ("", "latest", "最新", "current"):
            published = [v for v in versions if v.get("status") == "已发布"]
            pool = published or versions
            return max(pool, key=lambda v: (int(v.get("id", 0)), str(v.get("发布时间", ""))), default=None)
        text = str(ref).strip()
        if str(text).isdigit():
            found = next((v for v in versions if int(v.get("id", 0)) == int(text)), None)
            if found:
                return found
        return next(
            (v for v in versions
             if text in (v.get("版本编号"), v.get("版本号"), v.get("导视版本"), v.get("版本名称"))),
            None,
        )

    def _resolve_slip(self, ref: Any, slips: list[dict[str, Any]]) -> dict[str, Any] | None:
        if ref is None:
            return None
        if isinstance(ref, dict):
            ref = ref.get("id") or ref.get("联编号") or ref.get("slip_id") or ref.get("slip_code")
        text = str(ref).strip()
        if text.isdigit():
            found = next((s for s in slips if int(s.get("id", 0)) == int(text)), None)
            if found:
                return found
        return next((s for s in slips if text in (s.get("联编号"), s.get("联名称"))), None)

    # ------------------------------------------------------------ 版本与牌目

    def create_version(self, payload: dict[str, Any]) -> dict[str, Any]:
        values = as_values(payload)
        code = str(first_present(values, "版本编号", "version_code") or "").strip()
        no = str(first_present(values, "版本号", "version_no") or "").strip()
        if not code and not no:
            raise RuleError("缺少导视版本标识：至少提供「版本编号」或「版本号」（如 V2）")
        specs = self._normalize_specs(values.get("specs") or values.get("牌目") or values.get("items"))
        versions = self.versions()
        if any(v.get("版本编号") == code for v in versions if code):
            raise RuleError(f"导视版本编号 {code} 已存在，不能重复登记")
        if any(v.get("版本号") == no for v in versions if no):
            raise RuleError(f"导视版本号 {no} 已存在，同一版本号不能重复发布牌目")

        def mutate(rows: list[dict[str, Any]]) -> dict[str, Any]:
            version = {
                "id": next_id(rows),
                "status": "草稿",
                "pending": True,
                "abnormal": False,
                "版本编号": code or f"SIGN-VER-{no}",
                "版本号": no or code,
                "版本名称": str(first_present(values, "版本名称", "name") or f"导视版本{no or code}"),
                "导视版本": str(first_present(values, "导视版本", "guide_version") or no or code),
                "关联布展终版": str(first_present(values, "关联布展终版", "final_code") or ""),
                "发布时间": "",
                "负责人": str(first_present(values, "负责人") or ""),
                "备注说明": str(first_present(values, "备注说明", "remark") or ""),
                "specs": specs,
            }
            rows.append(version)
            return version

        return self._mutate(VERSION_KEY, mutate)

    def publish_version(self, version_id: int) -> dict[str, Any]:
        def mutate(rows: list[dict[str, Any]]) -> dict[str, Any]:
            version = store_find_by_id(rows, version_id)
            if version is None:
                raise RuleError(f"导视版本 {version_id} 不存在")
            if not version.get("specs"):
                raise RuleError("版本牌目为空，不能发布；请先登记该版本的牌体位置与指向")
            version["status"] = "已发布"
            version["pending"] = False
            version["发布时间"] = version.get("发布时间") or now_text()
            return version

        return self._mutate(VERSION_KEY, mutate)

    @staticmethod
    def _normalize_specs(raw: Any) -> list[dict[str, Any]]:
        if not raw:
            return []
        if isinstance(raw, dict):
            raw = [raw]
        specs: list[dict[str, Any]] = []
        for index, item in enumerate(raw, start=1):
            if not isinstance(item, dict):
                continue
            code = str(first_present(item, "牌体编号", "sign_code", "code") or "").strip()
            if not code:
                continue
            specs.append({
                "明细id": int(item.get("明细id") or item.get("item_id") or (9000 + index)),
                "牌体编号": code,
                "安装区域": str(first_present(item, "安装区域", "zone") or "").strip(),
                "安装位置": str(first_present(item, "安装位置", "location") or "").strip(),
                "指向区域": str(first_present(item, "指向区域", "指向", "direction") or "").strip(),
                "关联开放点": str(first_present(item, "关联开放点", "开放点", "gate") or "").strip(),
                "序号": int(item.get("序号") or index),
            })
        return specs

    # ------------------------------------------------------------------ 发联

    def issue_slip(self, payload: dict[str, Any]) -> dict[str, Any]:
        """按导视版本 + 安装区域下发一张分区安装联，明细快照取自版本牌目。"""
        values = as_values(payload)
        version_ref = first_present(values, "版本编号", "版本号", "version_code", "version_no", "版本")
        zone = str(first_present(values, "安装区域", "zone") or "").strip()
        if version_ref == "":
            raise RuleError("发联失败：缺少「导视版本」（版本编号或版本号，如 V2）")
        if not zone:
            raise RuleError("发联失败：缺少「安装区域」（如 北馆），安装联必须按分区下发")

        version = self._resolve_version(version_ref, self.versions())
        if version is None:
            raise RuleError(f"导视版本 {version_ref} 不存在，请先登记并发布版本牌目")
        if version.get("status") != "已发布":
            raise RuleError(f"导视版本 {version.get('版本号')} 尚未发布，布展终版发布后才能按版发联")

        zone_specs = [s for s in version.get("specs", []) if str(s.get("安装区域", "")).strip() == zone]
        if not zone_specs:
            known = "、".join(sorted({str(s.get("安装区域")) for s in version.get("specs", []) if s.get("安装区域")}))
            raise RuleError(f"版本 {version.get('版本号')} 的牌目中没有「{zone}」分区的牌体" + (f"（已有分区：{known}）" if known else ""))

        wanted = first_present(values, "牌体编号", "sign_codes", "牌体", default="")
        wanted_codes = self._parse_code_list(wanted)
        if wanted_codes:
            zone_specs = [s for s in zone_specs if s["牌体编号"] in wanted_codes]
            missing = [code for code in wanted_codes if code not in {s["牌体编号"] for s in zone_specs}]
            if missing:
                raise RuleError(f"牌体 {'、'.join(missing)} 不属于 {version.get('版本号')} 的「{zone}」分区，不能写入本联")

        team = str(first_present(values, "领用班组", "班组", "team") or "").strip()
        claimant = str(first_present(values, "领用人", "领用负责人", "claimant") or "").strip()
        carrier = str(first_present(values, "载体形式", "carrier") or "电子安装联").strip()
        custom_code = str(first_present(values, "联编号", "slip_code", "code") or "").strip()

        def mutate(rows: list[dict[str, Any]]) -> dict[str, Any]:
            if custom_code and any(s.get("联编号") == custom_code for s in rows):
                raise RuleError(f"安装联编号 {custom_code} 已存在")
            existing = [s for s in rows if s.get("版本号") == version.get("版本号") and s.get("安装区域") == zone]
            seq = max((trailing_seq(s.get("联编号", "")) for s in existing), default=0) + 1
            slip_code = custom_code or f"AZL-{version.get('版本号')}-{zone_code(zone)}-{seq:03d}"
            base_item_id = max((int(i.get("明细id", 0)) for s in rows for i in s.get("items", [])), default=0)
            items: list[dict[str, Any]] = []
            for offset, spec in enumerate(zone_specs, start=1):
                item = dict(spec)
                item["明细id"] = int(spec.get("明细id") or base_item_id + offset)
                items.append(item)
            slip = {
                "id": next_id(rows),
                "status": "已下发",
                "pending": True,
                "abnormal": False,
                "联编号": slip_code,
                "联名称": str(first_present(values, "联名称", "name") or f"{zone}导视安装联（{version.get('版本号')}）"),
                "版本编号": version.get("版本编号"),
                "版本号": version.get("版本号"),
                "导视版本": version.get("导视版本"),
                "安装区域": zone,
                "载体形式": carrier,
                "领用班组": team,
                "领用人": claimant,
                "联系电话": str(first_present(values, "联系电话", "phone") or ""),
                "下发时间": now_text(),
                "领用时间": "",
                "备注说明": str(first_present(values, "备注说明", "remark") or ""),
                "items": items,
                "receipts": [],
            }
            rows.append(slip)
            return slip

        return self._mutate(SLIP_KEY, mutate)

    @staticmethod
    def _parse_code_list(raw: Any) -> list[str]:
        if raw is None:
            return []
        if isinstance(raw, (list, tuple)):
            return [str(c).strip() for c in raw if str(c or "").strip()]
        text = str(raw)
        for sep in ("，", ",", "、", ";", "；", "\n", " "):
            text = text.replace(sep, "|")
        return [part.strip() for part in text.split("|") if part.strip()]

    def claim_slip(self, slip_ref: Any, payload: dict[str, Any] | None = None) -> dict[str, Any]:
        values = as_values(payload or {})

        def mutate(rows: list[dict[str, Any]]) -> dict[str, Any]:
            slip = self._resolve_slip(slip_ref, rows)
            if slip is None:
                raise RuleError(f"安装联 {slip_ref} 不存在")
            if slip.get("status") == "已撤回":
                raise RuleError(f"安装联 {slip.get('联编号')} 已撤回，不能领用")
            slip["status"] = "已领用"
            slip["pending"] = True
            slip["领用时间"] = slip.get("领用时间") or now_text()
            if values.get("领用班组"):
                slip["领用班组"] = str(values["领用班组"])
            if values.get("领用人"):
                slip["领用人"] = str(values["领用人"])
            return slip

        return self._mutate(SLIP_KEY, mutate)

    # ------------------------------------------------------------------ 回传

    def record_receipt(self, slip_ref: Any, payload: dict[str, Any], batch_no: str = "") -> dict[str, Any]:
        """单条现场回执；规则全部在写事务内校验，保证同联同牌唯一。"""
        values = as_values(payload)
        results = self.record_batch(slip_ref, [values], batch_no=batch_no or str(values.get("批次号") or ""))
        if results["failed"]:
            raise RuleError(results["results"][0]["message"])
        return results["results"][0]["receipt"]

    def record_batch(
        self,
        slip_ref: Any,
        receipts: list[dict[str, Any]],
        batch_no: str = "",
    ) -> dict[str, Any]:
        """批量回传：逐条校验、合法即入账、非法回传逐条原因（支持半批失败后补交）。"""
        if not isinstance(receipts, list) or not receipts:
            raise RuleError("批量回传缺少 receipts 明细列表")
        batch_no = str(batch_no or "").strip() or f"PC-{datetime.now().strftime('%Y%m%d%H%M%S')}"

        def mutate(rows: list[dict[str, Any]]) -> dict[str, Any]:
            slip = self._resolve_slip(slip_ref, rows)
            if slip is None:
                raise RuleError(f"安装联 {slip_ref} 不存在或已归档")
            if slip.get("status") == "已撤回":
                raise RuleError(f"安装联 {slip.get('联编号')} 已撤回，不能回传")
            results: list[dict[str, Any]] = []
            success = 0
            for index, raw in enumerate(receipts, start=1):
                entry = as_values(raw)
                code = str(first_present(entry, "牌体编号", "sign_code", "code") or "").strip()
                if not code:
                    results.append({"index": index, "牌体编号": "", "ok": False,
                                    "message": "缺少牌体编号，本条回执未入账"})
                    continue
                try:
                    receipt = self._append_receipt(rows, slip, code, entry, batch_no, index)
                except RuleError as exc:
                    results.append({"index": index, "牌体编号": code, "ok": False, "message": str(exc)})
                    continue
                success += 1
                results.append({"index": index, "牌体编号": code, "ok": True,
                                "message": f"牌体 {code} 安装回执已入账（{receipt['回执编号']}）",
                                "receipt": receipt})
            self._recompute_slip_status(slip)
            total = len(receipts)
            return {
                "ok": success == total,
                "partial": 0 < success < total,
                "message": f"批量回传完成：成功 {success} 条，失败 {total - success} 条（批次 {batch_no}）",
                "批次号": batch_no,
                "total": total,
                "success": success,
                "failed": total - success,
                "results": results,
                "slip": self._slip_summary(slip),
            }

        return self._mutate(SLIP_KEY, mutate)

    def _append_receipt(
        self,
        rows: list[dict[str, Any]],
        slip: dict[str, Any],
        code: str,
        entry: dict[str, Any],
        batch_no: str,
        index: int,
    ) -> dict[str, Any]:
        # 1) 归属校验：牌体必须在本联明细内；跨分区给出明确的区域冲突原因。
        item = next((i for i in slip.get("items", []) if str(i.get("牌体编号")) == code), None)
        if item is None:
            other_zone = self._zone_of_sign(code, rows)
            if other_zone and other_zone != slip.get("安装区域"):
                raise RuleError(
                    f"牌体 {code} 属于「{other_zone}」分区，本联是「{slip.get('安装区域')}」安装联 "
                    f"{slip.get('联编号')}，北馆联不能回报{other_zone}牌体"
                    if slip.get("安装区域") == "北馆" else
                    f"牌体 {code} 属于「{other_zone}」分区，本联是「{slip.get('安装区域')}」安装联 "
                    f"{slip.get('联编号')}，不能跨分区回报"
                )
            raise RuleError(f"牌体 {code} 不在安装联 {slip.get('联编号')} 的明细中，请核对原下发联与牌体编号")

        # 2) 唯一性：同张牌在同一次下发（同一张联）中只能记一次实际安装。
        duplicate = next((r for r in slip.get("receipts", []) if str(r.get("牌体编号")) == code), None)
        if duplicate is not None:
            raise RuleError(
                f"牌体 {code} 在安装联 {slip.get('联编号')} 的同一次下发中已记录实际安装"
                f"（回执 {duplicate.get('回执编号')}，{duplicate.get('回传时间')}），不能重复计入"
            )

        required_loc = str(item.get("安装位置") or "")
        required_dir = str(item.get("指向区域") or "")
        actual_loc = str(first_present(entry, "实际安装位置", "实际位置", "actual_location") or required_loc).strip()
        actual_dir = str(first_present(entry, "实际指向区域", "实际指向", "指向", "actual_direction") or required_dir).strip()
        loc_ok = actual_matches_requirement(actual_loc, required_loc)
        dir_ok = actual_matches_requirement(actual_dir, required_dir)

        receipt_code = str(first_present(entry, "回执编号", "receipt_code") or "").strip()
        if receipt_code and any(r.get("回执编号") == receipt_code for s in rows for r in s.get("receipts", [])):
            raise RuleError(f"回执编号 {receipt_code} 已存在，回执不能重复提交")
        if not receipt_code:
            seq = max((trailing_seq(r.get("回执编号", "")) for r in slip.get("receipts", [])), default=0) + 1
            receipt_code = f"HZ-{slip.get('版本号')}-{zone_code(slip.get('安装区域'))}-{code}-{seq:02d}"

        receipt = {
            "回执编号": receipt_code,
            "明细id": item.get("明细id"),
            "牌体编号": code,
            "联编号": slip.get("联编号"),
            "slip_id": slip.get("id"),
            "版本编号": slip.get("版本编号"),
            "版本号": slip.get("版本号"),
            "安装区域": slip.get("安装区域"),
            "安装位置要求": required_loc,
            "指向要求": required_dir,
            "实际安装位置": actual_loc,
            "实际指向区域": actual_dir,
            "位置相符": loc_ok,
            "指向相符": dir_ok,
            "符合版本要求": bool(loc_ok and dir_ok),
            "安装人": str(first_present(entry, "安装人", "施工人", "报装人") or slip.get("领用人") or "现场班组"),
            "安装班组": str(first_present(entry, "安装班组", "班组") or slip.get("领用班组") or ""),
            "回传时间": str(first_present(entry, "回传时间", "安装时间") or now_text()),
            "批次号": str(first_present(entry, "批次号") or batch_no),
            "凭据编号": str(first_present(entry, "凭据编号", "凭证编号", "照片编号") or ""),
            "凭据说明": str(first_present(entry, "凭据说明", "现场说明", "凭据") or ""),
            "状态": "已回传",
            "补交": bool(entry.get("补交", False)),
            "备注": str(first_present(entry, "备注", "remark") or ""),
        }
        slip.setdefault("receipts", []).append(receipt)
        return receipt

    def _zone_of_sign(self, code: str, slip_rows: list[dict[str, Any]]) -> str:
        for version in store.rows(VERSION_KEY):
            for spec in version.get("specs", []):
                if str(spec.get("牌体编号")) == code and spec.get("安装区域"):
                    return str(spec["安装区域"])
        for slip in slip_rows:
            for item in slip.get("items", []):
                if str(item.get("牌体编号")) == code and item.get("安装区域"):
                    return str(item["安装区域"])
        return ""

    @staticmethod
    def _recompute_slip_status(slip: dict[str, Any]) -> None:
        items = slip.get("items", [])
        receipts = slip.get("receipts", [])
        if slip.get("status") == "已撤回":
            return
        if not items:
            return
        receipted = {str(r.get("牌体编号")) for r in receipts}
        done = sum(1 for item in items if str(item.get("牌体编号")) in receipted)
        if done == 0:
            if slip.get("status") == "已回传齐":
                slip["status"] = "已领用"
        elif done < len(items):
            slip["status"] = "部分回传"
        else:
            slip["status"] = "已回传齐"
        slip["pending"] = slip["status"] not in ("已回传齐", "已核验")

    @staticmethod
    def _slip_summary(slip: dict[str, Any]) -> dict[str, Any]:
        items = slip.get("items", [])
        receipts = slip.get("receipts", [])
        conforming = sum(1 for r in receipts if r.get("符合版本要求"))
        return {
            "id": slip.get("id"),
            "联编号": slip.get("联编号"),
            "status": slip.get("status"),
            "安装区域": slip.get("安装区域"),
            "版本号": slip.get("版本号"),
            "明细数": len(items),
            "回执数": len(receipts),
            "符合要求数": conforming,
            "待回传牌体": [i.get("牌体编号") for i in items
                          if str(i.get("牌体编号")) not in {str(r.get("牌体编号")) for r in receipts}],
        }

    # ------------------------------------------------------------------ 查询

    def list_slips(self, filters: dict[str, str] | None = None) -> dict[str, Any]:
        filters = filters or {}
        rows = self.slips()
        version = filters.get("版本号") or filters.get("版本")
        zone = filters.get("安装区域") or filters.get("zone")
        status = filters.get("status")
        keyword = filters.get("keyword")
        if version:
            rows = [s for s in rows if str(version).casefold() in str(s.get("版本号", "")).casefold()
                    or str(version).casefold() in str(s.get("版本编号", "")).casefold()]
        if zone:
            rows = [s for s in rows if str(zone).casefold() in str(s.get("安装区域", "")).casefold()]
        if status:
            rows = [s for s in rows if s.get("status") == status]
        if keyword:
            kw = str(keyword).casefold()
            rows = [s for s in rows
                    if kw in str(s.get("联编号", "")).casefold()
                    or kw in str(s.get("联名称", "")).casefold()
                    or kw in str(s.get("领用班组", "")).casefold()
                    or kw in str(s.get("领用人", "")).casefold()
                    or any(kw in str(i.get("牌体编号", "")).casefold() for i in s.get("items", []))]
        rows = sorted(rows, key=lambda s: int(s.get("id", 0)))
        return {"items": rows, "total": len(rows)}

    def list_receipts(self, filters: dict[str, str] | None = None) -> dict[str, Any]:
        filters = filters or {}
        out: list[dict[str, Any]] = []
        for slip in self.slips():
            for receipt in slip.get("receipts", []):
                row = dict(receipt)
                row.setdefault("联编号", slip.get("联编号"))
                row["联状态"] = slip.get("status")
                out.append(row)
        if filters.get("版本号") or filters.get("版本"):
            ver = filters.get("版本号") or filters.get("版本")
            out = [r for r in out if str(ver).casefold() in str(r.get("版本号", "")).casefold()]
        if filters.get("联编号"):
            code = filters["联编号"]
            out = [r for r in out if code in str(r.get("联编号", ""))]
        if filters.get("牌体编号"):
            code = filters["牌体编号"]
            out = [r for r in out if str(r.get("牌体编号")) == str(code)]
        if filters.get("安装区域"):
            zone = filters["安装区域"]
            out = [r for r in out if str(zone).casefold() in str(r.get("安装区域", "")).casefold()]
        if filters.get("状态"):
            out = [r for r in out if r.get("状态") == filters["状态"]]
        out.sort(key=lambda r: str(r.get("回传时间", "")), reverse=True)
        return {"items": out, "total": len(out)}

    def trace_sign(self, sign_code: str) -> dict[str, Any]:
        code = str(sign_code or "").strip()
        if not code:
            raise RuleError("缺少牌体编号，无法追溯回执")
        version_history: list[dict[str, Any]] = []
        for version in self.versions():
            spec = next((s for s in version.get("specs", []) if str(s.get("牌体编号")) == code), None)
            if spec:
                version_history.append({
                    "版本编号": version.get("版本编号"),
                    "版本号": version.get("版本号"),
                    "版本名称": version.get("版本名称"),
                    "状态": version.get("status"),
                    "发布时间": version.get("发布时间"),
                    "牌目": spec,
                })
        receipts = [r for r in self.list_receipts({"牌体编号": code})["items"]]
        by_version: dict[str, int] = {}
        for receipt in receipts:
            key = str(receipt.get("版本号") or "未知版本")
            by_version[key] = by_version.get(key, 0) + 1
        return {
            "ok": True,
            "牌体编号": code,
            "版本牌目": version_history,
            "回执": receipts,
            "回执按版次计数": by_version,
            "回执总数": len(receipts),
            "说明": "回执按实际下发版次永久保留，旧版回执不会因新版发布而被覆盖或重复计数。",
        }

    # --------------------------------------------------------- 终版核验/开放评估

    def _flatten_receipts(self) -> list[tuple[dict[str, Any], dict[str, Any]]]:
        indexed: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for slip in self.slips():
            for receipt in slip.get("receipts", []):
                indexed.append((receipt, slip))
        return indexed

    def _assess_sign(self, code: str, target: dict[str, Any]) -> dict[str, Any]:
        target_spec = next((s for s in target.get("specs", []) if str(s.get("牌体编号")) == code), None)
        if target_spec is None:
            raise RuleError(f"目标版本 {target.get('版本号')} 牌目中没有牌体 {code}")
        indexed = self._flatten_receipts()
        target_no = str(target.get("版本号"))
        target_code = str(target.get("版本编号"))

        current: list[tuple[dict[str, Any], dict[str, Any]]] = []
        old: list[tuple[dict[str, Any], dict[str, Any]]] = []
        for receipt, slip in indexed:
            same_version = (
                str(receipt.get("版本号") or slip.get("版本号")) == target_no
                or str(receipt.get("版本编号") or slip.get("版本编号")) == target_code
            )
            if str(receipt.get("牌体编号")) != code:
                continue
            (current if same_version else old).append((receipt, slip))

        def latest(pairs: list[tuple[dict[str, Any], dict[str, Any]]]) -> tuple[dict[str, Any], dict[str, Any]] | None:
            if not pairs:
                return None
            return sorted(pairs, key=lambda p: (str(p[0].get("回传时间", "")), int(p[0].get("id", 0) or 0)))[-1]

        current_latest = latest(current)
        old_latest = latest(old)

        current_state = "无本版回执"
        current_evidence = None
        if current_latest is not None:
            receipt, slip = current_latest
            conforms = (
                actual_matches_requirement(receipt.get("实际安装位置"), target_spec.get("安装位置"))
                and actual_matches_requirement(receipt.get("实际指向区域"), target_spec.get("指向区域"))
            )
            current_evidence = self._evidence(receipt, slip, target_spec, conforms)
            current_state = "已按本版布设" if conforms else "本版回传但与要求不符"

        old_evidence = [self._evidence(r, s, self._item_of(s, code), True) for r, s in old]
        equivalent = False
        equivalence_basis = ""
        if old_latest is not None:
            old_receipt, old_slip = old_latest
            old_item = self._item_of(old_slip, code) or {}
            same_position = spec_equal(target_spec.get("安装位置"), old_item.get("安装位置"))
            same_direction = spec_equal(target_spec.get("指向区域"), old_item.get("指向区域"))
            equivalent = bool(same_position and same_direction)
            if equivalent:
                equivalence_basis = (
                    f"同一牌体 {code} 已有 {old_slip.get('联编号')}（{old_slip.get('版本号')} 旧联）"
                    f"回执 {old_receipt.get('回执编号')} 经确认；新版 {target_no} 的安装位置"
                    f"「{target_spec.get('安装位置')}」与指向「{target_spec.get('指向区域')}」和旧联完全一致，"
                    "可沿经确认的同一牌体证据核准。"
                )
            else:
                changes = []
                if not same_position:
                    changes.append(
                        f"安装位置由「{old_item.get('安装位置')}」变为「{target_spec.get('安装位置')}」"
                    )
                if not same_direction:
                    changes.append(
                        f"指向由「{old_item.get('指向区域')}」变为「{target_spec.get('指向区域')}」"
                    )
                equivalence_basis = "；".join(changes)

        if current_state == "已按本版布设":
            status = "已按本版布设"
        elif current_state == "本版回传但与要求不符":
            status = "本版回传但与要求不符"
        elif old_latest is not None and equivalent:
            status = "旧版已装且规格一致（可沿认）"
        elif old_latest is not None:
            status = "旧版已装但本版规格变更"
        else:
            status = "未安装"

        new_slip = next(
            (s for s in self.slips()
             if str(s.get("版本号")) == target_no and str(s.get("安装区域")) == str(target_spec.get("安装区域"))
             and not str(s.get("status")).endswith("撤回")),
            None,
        )
        return {
            "牌体编号": code,
            "安装区域": target_spec.get("安装区域"),
            "关联开放点": target_spec.get("关联开放点"),
            "本版要求": {
                "安装位置": target_spec.get("安装位置"),
                "指向区域": target_spec.get("指向区域"),
            },
            "核验状态": status,
            "已按本版布设": status == "已按本版布设",
            "规格等价可沿认": equivalent and status == "旧版已装且规格一致（可沿认）",
            "等价依据": equivalence_basis,
            "本版回执": current_evidence,
            "旧版回执": old_evidence,
            "待办联": {"联编号": new_slip.get("联编号") if new_slip else "",
                      "状态": new_slip.get("status") if new_slip else "",
                      "安装区域": target_spec.get("安装区域"),
                      "版本号": target_no},
        }

    @staticmethod
    def _item_of(slip: dict[str, Any], code: str) -> dict[str, Any] | None:
        return next((i for i in slip.get("items", []) if str(i.get("牌体编号")) == code), None)

    @staticmethod
    def _evidence(receipt: dict[str, Any], slip: dict[str, Any], spec: dict[str, Any] | None, conforms: bool) -> dict[str, Any]:
        return {
            "回执编号": receipt.get("回执编号"),
            "联编号": slip.get("联编号"),
            "联状态": slip.get("status"),
            "版本号": receipt.get("版本号") or slip.get("版本号"),
            "版本编号": receipt.get("版本编号") or slip.get("版本编号"),
            "安装区域": receipt.get("安装区域") or slip.get("安装区域"),
            "回传时间": receipt.get("回传时间"),
            "批次号": receipt.get("批次号"),
            "安装人": receipt.get("安装人"),
            "凭据编号": receipt.get("凭据编号"),
            "实际安装位置": receipt.get("实际安装位置"),
            "实际指向区域": receipt.get("实际指向区域"),
            "联面位置": (spec or {}).get("安装位置"),
            "联面指向": (spec or {}).get("指向区域"),
            "符合要求": conforms,
            "补交": bool(receipt.get("补交")),
        }

    def final_verification(self, version_ref: Any = "latest", zone: str = "") -> dict[str, Any]:
        target = self._resolve_version(version_ref, self.versions())
        if target is None:
            raise RuleError(f"导视版本 {version_ref} 不存在")
        specs = target.get("specs", [])
        if zone:
            specs = [s for s in specs if str(s.get("安装区域", "")).strip() == str(zone).strip()]
        zone_names: list[str] = []
        for spec in target.get("specs", []):
            name = str(spec.get("安装区域") or "未分区")
            if name not in zone_names:
                zone_names.append(name)

        zones: list[dict[str, Any]] = []
        total_current = total_equivalent = total_changed = total_missing = 0
        for zone_name in zone_names:
            zone_specs = [s for s in specs if str(s.get("安装区域") or "未分区") == zone_name]
            if not zone_specs:
                continue
            signs = [self._assess_sign(s["牌体编号"], target) for s in zone_specs]
            current = sum(1 for s in signs if s["已按本版布设"])
            equivalent = sum(1 for s in signs if s["规格等价可沿认"])
            changed = sum(1 for s in signs if s["核验状态"] == "旧版已装但本版规格变更")
            mismatch = sum(1 for s in signs if s["核验状态"] == "本版回传但与要求不符")
            missing = sum(1 for s in signs if s["核验状态"] == "未安装")
            total_current += current
            total_equivalent += equivalent
            total_changed += changed + mismatch
            total_missing += missing
            zones.append({
                "安装区域": zone_name,
                "牌体总数": len(signs),
                "本版已装": current,
                "同规格可沿认": equivalent,
                "版本变更待改装": changed,
                "本版不符": mismatch,
                "未安装": missing,
                "本版完成率": round(current / len(signs), 4) if signs else 0,
                "严格核验可验收": current == len(signs),
                "牌体": signs,
            })

        sign_count = len(specs)
        return {
            "ok": True,
            "核验时间": now_text(),
            "版本编号": target.get("版本编号"),
            "版本号": target.get("版本号"),
            "版本名称": target.get("版本名称"),
            "关联布展终版": target.get("关联布展终版"),
            "范围区域": zone or "全部区域",
            "zones": zones,
            "summary": {
                "牌体总数": sign_count,
                "本版已按版布设": total_current,
                "同规格旧证可沿认": total_equivalent,
                "版本变更/不符待处理": total_changed,
                "未安装": total_missing,
                "严格全量完成": total_current == sign_count and sign_count > 0,
            },
            "结论说明": (
                "布展终版凭分区安装联回执核实各展区是否按本版布设："
                "只有目标版本安装联上的符合性回执计为「已按本版布设」；"
                "旧版纸联回执按实际下发版次回查，不重复计入本版安装量。"
            ),
        }

    def _gate_specs(self, target: dict[str, Any], gate: str) -> list[dict[str, Any]]:
        gate = str(gate or "").strip()
        specs = [s for s in target.get("specs", []) if str(s.get("关联开放点") or "").strip() == gate]
        if specs:
            return specs
        # 回退：按安装位置包含开放点名称匹配（如「北入口」出现在安装位置中）。
        specs = [s for s in target.get("specs", []) if gate and (gate in str(s.get("安装位置", "")) or str(s.get("安装位置", "")) in gate)]
        return specs

    def evaluate_open(self, gate: str, version_ref: Any = "latest", policy: str = POLICY_EQUIVALENCE) -> dict[str, Any]:
        gate = str(gate or "").strip()
        if not gate:
            raise RuleError("缺少开放点名称（如 北入口、西入口）")
        if policy not in (POLICY_EQUIVALENCE, POLICY_STRICT):
            policy = POLICY_EQUIVALENCE
        target = self._resolve_version(version_ref, self.versions())
        if target is None:
            raise RuleError(f"导视版本 {version_ref} 不存在")
        gate_specs = self._gate_specs(target, gate)
        if not gate_specs:
            known = "、".join(sorted({str(s.get("关联开放点")) for s in target.get("specs", []) if s.get("关联开放点")}))
            raise RuleError(f"版本 {target.get('版本号')} 没有服务开放点「{gate}」的牌体" + (f"（已知开放点：{known}）" if known else ""))

        items = [self._assess_sign(s["牌体编号"], target) for s in gate_specs]
        current_items = [it for it in items if it["已按本版布设"]]
        equivalence_items = [it for it in items if it["规格等价可沿认"]]
        blocked_items = [
            it for it in items
            if not it["已按本版布设"]
            and not (policy == POLICY_EQUIVALENCE and it["规格等价可沿认"] and it["旧版回执"])
        ]

        if policy == POLICY_STRICT:
            approved = not blocked_items
            if approved:
                decision = "可开放：开放点所需牌体均已用本版安装联确认"
                path = "current_version"
            else:
                decision = "暂不开放：严格策略下只认新版联本版确认"
                path = None
        else:
            approved = not blocked_items
            if approved and len(current_items) == len(items):
                decision = "可核准开放：所需牌体均已按本版回执布设"
                path = "current_version"
            elif approved:
                decision = "可核准开放：同牌体同位置同指向，沿经确认的旧联证据"
                path = "equivalence"
            else:
                decision = "暂不具备开放条件：存在按新版必须改装/补装的牌体"
                path = None

        blockers: list[dict[str, Any]] = []
        for it in blocked_items:
            code = it["牌体编号"]
            todo = it.get("待办联") or {}
            if it["核验状态"] == "旧版已装但本版规格变更":
                old = it["旧版回执"][-1] if it.get("旧版回执") else {}
                blockers.append({
                    "牌体编号": code,
                    "原因": f"{code} 旧纸联已按旧版安装，但新版位置/指向已变更：{it['等价依据']}",
                    "旧证": {"联编号": old.get("联编号"), "回执编号": old.get("回执编号"), "版本号": old.get("版本号")},
                    "要求": f"在新版安装联 {todo.get('联编号')}（{todo.get('版本号')}·{todo.get('安装区域')}）上按本版要求"
                            f"「{it['本版要求'].get('指向区域')}」重新施工并回传 S-2 级改装回执",
                })
            elif it["核验状态"] == "本版回传但与要求不符":
                ev = it.get("本版回执") or {}
                blockers.append({
                    "牌体编号": code,
                    "原因": f"{code} 已有本版回执 {ev.get('回执编号')}，但实装与本版要求不一致",
                    "旧证": None,
                    "要求": f"按本版要求「{it['本版要求'].get('安装位置')} / {it['本版要求'].get('指向区域')}」整改后重新回传",
                })
            elif it["核验状态"] == "未安装":
                blockers.append({
                    "牌体编号": code,
                    "原因": f"{code} 尚未安装，任何版本均无有效回执",
                    "旧证": None,
                    "要求": f"凭安装联 {todo.get('联编号')} 完成安装并回传凭据",
                })
            else:
                blockers.append({"牌体编号": code, "原因": it["核验状态"], "旧证": None, "要求": "补齐本版安装确认"})

        strict_redo = [
            {"牌体编号": it["牌体编号"],
             "新版联": it.get("待办联", {}).get("联编号"),
             "说明": "新旧版位置与指向完全相同，可用新版联补做本版确认后走严格开放"}
            for it in equivalence_items
        ]
        evidence = []
        for it in items:
            if it.get("本版回执"):
                evidence.append({"牌体编号": it["牌体编号"], "路径": "本版回执", **it["本版回执"]})
            for ev in it.get("旧版回执", []):
                evidence.append({"牌体编号": it["牌体编号"], "路径": "旧版回执", **ev})

        message = self._evaluation_message(gate, policy, path, items, blockers)
        result: dict[str, Any] = {
            "ok": True,
            "开放点": gate,
            "版本编号": target.get("版本编号"),
            "版本号": target.get("版本号"),
            "策略": policy,
            "策略说明": "equivalence=同牌体同位置同指向可沿认旧联证据；strict=仅认新版联本版回执",
            "approved": approved,
            "decision": decision,
            "核准路径": path,
            "message": message,
            "评估时间": now_text(),
            "牌体评估": items,
            "blockers": blockers,
            "证据链": evidence,
            "严格补确认建议": strict_redo,
            "可选处理": [
                "沿经确认的同一牌体证据核准（默认等价策略）",
                "要求导视岗用新版安装联对相关牌体补做本版确认后再开放（strict 策略）",
            ],
        }
        if policy == POLICY_EQUIVALENCE:
            # 一次评估同时给出严格策略结论，便于馆方二选一，也便于验收核对两条路径。
            result["strict_view"] = self.evaluate_open(gate, version_ref, POLICY_STRICT)
            result["equivalence_approved"] = approved
            result["strict_approved"] = result["strict_view"].get("approved")
        return result

    @staticmethod
    def _evaluation_message(gate: str, policy: str, path: str | None, items: list[dict[str, Any]], blockers: list[dict[str, Any]]) -> str:
        codes = "、".join(it["牌体编号"] for it in items)
        if path == "current_version":
            return f"开放点「{gate}」依赖牌体 {codes} 均有目标版本安装联上的符合性回执，可办理开放验收。"
        if path == "equivalence":
            eq = "、".join(it["牌体编号"] for it in items if it["规格等价可沿认"])
            return (
                f"开放点「{gate}」仅依赖 {codes}；其中 {eq} 新旧版安装位置与指向完全相同，"
                "可沿经确认的同一牌体旧联证据核准开放；馆方也可要求导视岗用新版联补做本版确认后再开放。"
            )
        if policy == POLICY_STRICT:
            return f"开放点「{gate}」在严格策略下缺少新版联本版确认，暂不开放；请导视岗补做本版回传。"
        return f"开放点「{gate}」存在未按新版布设的牌体，不能凭旧纸联开放；请按 blockers 完成新版改装回传后重新评估。"

    # ------------------------------------------------------------- 开放申请

    def create_application(self, payload: dict[str, Any]) -> dict[str, Any]:
        values = as_values(payload)
        gate = str(first_present(values, "开放点", "gate", "入口") or "").strip()
        if not gate:
            raise RuleError("提交开放申请缺少「开放点」（如 北入口、西入口）")
        version_ref = first_present(values, "版本号", "版本编号", "version") or "latest"
        policy = str(first_present(values, "策略", "policy") or POLICY_EQUIVALENCE).strip()
        evaluation = self.evaluate_open(gate, version_ref, policy)

        def mutate(rows: list[dict[str, Any]]) -> dict[str, Any]:
            app = {
                "id": next_id(rows),
                "status": "已核准" if evaluation["approved"] else "待补证",
                "pending": not evaluation["approved"],
                "abnormal": False,
                "申请编号": f"OPEN-{datetime.now().strftime('%Y%m%d')}-{next_id(rows):03d}",
                "开放点": gate,
                "版本号": evaluation["版本号"],
                "版本编号": evaluation["版本编号"],
                "策略": policy,
                "申请单位": str(first_present(values, "申请单位", "applicant_org") or "馆方开放办"),
                "申请人": str(first_present(values, "申请人", "applicant") or "馆方值班经理"),
                "申请时间": now_text(),
                "备注说明": str(first_present(values, "备注说明", "remark") or ""),
                "评估结论": evaluation,
                "裁定结论": "",
                "裁定人": "",
                "裁定时间": "",
            }
            rows.append(app)
            return app

        return self._mutate(OPEN_KEY, mutate)

    def rule_application(self, app_id: int, payload: dict[str, Any]) -> dict[str, Any]:
        values = as_values(payload)
        ruling = str(first_present(values, "裁定结论", "结论", "ruling", "decision") or "").strip()
        if ruling not in ("核准开放", "暂缓开放", "已核准", "已驳回"):
            raise RuleError("裁定结论须为「核准开放」或「暂缓开放」")
        normalized = "已核准开放" if ruling in ("核准开放", "已核准") else "暂缓开放"

        def mutate(rows: list[dict[str, Any]]) -> dict[str, Any]:
            app = store_find_by_id(rows, app_id)
            if app is None:
                raise RuleError(f"开放申请 {app_id} 不存在")
            app["裁定结论"] = normalized
            app["裁定人"] = str(first_present(values, "裁定人", "ruled_by") or "馆方验收负责人")
            app["裁定时间"] = now_text()
            app["status"] = "已核准" if normalized == "已核准开放" else "已驳回"
            app["pending"] = normalized != "已核准开放"
            app["备注说明"] = str(first_present(values, "备注说明", "remark") or app.get("备注说明", ""))
            return app

        return self._mutate(OPEN_KEY, mutate)

    # ------------------------------------------------------------- 总览/重置

    def summary(self) -> dict[str, Any]:
        versions = self.versions()
        slips = self.slips()
        receipts = [r for _, r in self._flatten_receipts()]
        latest = self._resolve_version("latest", versions)
        verification = self.final_verification(latest.get("版本号") if latest else "latest")
        return {
            "导视版本数": len(versions),
            "已发布版本数": sum(1 for v in versions if v.get("status") == "已发布"),
            "安装联总数": len(slips),
            "安装联状态分布": {status: sum(1 for s in slips if s.get("status") == status) for status in SLIP_STATUS_ORDER},
            "回执总数": len(receipts),
            "符合版本要求回执": sum(1 for r in receipts if r.get("符合版本要求")),
            "补交回执数": sum(1 for r in receipts if r.get("补交")),
            "开放申请数": len(self.applications()),
            "最新版本号": latest.get("版本号") if latest else "",
            "最新版核验": verification["summary"],
        }

    def reset_scenario(self) -> dict[str, Any]:
        seed = build_signage_seed()

        def replace(key: str) -> Callable[[list[dict[str, Any]]], list[dict[str, Any]]]:
            def mutate(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
                rows.clear()
                rows.extend(seed[key])
                return rows
            return mutate

        self._mutate(VERSION_KEY, replace(VERSION_KEY))
        self._mutate(SLIP_KEY, replace(SLIP_KEY))
        self._mutate(OPEN_KEY, replace(OPEN_KEY))
        return {"ok": True, "message": "导视安装联场景数据已重置为 S11 标准剧情", "summary": self.summary()}

    # ------------------------------------------------------------- 持久化工具

    def _mutate(self, key: str, mutator: Callable[[list[dict[str, Any]]], Any]) -> Any:
        with store.edit(key):
            rows = store.rows(key)
            return mutator(rows)


def store_find_by_id(rows: list[dict[str, Any]], entry_id: int) -> dict[str, Any] | None:
    return next((row for row in rows if int(row.get("id", 0) or 0) == int(entry_id)), None)


# 模块级单例，供路由与跨模块业务路由复用。
signage_install_service = SignageInstallService()
