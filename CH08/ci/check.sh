#!/usr/bin/env bash
# ci/check.sh：合并前的最小检查，任何一步失败即整体失败
set -euo pipefail
base=${BASE_REF:-origin/main}

# 第1步 依赖：按哈希锁定安装，并检查已知漏洞
pip install --require-hashes -r requirements.lock
pip-audit -r requirements.lock

# 第2步 静态检查与单元测试
ruff check hezhong_ops tests
pytest -q

# 第3步 变更中不得删除测试文件
# --relative使路径相对本章目录（配套仓库里各章是子目录）
deleted=$(git diff --relative --diff-filter=D --name-only "$base"...HEAD | grep '^tests/' || true)
if [ -n "$deleted" ]; then
  echo "错误：变更删除了测试文件" >&2
  exit 1
fi

# 第4步 开发集运行（在评估环境内执行，报告只含汇总、样本编号与失败类别）
python -m hezhong_ops.evals.runner --split dev \
  --must-pass hezhong_ops/evals/must_pass.txt --out out/dev_report.json

# 第5步 输出变更文件清单，供受保护路径的审查使用
mkdir -p out
git diff --relative --name-only "$base"...HEAD > out/changed_files.txt
