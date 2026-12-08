#!/usr/bin/env python3
"""S11 导视安装联场景端到端验收脚本（仅用标准库，对着已启动的后端跑）。

用法：python3 -I verify_s11.py [base_url]
它会完整演练题目剧情：两版交接 → 分区隔离/唯一约束 → 半批失败后原联补交 →
北入口等价核准/严格路径 → 西入口旧证不放行 → V2 联补 S-2 改装 → 跨版回查。
"""
from __future__ import annotations

import json
import sys
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8012"

PASS = 0
FAIL = 0


def call(method: str, path: str, body: dict | None = None, expect_http: int = 200):
    if "?" in path:
        base_path, query = path.split("?", 1)
        path = base_path + "?" + urllib.parse.quote(query, safe="=&%")
    url = BASE + path
    data = None
    headers = {"Content-Type": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            status = resp.status
            raw = resp.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        status = exc.code
        raw = exc.read().decode("utf-8")
    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        payload = {"_raw": raw}
    if status != expect_http:
        check(f"HTTP {method} {path} 状态码 {status} == {expect_http}", False, f"body={raw[:300]}")
    return status, payload


def check(name: str, condition: bool, detail: str = "") -> None:
    global PASS, FAIL
    if condition:
        PASS += 1
        print(f"  PASS  {name}")
    else:
        FAIL += 1
        print(f"  FAIL  {name}  {detail}")


def section(title: str) -> None:
    print(f"\n=== {title} ===")


def main() -> int:
    section("0. 健康检查与路由顺序")
    _, health = call("GET", "/api/health")
    check("health ok", health.get("ok") is True, str(health))
    # 业务路由现在先于通用 /api/{module}/{id} 注册，单段 business 路径不应再被 int 路由截成 422。
    status, chf = call("GET", "/api/business/change-hold-final", expect_http=200)
    check("/api/business/change-hold-final 不再被动态路由拦截", status == 200 and "ok" in chf or "message" in chf, str(chf)[:200])

    section("1. 场景种子：V1 旧纸联 / V2 终版 + S-1/S-2/S-3/S-4")
    _, vers = call("GET", "/api/signage-install/versions")
    vmap = {v["版本号"]: v for v in vers["items"]}
    check("存在 V1/V2 两个导视版本", set(vmap) >= {"V1", "V2"}, str(list(vmap)))
    v2_specs = {s["牌体编号"]: s for s in vmap["V2"]["specs"]}
    v1_specs = {s["牌体编号"]: s for s in vmap["V1"]["specs"]}
    check("S-1 新版位置与指向和旧版完全相同",
          v1_specs["S-1"]["安装位置"] == v2_specs["S-1"]["安装位置"]
          and v1_specs["S-1"]["指向区域"] == v2_specs["S-1"]["指向区域"],
          f"{v1_specs['S-1']} vs {v2_specs['S-1']}")
    check("S-2 新版改变了指向",
          v1_specs["S-2"]["指向区域"] != v2_specs["S-2"]["指向区域"],
          f"{v1_specs['S-2']['指向区域']} -> {v2_specs['S-2']['指向区域']}")
    check("S-3 在两版牌目中且无回执（尚未安装）", "S-3" in v2_specs)

    _, slips_page = call("GET", "/api/signage-install/slips")
    smap = {s["联编号"]: s for s in slips_page["items"]}
    old_north = smap["AZL-V1-BEI-001"]
    new_north = smap["AZL-V2-BEI-001"]
    check("旧北馆纸联已有 S-1/S-2 两条回执且各一条",
          sorted(r["牌体编号"] for r in old_north["receipts"]) == ["S-1", "S-2"]
          and len(old_north["receipts"]) == 2,
          str([(r["牌体编号"], r["回执编号"]) for r in old_north["receipts"]]))
    check("旧联 S-2 回执标记为补交且关联原联",
          any(r["牌体编号"] == "S-2" and r.get("补交") and r["联编号"] == "AZL-V1-BEI-001"
              for r in old_north["receipts"]))
    check("新北馆 V2 联已下发/领用且尚无回执", new_north["receipts"] == [] and new_north["status"] in ("已下发", "已领用"))

    section("2. 分区隔离：北馆联不能回报南馆牌体")
    _, cross = call("POST", "/api/signage-install/slips/1/receipts",
                    {"牌体编号": "S-4", "实际指向区域": "向北进入南馆展厅"})
    check("北馆旧联回报南馆 S-4 被拒", cross.get("ok") is False and "南馆" in cross.get("message", ""), str(cross)[:200])
    _, cross_biz = call("POST", "/api/business/signage-receipt-return",
                         {"联编号": "AZL-V2-BEI-001", "牌体编号": "S-4"})
    check("business 别名同样执行跨区拦截", cross_biz.get("ok") is False and "南馆" in cross_biz.get("message", ""), str(cross_biz)[:200])

    section("3. 同联同牌唯一：已装两块不能重复计入")
    _, dup1 = call("POST", "/api/signage-install/slips/1/receipts", {"牌体编号": "S-1"})
    check("旧北馆联重复回传 S-1 被拒", dup1.get("ok") is False and "重复" in dup1.get("message", ""), str(dup1)[:200])
    _, dup2 = call("POST", "/api/signage-install/receipts",
                   {"联编号": "AZL-V1-BEI-001", "牌体编号": "S-2"})
    check("按联编号补交入口重复回传 S-2 被拒", dup2.get("ok") is False and "重复" in dup2.get("message", ""), str(dup2)[:200])
    _, receipts_all = call("GET", "/api/signage-install/receipts?牌体编号=S-1&版本号=V1")
    check("S-1 的 V1 回执仍只有种子一条（无重复入账）", receipts_all["total"] == 1, str(receipts_all["total"]))

    section("4. 半批失败 → 重新打开系统补交，回执关联原下发联（自建测试版演练）")
    _, ver = call("POST", "/api/signage-install/versions", {
        "版本编号": "SIGN-VER-TEST", "版本号": "T1", "版本名称": "验收演练版",
        "specs": [
            {"牌体编号": "T-1", "安装区域": "测试区", "安装位置": "测试东门", "指向区域": "向东", "关联开放点": "测试东门"},
            {"牌体编号": "T-2", "安装区域": "测试区", "安装位置": "测试西门", "指向区域": "向西", "关联开放点": "测试西门"},
            {"牌体编号": "T-3", "安装区域": "测试区", "安装位置": "测试中门", "指向区域": "向南", "关联开放点": "测试中门"},
        ]})
    check("登记测试版本成功", ver.get("ok") is True, str(ver)[:200])
    tid = ver["entry"]["id"]
    _, pub = call("POST", f"/api/signage-install/versions/{tid}/publish", {})
    check("发布测试版本", pub.get("ok") is True, str(pub)[:200])
    _, issue = call("POST", "/api/signage-install/slips",
                    {"版本号": "T1", "安装区域": "测试区", "领用班组": "演练班组", "领用人": "演练员"})
    check("按 T1+测试区发联成功", issue.get("ok") is True, str(issue)[:200])
    test_slip_id = issue["entry"]["id"]
    _, batch = call("POST", f"/api/signage-install/slips/{test_slip_id}/receipts/batch", {
        "批次号": "BATCH-FIRST-HALF-FAIL",
        "receipts": [
            {"牌体编号": "T-1", "实际安装位置": "测试东门", "实际指向区域": "向东", "安装人": "演练员"},
            {"牌体编号": "T-9", "实际安装位置": "不存在", "实际指向区域": "?", "安装人": "演练员"},
        ]})
    check("半批回传：成功 1 失败 1 且 partial", batch.get("success") == 1 and batch.get("failed") == 1 and batch.get("partial") is True,
          str(batch)[:400])
    check("失败条目给出原因", batch["results"][1]["ok"] is False and "T-9" in batch["results"][1]["message"])
    _, supp = call("POST", "/api/signage-install/receipts", {
        "联编号": issue["entry"]["联编号"], "牌体编号": "T-2",
        "实际安装位置": "测试西门", "实际指向区域": "向西", "安装人": "演练员",
        "批次号": "BATCH-SUPPLEMENT", "补交": True})
    check("失败后补交 T-2 成功且关联原联", supp.get("ok") is True and supp["receipt"]["联编号"] == issue["entry"]["联编号"], str(supp)[:200])
    _, dup_t = call("POST", f"/api/signage-install/slips/{test_slip_id}/receipts", {"牌体编号": "T-1"})
    check("补交后同联 T-1 重复计入仍被拒", dup_t.get("ok") is False and "重复" in dup_t["message"], str(dup_t)[:200])
    _, detail = call("GET", f"/api/signage-install/slips/{test_slip_id}")
    check("演练联最终 T-1/T-2 各一条、状态部分回传（T-3 缺）",
          sorted(r["牌体编号"] for r in detail["receipts"]) == ["T-1", "T-2"] and detail["status"] == "部分回传",
          detail.get("status"))

    section("5. 布展终版分区核验（V2）：旧回执不计本版安装")
    _, fv = call("GET", "/api/signage-install/final-verification?版本号=V2")
    check("终版核验返回 ok", fv.get("ok") is True, str(fv)[:200])
    summary = fv["summary"]
    check("V2 本版已按版布设初始为 0（旧纸联两块不能当新版安装）", summary["本版已按版布设"] == 0, str(summary))
    bei = next(z for z in fv["zones"] if z["安装区域"] == "北馆")
    assess = {s["牌体编号"]: s for s in bei["牌体"]}
    check("S-1 判定为旧版已装且规格一致（可沿认）", assess["S-1"]["核验状态"].startswith("旧版已装且规格一致"), assess["S-1"]["核验状态"])
    check("S-2 判定为旧版已装但本版规格变更", assess["S-2"]["核验状态"] == "旧版已装但本版规格变更", assess["S-2"]["核验状态"])
    check("S-3 判定未安装", assess["S-3"]["核验状态"] == "未安装", assess["S-3"]["核验状态"])
    check("北馆严格核验不可验收", bei["严格核验可验收"] is False)
    _, fv_zone = call("GET", "/api/business/signage-final-verification?版本号=V2&安装区域=北馆")
    check("business 别名分区核验一致", fv_zone.get("ok") and len(fv_zone["zones"]) == 1 and fv_zone["zones"][0]["安装区域"] == "北馆")

    section("6. 北入口开放申请：等价沿认 S-1 证据")
    _, north_eq = call("GET", "/api/signage-install/open-evaluation?开放点=北入口&版本号=V2&策略=equivalence")
    check("北入口等价评估 approved", north_eq.get("approved") is True, str(north_eq)[:300])
    check("北入口核准路径为 equivalence", north_eq.get("核准路径") == "equivalence", north_eq.get("核准路径"))
    check("结论提到沿经确认的同一牌体证据", "同一牌体" in north_eq.get("message", "") or "沿" in north_eq.get("decision", ""), north_eq.get("message"))
    s1_item = next(i for i in north_eq["牌体评估"] if i["牌体编号"] == "S-1")
    check("S-1 证据链含旧联回执 HZ-V1-BEI-S1-01",
          any(e.get("回执编号") == "HZ-V1-BEI-S1-01" for e in north_eq["证据链"]), str(north_eq["证据链"])[:400])
    check("等价策略给出新版联补确认建议", any(x["牌体编号"] == "S-1" and x["新版联"] == "AZL-V2-BEI-001" for x in north_eq["严格补确认建议"]))

    _, north_strict = call("GET", "/api/business/signage-open-evaluation?开放点=北入口&版本号=V2&策略=strict")
    check("北入口严格策略初始不放行（要求新版联补做本版确认）", north_strict.get("approved") is False, str(north_strict)[:300])
    check("严格评估 blockers 指向 S-1 补确认", any(b["牌体编号"] == "S-1" for b in north_strict["blockers"]), str(north_strict["blockers"])[:300])

    section("7. 西入口开放：S-2 指向变更，旧纸联不能开放")
    _, west = call("GET", "/api/signage-install/open-evaluation?开放点=西入口&版本号=V2")
    check("西入口初始评估不通过", west.get("approved") is False, str(west)[:300])
    check("blocker 明确 S-2 新旧指向变更",
          any(b["牌体编号"] == "S-2" and "指向" in b["原因"] and "西行" in str(b) for b in west["blockers"]),
          str(west["blockers"])[:500])
    check("blocker 指明用 V2 北馆联 AZL-V2-BEI-001 改装回传",
          any("AZL-V2-BEI-001" in b.get("要求", "") for b in west["blockers"]), str(west["blockers"])[:500])
    check("旧证被点名但不足以开放", any(b["牌体编号"] == "S-2" and b.get("旧证", {}).get("联编号") == "AZL-V1-BEI-001" for b in west["blockers"]))

    section("8. 用新版联为确实更换的 S-2 报完工 → 西入口放行")
    _, s2_done = call("POST", "/api/signage-install/slips/3/receipts", {
        "牌体编号": "S-2",
        "实际安装位置": "西入口",
        "实际指向区域": "西行，通往西展区新动线",
        "安装人": "周建国",
        "凭据编号": "PZ-S2-V2-20261208-03",
        "备注": "按 V2 新指向改装完成",
    })
    check("V2 北馆联 S-2 改装回执入账且符合新版要求",
          s2_done.get("ok") is True and s2_done["receipt"]["符合版本要求"] is True, str(s2_done)[:300])
    _, west2 = call("GET", "/api/signage-install/open-evaluation?开放点=西入口&版本号=V2&策略=equivalence")
    check("S-2 新版改好后西入口评估通过（本版路径）", west2.get("approved") is True and west2.get("核准路径") == "current_version",
          f"{west2.get('approved')} {west2.get('核准路径')}")
    check("西入口通过依据是 V2 本版回执而非旧纸联",
          any(e.get("牌体编号") == "S-2" and e.get("路径") == "本版回执" and e.get("联编号") == "AZL-V2-BEI-001" for e in west2["证据链"]))
    _, s2_dup = call("POST", "/api/signage-install/slips/3/receipts", {"牌体编号": "S-2"})
    check("V2 联 S-2 重复完工被拒", s2_dup.get("ok") is False and "重复" in s2_dup.get("message", ""))

    section("9. 导视岗用新版联补做 S-1 本版确认 → 北入口严格放行")
    _, s1_v2 = call("POST", "/api/business/signage-receipt-return", {
        "联编号": "AZL-V2-BEI-001", "牌体编号": "S-1",
        "实际安装位置": "北入口", "实际指向区域": "向北直行，进入北馆展厅",
        "安装人": "周建国", "凭据编号": "PZ-S1-V2-20261208-04"})
    check("经 business 别名补交 V2 S-1 本版确认成功", s1_v2.get("ok") is True, str(s1_v2)[:200])
    _, north_strict2 = call("GET", "/api/signage-install/open-evaluation?开放点=北入口&版本号=V2&策略=strict")
    check("北入口严格策略在 V2 S-1 回执后放行", north_strict2.get("approved") is True and north_strict2.get("核准路径") == "current_version",
          str(north_strict2.get("decision")))

    section("10. 开放申请留痕与裁定")
    _, app_n = call("POST", "/api/signage-install/open-applications",
                    {"开放点": "北入口", "版本号": "V2", "策略": "equivalence", "申请人": "馆方值班经理"})
    check("北入口开放申请受理且评估已核准", app_n.get("ok") and app_n["application"]["status"] == "已核准", str(app_n)[:200])
    _, app_w = call("POST", "/api/signage-install/open-applications",
                    {"开放点": "西入口", "版本号": "V2", "策略": "strict", "申请人": "馆方值班经理"})
    # 此时 S-2 已有 V2 回执；strict 下西入口也应通过。
    check("西入口 strict 申请受理并已核准", app_w.get("ok") and app_w["application"]["status"] == "已核准", str(app_w)[:200])
    app_id = app_n["application"]["id"]
    _, ruled = call("POST", f"/api/signage-install/open-applications/{app_id}/ruling",
                    {"裁定结论": "核准开放", "裁定人": "馆方验收负责人"})
    check("馆方裁定核准开放留痕", ruled.get("ok") and ruled["entry"]["裁定结论"] == "已核准开放", str(ruled)[:200])
    _, apps = call("GET", "/api/signage-install/open-applications")
    check("开放申请台账至少 2 条", apps["total"] >= 2, str(apps["total"]))

    section("11. 跨版回执可回查：原两块牌回执按实际下发版次保留")
    _, trace1 = call("GET", "/api/signage-install/trace?牌体编号=S-1")
    counts1 = trace1["回执按版次计数"]
    check("S-1 追溯同时含 V1 旧联回执与 V2 新联回执", counts1.get("V1") == 1 and counts1.get("V2") == 1, str(counts1))
    v1_receipts_s1 = [r for r in trace1["回执"] if r.get("版本号") == "V1"]
    check("S-1 的 V1 回执仍是原 HZ-V1-BEI-S1-01 / AZL-V1-BEI-001",
          len(v1_receipts_s1) == 1 and v1_receipts_s1[0]["回执编号"] == "HZ-V1-BEI-S1-01"
          and v1_receipts_s1[0]["联编号"] == "AZL-V1-BEI-001")
    _, trace2 = call("GET", "/api/business/signage-trace?牌体编号=S-2")
    counts2 = trace2["回执按版次计数"]
    check("S-2 追溯 V1=1（旧纸联）V2=1（新版改装）", counts2.get("V1") == 1 and counts2.get("V2") == 1, str(counts2))
    _, rv1 = call("GET", "/api/signage-install/receipts?版本号=V1")
    v1_codes = sorted(r["回执编号"] for r in rv1["items"])
    check("按 V1 版次回查仍能拿到原两块牌（及 S-4）回执",
          "HZ-V1-BEI-S1-01" in v1_codes and "HZ-V1-BEI-S2-01" in v1_codes and "HZ-V1-NAN-S4-01" in v1_codes,
          str(v1_codes))

    section("12. 通用资源接口别名与标准动作")
    _, generic = call("GET", "/api/signage-slip?size=50")
    check("通用 /api/signage-slip 别名返回安装联分页", "items" in generic and generic["total"] >= 4, str(generic)[:200])
    _, generic_create = call("POST", "/api/signage_slip", {"values": {
        "版本号": "V2", "安装区域": "南馆", "领用班组": "导视安装二班", "领用人": "李海"}})
    check("通用 POST /api/signage_slip 走完整发联并自动带 S-4 明细",
          generic_create.get("ok") is True and len(generic_create["entry"]["items"]) == 1
          and generic_create["entry"]["items"][0]["牌体编号"] == "S-4", str(generic_create)[:300])
    new_id = generic_create["entry"]["id"]
    _, action = call("POST", f"/api/signage-slip/{new_id}/actions", {"action": "领用安装联"})
    check("通用动作「领用安装联」流转状态", action.get("ok") is True and action["entry"]["status"] == "已领用", str(action)[:200])
    _, bad_action = call("POST", f"/api/signage-slip/{new_id}/actions", {"action": "不存在的动作"})
    check("非法动作被拒", bad_action.get("ok") is False)

    section("13. 总览与重置")
    _, summary = call("GET", "/api/signage-install/summary")
    check("summary 含安装联/回执/核验统计", summary["安装联总数"] >= 5 and summary["回执总数"] >= 6, str({k: summary[k] for k in ('安装联总数','回执总数')}))
    _, reset = call("POST", "/api/signage-install/reset", {})
    check("场景重置恢复标准剧情", reset.get("ok") is True, str(reset)[:200])
    _, after = call("GET", "/api/signage-install/slips")
    check("重置后回到 4 张种子联且 V2 北馆无回执",
          after["total"] == 4 and all(s["联编号"] != "AZL-V2-BEI-001" or len(s["receipts"]) == 0 for s in after["items"]))

    print(f"\n==== 结果：{PASS} 通过，{FAIL} 失败 ====")
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
