# 展会布展调度台

展会策划师编排展厅布局，协调展商入驻、物料进场和撤展时序，各环节签收后按统一布展计划执行。

界面使用 Vue 3 + Vite + TypeScript，服务使用 FastAPI（Python）。
两边各自独立启动，前端 dev server 已关掉自动打开页面，启动后按终端打印的地址手工打开。

## 目录结构

```text
.
├── frontend/                 Vue 3 + Vite + TypeScript 前端
│   ├── src/views/WorkbenchView.vue|tsx  全部模块共享工作台
│   ├── src/data/modules.ts              18个业务模块配置
│   ├── src/api/              统一请求封装
│   └── vite.config.ts        dev server 配置（open: false）
├── backend/                  FastAPI（Python） 后端
│   ├── app/routers/resource.py  通用查询/导出/登记/动作接口
│   ├── app/services/<key>.py    每个模块独立领域逻辑
│   ├── app/services/base.py     共享服务骨架
│   └── app/store.py          内存数据仓库与示例数据
├── .gitignore
└── docker-compose.yml
```

## 启动

### 后端

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./run.sh
```

健康检查：`curl http://127.0.0.1:8000/api/health`

### 前端

```bash
cd frontend
npm ci
npm run dev
```

前端默认监听 `http://127.0.0.1:5173/`，dev server 不会自动打开浏览器，
需要自己访问。`/api` 由 vite 代理到后端 `http://127.0.0.1:8000`。

## 业务模块

| 模块 | 目录 | 业务对象 | 主要字段 |
| --- | --- | --- | --- |
| 展会登记 | `expo` | 展会 | 展会名称、场馆地址、开展日期 |
| 展厅划分 | `hall` | 展厅 | 展厅编号、面积平米、展位数量 |
| 展位分配 | `booth` | 展位 | 展位编号、展商名称、展品类别 |
| 物料清单 | `material` | 物料 | 物料名称、规格型号、所需数量 |
| 物流排期 | `transport` | 物流单 | 承运公司、到达时间、卸货区域 |
| 搭建团队 | `contractor` | 搭建方 | 团队名称、资质编号、负责区域 |
| 电力配置 | `electric` | 电力配置 | 配电箱编号、额定功率、接入展位 |
| 网络布线 | `network` | 网络节点 | 节点编号、带宽兆、覆盖展位 |
| 导视系统 | `signage` | 导视牌 | 牌体编号、指向区域、安装位置 |
| 导视安装联 | `signage-slip` | 安装联 / 安装回执 | 联编号、导视版本、安装区域、牌体明细、实际安装与凭据 |
| 安保排班 | `security` | 安保班次 | 班次时间、巡逻区域、安保人数 |
| 保洁安排 | `clean` | 保洁任务 | 执行时段、责任区域、清洁标准 |
| 进场时序 | `movein` | 进场计划 | 进场日期、展位编号、进场时段 |
| 撤展安排 | `moveout` | 撤展计划 | 撤展日期、展位编号、撤展时段 |
| 签到手环 | `checkin` | 签到记录 | 人员姓名、所属单位、签到时间 |
| 变更通知 | `change` | 变更单 | 变更事项、影响展位、生效时间 |
| 进度看板 | `progress` | 进度节点 | 节点名称、计划完成、实际状态 |
| 验收记录 | `inspect` | 验收单 | 验收项目、验收标准、验收结果 |
| 策展交接 | `handover` | 交接单 | 交出人员、接班策划、遗留事项 |
| 布展终版 | `final` | 布展终版 | 采用方案、电力版本、导视版本 |
| 布展日报 | `report` | 日报 | 日报日期、完成事项、待办事项 |

## 导视安装联（S11）

在「导视系统」在册清单之外，新增按**导视版本 + 安装区域**下发的分区安装联，
班组凭联施工并回传安装凭据；布展终版凭联核验本版布设，再决定入口能否开放。

- 前端入口：左侧导航「导视安装联」（`/signage-install`，`/signage-slip` 同页），
  导视系统页也有跳转横幅。页面覆盖发联、领用、单条/批量回传（含半批失败后补交）、
  联详情、版本牌目、终版分区核验、入口开放评估与申请裁定、跨版回执追溯。
- 后端领域服务：`app/services/signage_install.py`（集合 `signage-version` /
  `signage-slip` / `signage-open`，种子剧情见 `app/signage_scenario.py`）。
  通用资源路由同时以 `signage-slip`、`signage_slip`、`signage-install`、
  `signage_install`、`signage-slips` 为模块 key 分派到同一服务。
- 专用接口（`/api/signage-install`，业务错误仍返回 `{ok:false,message}`）：
  - `GET/POST /versions`、`POST /versions/{id}/publish`：导视版本与分区牌目；
  - `GET/POST /slips`：按版本 + 区域发联（明细快照自动取自版本牌目）；
  - `GET /slips/{id}`、`POST /slips/{id}/claim`：联详情与领用；
  - `POST /slips/{id}/receipts`、`POST /slips/{id}/receipts/batch`、
    `POST /receipts`（按联编号补交）：现场回传；
  - `GET /receipts`、`GET /trace?牌体编号=S-1`：回执台账与跨版追溯；
  - `GET /final-verification?版本号=V2`：布展终版分区核验；
  - `GET /open-evaluation?开放点=北入口&策略=equivalence|strict`：开放评估
    （equivalence 允许同牌体同位置同指向的旧联证据沿认，响应同时附 `strict_view`）；
  - `POST/GET /open-applications`、`POST /open-applications/{id}/ruling`：开放申请与馆方裁定；
  - `POST /reset`：恢复 S11 标准剧情种子。
- 同套能力在 `/api/business/signage-*` 下另有别名（如 `signage-slip-issue`、
  `signage-receipt-return`、`signage-receipt-batch`、`signage-final-verification`、
  `signage-open-evaluation`）。
- 核心不变量：① 回执必须属于本联明细牌体，北馆联不能回报南馆牌体；
  ② 同张牌在同一张联（同一次下发）中只有一条有效安装记录，重复回传被拒；
  ③ 旧版回执只证明按旧版安装，不计入目标版本安装量；位置与指向完全相同才可沿认，
  指向/位置变更的牌（如 S-2）必须用新版联回传符合性回执后才能开放；
  ④ 补交回执始终关联原下发联，原回执按实际下发版次永久可回查。
- 标准剧情种子：V1 旧纸联 `AZL-V1-BEI-001` 已有 S-1（首批成功）、S-2（半批失败后补交）
  两条回执，S-3 未装；V2 终版联 `AZL-V2-BEI-001` 已领用、暂无回执；
  S-1 两版规格逐字一致，S-2 指向由「东行，通往北馆主通道」改为「西行，通往西展区新动线」。
  仓库自带脚本 `scripts/verify_s11.py` 可对运行中的服务完整演练上述剧情（61 项断言）。

## 约定

- 全部模块共享`frontend/src/views/WorkbenchView.vue|tsx`和一套资源路由。
- 各模块的校验和状态流转位于对应的服务文件中。
- 列表接口统一返回 `{ items, total, page, size }`，动作接口统一返回 `{ ok, message }`。
- 状态流转只允许在 `app/services` 里改，路由层不做业务判断。
