#!/usr/bin/env python3
"""
从上游 rustdesk/.github/workflows/flutter-build.yml 重新生成精简版
.github/workflows/custom-build.yml（只构建 Windows x64 便携 exe + Android arm64/armv7 APK）。

上游更新后重跑本脚本即可，不修改上游任何文件。
用法: python3 gen_custom_workflow.py /path/to/rustdesk-fork
"""
import re
import sys
import pathlib

REPO = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "/root/rustdesk-fork")
SRC = REPO / ".github/workflows/flutter-build.yml"
OUT = REPO / ".github/workflows/custom-build.yml"

lines = SRC.read_text(encoding="utf-8").splitlines(keepends=True)


def find_job(name):
    """返回 job 段的行区间 [start, end)"""
    pat = re.compile(rf"^  {re.escape(name)}:\s*$")
    start = None
    for i, ln in enumerate(lines):
        if pat.match(ln):
            start = i
            break
    if start is None:
        raise SystemExit(f"job not found: {name}")
    end = len(lines)
    for j in range(start + 1, len(lines)):
        if re.match(r"^  [A-Za-z0-9_.-]+:\s*$", lines[j]):
            end = j
            break
    return start, end


def seg(name):
    s, e = find_job(name)
    return "".join(lines[s:e])


# env 块：从 "env:" 到 "jobs:"
env_start = next(i for i, ln in enumerate(lines) if ln.rstrip() == "env:")
jobs_start = next(i for i, ln in enumerate(lines) if ln.rstrip() == "jobs:")
env_block = "".join(lines[env_start:jobs_start])

win = seg("build-for-windows-flutter")
and_ = seg("build-rustdesk-android")

# ---------- Windows job 调整 ----------
# 只保留 x86_64 matrix 条目（删掉 windows-11-arm 块）
win = re.sub(
    r"\n\s*-\s*\{\n\s*target: aarch64-pc-windows-msvc,.*?\n\s*\},?",
    "\n",
    win,
    flags=re.S,
)
# 生成便携安装包（去掉 --skip-portable-pack）
win = win.replace("--flutter --skip-portable-pack --hwcodec", "--flutter --hwcodec")
# 缓存与 artifact 解耦
win = win.replace("if: ${{ !inputs.upload-artifact }}", "if: ${{ true }}")
win = win.replace("doNotCache: ${{ inputs.upload-artifact }}", "doNotCache: false")

# 删掉 GitHub Release 发布步骤（fork 上不需要 tag/release，且 dispatch 时会失败）
win = re.sub(
    r"\n      - name: Publish Release\n.*?(?=\n      - name:|\n  #|\Z)",
    "\n",
    win,
    flags=re.S,
)
# 去掉从下一个 job 前面粘连过来的游离注释行
win = re.sub(r"\n  # .*?(?=\n      - name: Collect portable installer)", "\n", win, flags=re.S)
# 追加便携 exe 收集步骤
win += """      - name: Collect portable installer
        shell: bash
        run: |
          ls -la ./SignOutput/ || true
          # 上游把所有产物 mv 到 ./SignOutput/rustdesk-<ver>-<arch>.exe；sciter 变体带 -sciter 后缀，排除
          SRC_EXE=$(ls ./SignOutput/rustdesk-*.exe 2>/dev/null | grep -v -- '-sciter' | head -1)
          if [ -z "$SRC_EXE" ]; then
            SRC_EXE=$(ls ./target/release/rustdesk-portable-packer.exe ./target/release/rustdesk.exe 2>/dev/null | head -1)
          fi
          if [ -z "$SRC_EXE" ]; then
            echo "windows exe not found, listing candidates:"
            find . -maxdepth 4 -name "*.exe" -not -path "./packer-template/*" 2>/dev/null | head -30
            exit 1
          fi
          echo "using: $SRC_EXE"
          cp "$SRC_EXE" "rustdesk-custom-windows-x86_64.exe"
          ls -l rustdesk-custom-windows-x86_64.exe

      - name: Upload portable exe
        uses: actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a # v7.0.1
        with:
          name: rustdesk-custom-windows-x86_64
          path: rustdesk-custom-windows-x86_64.exe
          if-no-files-found: error

"""

# ---------- Android job 调整 ----------
and_ = re.sub(
    r"\n\s*-\s*\{\n\s*arch: x86_64,.*?\n\s*\},?",
    "\n",
    and_,
    flags=re.S,
)
and_ = and_.replace("if: ${{ !inputs.upload-artifact }}", "if: ${{ true }}")
and_ = and_.replace("doNotCache: ${{ inputs.upload-artifact }}", "doNotCache: false")

# 删掉两个 GitHub Release 发布步骤（fork 上不需要 tag/release），换成 upload-artifact
release_pat = re.compile(
    r"\n      - name: Publish (?:signed|unsigned) apk package.*?(?=\n      - name:|\Z)",
    re.S,
)
and_ = release_pat.sub("\n", and_)
and_ = and_.rstrip("\n") + """

      - name: Upload signed APK
        if: env.ANDROID_SIGNING_KEY != null
        uses: actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a # v7.0.1
        with:
          name: rustdesk-custom-android-${{ matrix.job.arch }}
          path: ${{ steps.sign-rustdesk.outputs.signedReleaseFile }}
          if-no-files-found: error
"""

# ---------- TempTopMost 只保留 x64 ----------
top = seg("build-RustDeskTempTopMostWindow")
top = re.sub(
    r"\n\s*-\s*\{\n\s*target: windows-11-arm,.*?\n\s*\},?",
    "\n",
    top,
    flags=re.S,
)

HEADER = """name: Custom RustDesk Build (Windows + Android)

# 本文件由 gen_custom_workflow.py 自动生成，请勿手改。
# 上游 rustdesk/rustdesk 更新后重跑脚本即可同步构建步骤。

on:
  workflow_dispatch:
    inputs:
      upload-artifact:
        type: boolean
        default: true
      upload-tag:
        type: string
        default: "custom"
      publish-update-metadata:
        type: boolean
        default: false
  push:
    tags:
      - "custom-v*"

"""

body = (
    HEADER
    + env_block
    + "jobs:\n"
    + seg("validate-update-metadata-keys")
    + seg("generate-bridge")
    + top
    + win
    + and_
)

OUT.write_text(body, encoding="utf-8")
print(f"written {OUT} ({len(body)} bytes, {body.count(chr(10))} lines)")

# ---------- 同时裁剪 bridge workflow：只需要 Flutter 3.22.3 的 bridge ----------
BRIDGE_SRC = REPO / ".github/workflows/bridge.yml"
BRIDGE_OUT = REPO / ".github/workflows/bridge-custom.yml"
if BRIDGE_SRC.exists():
    bt = BRIDGE_SRC.read_text(encoding="utf-8")
    bt = bt.replace(
        "name: Build flutter-rust-bridge\n",
        'name: "Build flutter-rust-bridge (custom 3.22.3 only)"\n',
        1,
    )
    bt, n = re.subn(
        r"\n          # Dedicated bridge for the Flutter 3\.44 builds.*?\n            \},?\n",
        "\n",
        bt,
        flags=re.S,
    )
    BRIDGE_OUT.write_text(bt, encoding="utf-8")
    print(f"written {BRIDGE_OUT} (removed {n} flutter-3.44 bridge entry)")

    # custom-build.yml 指向裁剪版 bridge
    body2 = OUT.read_text(encoding="utf-8").replace(
        "uses: ./.github/workflows/bridge.yml",
        "uses: ./.github/workflows/bridge-custom.yml",
    )
    OUT.write_text(body2, encoding="utf-8")
    print("custom-build.yml -> bridge-custom.yml")
