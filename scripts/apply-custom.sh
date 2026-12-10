#!/bin/bash
# 上游同步后重新应用所有定制改动（幂等，可重复执行）。
# 由 .github/workflows/sync-upstream.yml 和本地手动同步时调用。
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_ROOT"

FORK_OWNER="1505843894"
HBB_FORK="https://github.com/${FORK_OWNER}/hbb_common"
SERVER="47.110.247.72"
PUBKEY="6kuE5atwuZ7RvXZWtvCJU9mRtmAghPveLGVk9B3x9f0="

echo "==> [1/4] 指向自维护的 hbb_common（内置中转地址与公钥）"
git config --file .gitmodules submodule.libs/hbb_common.url "$HBB_FORK"
git submodule sync --recursive >/dev/null
rm -rf libs/hbb_common
git clone --quiet --depth=1 "$HBB_FORK" libs/hbb_common
# 兜底校验：fork 里必须已经写死我们的地址和公钥
grep -q "$SERVER" libs/hbb_common/src/config.rs || {
  echo "!! hbb_common fork 未包含 $SERVER，终止"; exit 1; }
grep -q "$PUBKEY" libs/hbb_common/src/config.rs || {
  echo "!! hbb_common fork 未包含公钥，终止"; exit 1; }

echo "==> [2/4] 禁用官方版本检查（防止升级后丢失内置节点）"
python3 - <<'PY'
import re, pathlib
p = pathlib.Path("src/common.rs")
s = p.read_text(encoding="utf-8")
if "自建中继版：禁用官方版本检查" not in s:
    old = '#[tokio::main(flavor = "current_thread")]\npub async fn do_check_software_update() -> hbb_common::ResultType<()> {\n'
    new = ('/// 自建中继版：禁用官方版本检查。\n'
           '/// 否则客户端会提示升级到官方发行版，升级后内置中继节点即丢失。\n'
           '#[allow(unreachable_code)]\n'
           '#[tokio::main(flavor = "current_thread")]\n'
           'pub async fn do_check_software_update() -> hbb_common::ResultType<()> {\n'
           '    clear_software_update_url();\n'
           '    return Ok(());\n')
    if old not in s:
        raise SystemExit("!! 未找到 do_check_software_update 插入点，上游结构可能变化")
    p.write_text(s.replace(old, new, 1), encoding="utf-8")
    print("   patched do_check_software_update")
else:
    print("   already patched")
PY

echo "==> [3/4] 重新生成精简构建流水线（仅 Windows x64 + Android）"
python3 scripts/gen_custom_workflow.py "$REPO_ROOT"

echo "==> [4/4] 完成，改动如下"
git add -A
git status --short | head -20
