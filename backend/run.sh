#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  python3 -m venv .venv
fi

# 仓库快照自带的 .venv 通常已装好全部依赖（FastAPI/uvicorn 等），但可能不含 pip。
# 能直接导入运行依赖时跳过安装；否则再用可用的 pip 补装 requirements。
if .venv/bin/python -c "import fastapi, uvicorn, pydantic" >/dev/null 2>&1; then
  echo "[run.sh] 虚拟环境依赖已就绪，直接启动后端"
elif [ -x .venv/bin/pip ]; then
  .venv/bin/pip install -q -r requirements.txt
elif .venv/bin/python -m pip --version >/dev/null 2>&1; then
  .venv/bin/python -m pip install -q -r requirements.txt
else
  echo "[run.sh] .venv 缺少 pip 且运行依赖未就绪，请先安装 backend/requirements.txt" >&2
  exit 1
fi

exec .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
