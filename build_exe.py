# -*- coding: utf-8 -*-
"""
NekoStage Windows 独立绿色版打包脚本（PyInstaller --onedir + 发布 ZIP）
Original Project By ともこ (MaKaBaKaReGou)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DIST_DIR = ROOT / "dist"
BUILD_DIR = ROOT / "build"
APP_NAME = "NekoStage"

BUNDLE_FILES = [
    "index.html",
    "styles.css",
    "app.js",
    "asr_client.js",
    "ba_fx.js",
    "bg_fx.js",
    "geo_stage.js",
    "live2d_engine.js",
    "touch_zones.js",
    "worldbook.js",
    "pet.html",
    "pet.css",
    "pet.js",
    "bridge_agent.py",
    "version.json",
    "LICENSE",
    "README.md",
]

BUNDLE_DIRS = [
    "assets",
    "workshop_repo_template",
]


def read_version() -> str:
    ver_file = ROOT / "version.json"
    if ver_file.is_file():
        try:
            data = json.loads(ver_file.read_text(encoding="utf-8"))
            v = str(data.get("version") or "").strip().lstrip("vV")
            if v:
                return v
        except Exception:
            pass
    return "1.0.0"


def write_win_version_file(version: str) -> Path:
    parts = [int(x) for x in version.split(".") if x.isdigit()]
    while len(parts) < 4:
        parts.append(0)
    ver_tuple = tuple(parts[:4])
    ver_str = ".".join(str(x) for x in ver_tuple)
    BUILD_DIR.mkdir(parents=True, exist_ok=True)
    vf = BUILD_DIR / "file_version_info.txt"
    content = f"""# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={ver_tuple},
    prodvers={ver_tuple},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo(
      [
      StringTable(
        '080404B0',
        [
          StringStruct('CompanyName', 'ともこ (MaKaBaKaReGou)'),
          StringStruct('FileDescription', 'NekoStage - AI Visual Novel & Desktop Pet Engine'),
          StringStruct('FileVersion', '{ver_str}'),
          StringStruct('InternalName', 'NekoStage'),
          StringStruct('LegalCopyright', 'Copyright (C) 2026 ともこ (MaKaBaKaReGou) | QQ: 3170586513 | Group: 790619623'),
          StringStruct('OriginalFilename', 'NekoStage.exe'),
          StringStruct('ProductName', 'NekoStage'),
          StringStruct('ProductVersion', '{version}'),
          StringStruct('Comments', 'Original Project By ともこ (https://github.com/MaKaBaKaReGou/NekoStage) [3ee433834aac803f30fcfdc9]')
        ]
      )
      ]
    ),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"""
    vf.write_text(content, encoding="utf-8")
    return vf


def build() -> Path:
    version = read_version()
    target_dir = DIST_DIR / APP_NAME
    if target_dir.exists():
        # 先检查 exe 是否正在运行被占用，避免 rmtree 删到一半把 _internal 删残
        exe_path = target_dir / f"{APP_NAME}.exe"
        if exe_path.exists():
            try:
                with open(exe_path, "r+b"):
                    pass
            except PermissionError:
                raise RuntimeError(f"检测到 {exe_path} 正在运行或被占用，请先关闭 NekoStage.exe 后再打包！")
        shutil.rmtree(target_dir)
    if BUILD_DIR.exists():
        shutil.rmtree(BUILD_DIR, ignore_errors=True)

    version_file = write_win_version_file(version)

    sep = ";" if os.name == "nt" else ":"
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--noconsole",
        "--name",
        APP_NAME,
        "--version-file",
        str(version_file),
        "--distpath",
        str(DIST_DIR),
        "--workpath",
        str(BUILD_DIR),
        "--specpath",
        str(BUILD_DIR),
    ]

    icon_path = ROOT / "assets" / "icon.ico"
    if icon_path.is_file():
        cmd += ["--icon", str(icon_path)]

    # PyWebView + pythonnet / WebView2 必需二进制与隐式依赖
    for pkg in ("webview", "clr_loader", "pythonnet"):
        cmd += ["--collect-all", pkg]
    for mod in (
        "clr",
        "webview.platforms.winforms",
        "webview.platforms.edgechromium",
        "bottle",
        "proxy_tools",
    ):
        cmd += ["--hidden-import", mod]

    # 附加只读应用资源到 _MEIPASS 根（严禁打包 data/、.webview_cache/、models/、startup.log）
    for fname in BUNDLE_FILES:
        src = ROOT / fname
        if not src.is_file():
            raise FileNotFoundError(f"缺少必备打包文件：{src}")
        cmd += ["--add-data", f"{src}{sep}."]

    for dname in BUNDLE_DIRS:
        src = ROOT / dname
        if not src.is_dir():
            raise FileNotFoundError(f"缺少必备资源目录：{src}")
        cmd += ["--add-data", f"{src}{sep}{dname}"]

    cmd.append(str(ROOT / "desktop.py"))

    print(f"[build_exe] 开始打包 NekoStage v{version} ...", flush=True)
    subprocess.run(cmd, cwd=str(ROOT), check=True)

    exe_path = target_dir / f"{APP_NAME}.exe"
    if not exe_path.is_file():
        raise RuntimeError(f"未生成目标可执行文件：{exe_path}")

    # 在发行目录根放一份便于查阅的 README / LICENSE / 首次运行说明
    for doc in ("README.md", "LICENSE"):
        src_doc = ROOT / doc
        if src_doc.is_file():
            shutil.copy2(src_doc, target_dir / doc)

    # 压成标准绿色发行 ZIP（顶层文件夹 NekoStage/，与热更新解包逻辑 100% 对齐）
    zip_name = f"{APP_NAME}-v{version}-win64.zip"
    zip_path = DIST_DIR / zip_name
    if zip_path.exists():
        zip_path.unlink()

    print(f"[build_exe] 正在压缩绿色发行包：{zip_path} ...", flush=True)
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for p in sorted(target_dir.rglob("*")):
            if p.is_dir():
                continue
            rel = p.relative_to(DIST_DIR).as_posix()
            zf.write(p, rel)

    size_mb = zip_path.stat().st_size / (1024 * 1024)
    print(f"[build_exe] DONE! EXE={exe_path} | ZIP={zip_path} ({size_mb:.2f} MB)", flush=True)
    return zip_path


if __name__ == "__main__":
    build()
