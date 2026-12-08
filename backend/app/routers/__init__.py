"""业务路由汇总：专用导视安装联路由优先注册，避免被 /api/{module}/{entry_id} 动态路由抢先匹配；
其余模块共用一套资源路由，由领域服务完成分派。"""
from __future__ import annotations

from app.routers import business, resource, signage_install

# 顺序即 FastAPI 路由匹配顺序：专用路由 → 跨模块业务路由 → 通用资源路由。
ROUTERS = [signage_install, business, resource]
