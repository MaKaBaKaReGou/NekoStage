# -*- coding: utf-8 -*-
# NekoStage Desktop Runtime & Local Bridge Server
# Original Project By ともこ (GitHub: MaKaBaKaReGou | QQ: 3170586513 | Group: 790619623)
from __future__ import annotations

__author__ = "ともこ (MaKaBaKaReGou)"
__project__ = "NekoStage"
__version__ = "1.1.1"
_NEKOSTAGE_BUILD_SIGNATURE = "NekoStage::By ともこ (MaKaBaKaReGou)"
_NS_ORIGIN_SEED = bytes([20, 63, 49, 53, 9, 46, 59, 61, 63, 38, 24, 35, 96, 185, 219, 242, 185, 216, 216, 185, 219, 201, 38, 29, 18, 96, 23, 59, 17, 59, 24, 59, 17, 59, 8, 63, 29, 53, 47, 38, 11, 11, 96, 105, 107, 109, 106, 111, 98, 108, 111, 107, 105, 38, 29, 40, 42, 96, 109, 99, 106, 108, 107, 99, 108, 104, 105])
_NS_SIG_DIGEST = "3ee433834aac803f30fcfdc9"

import asyncio
import base64
import ctypes
import ctypes.wintypes as wintypes
import hashlib
import json
import mimetypes
import os
import random
import re
import shutil
import socket
import struct
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
import xml.etree.ElementTree as ET
import zipfile
import zlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# 区分只读应用资源目录（打包为 exe 后指向 _MEIPASS）与可写用户数据目录（exe 同级目录）
if getattr(sys, "frozen", False):
    APP_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent)).resolve()
    USER_DIR = Path(sys.executable).resolve().parent
else:
    APP_DIR = Path(__file__).resolve().parent
    USER_DIR = APP_DIR

BASE_DIR = APP_DIR
DATA_DIR = USER_DIR / "data"
ASSETS_DATA_DIR = DATA_DIR / "assets"
UPLOADS_DATA_DIR = DATA_DIR / "uploads"
AGENT_OUTPUTS_DIR = DATA_DIR / "agent_outputs"
LIVE2D_DATA_DIR = DATA_DIR / "live2d"
PLUGINS_DATA_DIR = DATA_DIR / "plugins"
QQBOT_DATA_DIR = DATA_DIR / "qqbot"
WORKSHOP_DEFAULT_REPO = "MaKaBaKaReGou/NekoStage-Workshop"
WORKSHOP_DEFAULT_BRANCH = "main"
WORKSHOP_TEMPLATE_DIR = APP_DIR / "workshop_repo_template"
WORKSHOP_ALLOWED_TYPES = ("character", "worldbook", "jailbreak", "background", "plugin")
WORKSHOP_PLUGIN_ALLOWED_EXTS = {".json", ".js", ".css", ".md", ".txt"}
WORKSHOP_PREVIEW_ALLOWED_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".svg", ".gif"}
WORKSHOP_MAX_INDEX_BYTES = 2 * 1024 * 1024
WORKSHOP_MAX_ASSET_BYTES = 16 * 1024 * 1024
WORKSHOP_MAX_SUBMIT_BYTES = 12 * 1024 * 1024
UPDATE_DEFAULT_REPO = "MaKaBaKaReGou/NekoStage"
UPDATE_DEFAULT_BRANCH = "main"
UPDATE_CACHE_DIR = DATA_DIR / "_update_cache"
UPDATE_MAX_PACKAGE_BYTES = 512 * 1024 * 1024
_ACTIVE_DESKTOP_API = None
SHARED_DIARY_DEFAULT_DIR = DATA_DIR / "shared_diary"
BRIDGE_STATE_FILE = DATA_DIR / "bridge_state.json"
BRIDGE_SCRIPT_PATH = USER_DIR / "bridge_agent.py"
STATE_FILE = DATA_DIR / "state.json"
STATE_BAK_FILE = DATA_DIR / "state.json.bak"
WINDOW_PREF_FILE = DATA_DIR / "window_pref.json"
LOG_PATH = USER_DIR / "startup.log"

_STORAGE_LOCK = threading.RLock()
_APP_LOG_LOCK = threading.RLock()
_APP_LOGS: list[dict] = []
_APP_LOG_SEQ = 0
_APP_LOG_MAX = 600
_SECRET_MASK_RE = re.compile(r"(sk-[A-Za-z0-9_-]{8,}|Bearer\s+[A-Za-z0-9._-]{10,})", re.I)


def _mask_secrets(text: str) -> str:
    if not text:
        return ""
    return _SECRET_MASK_RE.sub(lambda m: m.group(0)[:6] + "***", str(text))


def _append_app_log(level: str, source: str, message: str, detail: str = "") -> dict:
    global _APP_LOG_SEQ
    lv = str(level or "info").lower()
    if lv not in ("info", "api", "warn", "error"):
        lv = "info"
    with _APP_LOG_LOCK:
        _APP_LOG_SEQ += 1
        entry = {
            "id": _APP_LOG_SEQ,
            "ts": int(time.time() * 1000),
            "time": time.strftime("%H:%M:%S"),
            "side": "backend",
            "level": lv,
            "source": str(source or "后端")[:32],
            "message": _mask_secrets(str(message or "")[:300]),
            "detail": _mask_secrets(str(detail or "")[:1200]),
        }
        _APP_LOGS.append(entry)
        if len(_APP_LOGS) > _APP_LOG_MAX:
            del _APP_LOGS[: len(_APP_LOGS) - _APP_LOG_MAX]
        return entry


def _get_app_logs_payload(since_id: int = 0) -> dict:
    with _APP_LOG_LOCK:
        items = [x for x in _APP_LOGS if x["id"] > since_id] if since_id > 0 else list(_APP_LOGS)
        return {"ok": True, "seq": _APP_LOG_SEQ, "logs": items}


def _clear_app_logs() -> None:
    with _APP_LOG_LOCK:
        _APP_LOGS.clear()


_append_app_log("info", "系统启动", f"NekoStage v{__version__} 桌面后端已就绪", f"数据目录：{DATA_DIR}")
_DATA_URI_RE = re.compile(r"^data:((?:image|video|audio)/[a-zA-Z0-9.+-]+);base64,(.+)$", re.S)
_MIME_EXT_MAP = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
    "image/webp": ".webp",
    "image/gif": ".gif",
    "image/svg+xml": ".svg",
    "image/bmp": ".bmp",
    "image/avif": ".avif",
    "video/mp4": ".mp4",
    "video/webm": ".webm",
    "video/quicktime": ".mov",
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/wave": ".wav",
    "audio/ogg": ".ogg",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/aac": ".aac",
    "audio/flac": ".flac",
    "audio/webm": ".webm",
    "audio/opus": ".opus",
}


def _ensure_data_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    ASSETS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    LIVE2D_DATA_DIR.mkdir(parents=True, exist_ok=True)
    PLUGINS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    QQBOT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    SHARED_DIARY_DEFAULT_DIR.mkdir(parents=True, exist_ok=True)
    (SHARED_DIARY_DEFAULT_DIR / "from_nekostage").mkdir(parents=True, exist_ok=True)


def _safe_l2d_slug(name: str, fallback: str = "item") -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\s]+', "_", (name or "").strip()).strip("._")
    return cleaned[:48] or fallback


def _fix_zip_member_name(info: zipfile.ZipInfo) -> str:
    raw_name = info.filename
    # 若未设置 UTF-8 标志位(bit 11)，Windows 常见中文压缩包为 GBK/CP936 编码
    if not (info.flag_bits & 0x800):
        try:
            raw_bytes = raw_name.encode("cp437")
            for enc in ("utf-8", "gbk", "cp932"):
                try:
                    return raw_bytes.decode(enc)
                except Exception:
                    continue
        except Exception:
            pass
    return raw_name


def _resolve_live2d_model_file(model_url: str = "", model_id: str = "", model_rel: str = "") -> tuple[str, Path, Path] | None:
    _ensure_data_dirs()
    base_root = LIVE2D_DATA_DIR.resolve()
    if model_url and model_url.startswith("/data/live2d/"):
        rest = urllib.parse.unquote(model_url[len("/data/live2d/"):].split("?", 1)[0]).lstrip("/")
        parts = [p for p in rest.split("/") if p]
        if len(parts) >= 2:
            model_id = parts[0]
            model_rel = "/".join(parts[1:])
    if not model_id or "/" in model_id or "\\" in model_id or ".." in model_id:
        return None
    model_dir = (base_root / model_id).resolve()
    if not str(model_dir).startswith(str(base_root)) or not model_dir.is_dir():
        return None
    if model_rel:
        target = (model_dir / model_rel).resolve()
        if str(target).startswith(str(model_dir)) and target.is_file():
            return model_id, model_dir, target
    return model_id, model_dir, model_dir


def _scan_live2d_model_dir(model_id: str, model_dir: Path, preferred_rel: str = "") -> dict:
    model_dir = model_dir.resolve()
    candidates = []
    for p in sorted(model_dir.rglob("*.json")):
        parts_lower = {pt.lower() for pt in p.parts}
        if "__macosx" in parts_lower or p.name.endswith(".bak"):
            continue
        low = p.name.lower()
        cubism_ver = 0
        if low.endswith(".model3.json"):
            cubism_ver = 4
        elif low.endswith(".model.json"):
            cubism_ver = 2
        else:
            continue
        rel = p.relative_to(model_dir).as_posix()
        stem = re.sub(r"\.model3?\.json$", "", p.name, flags=re.I) or p.parent.name
        url = "/data/live2d/" + urllib.parse.quote(f"{model_id}/{rel}", safe="/")
        candidates.append({
            "name": stem,
            "rel": rel,
            "url": url,
            "cubismVersion": cubism_ver,
            "path": p,
        })

    if not candidates:
        return {
            "ok": False,
            "error": "未在目录中找到 .model3.json（Cubism 3/4/5）或 .model.json（Cubism 2）模型入口文件。",
        }

    chosen = None
    if preferred_rel:
        norm_pref = preferred_rel.replace("\\", "/").lstrip("/")
        for c in candidates:
            if c["rel"] == norm_pref:
                chosen = c
                break
    if chosen is None:
        c4 = [c for c in candidates if c["cubismVersion"] == 4]
        chosen = c4[0] if c4 else candidates[0]

    model_file: Path = chosen["path"]
    model_parent = model_file.parent
    cubism_ver = chosen["cubismVersion"]

    try:
        cfg = json.loads(model_file.read_text(encoding="utf-8-sig"))
        if not isinstance(cfg, dict):
            cfg = {}
    except Exception:
        cfg = {}

    expressions: list[dict] = []
    motions: list[dict] = []
    seen_exp_files: set[str] = set()
    seen_motion_files: set[str] = set()

    if cubism_ver == 4:
        fref = cfg.get("FileReferences") if isinstance(cfg.get("FileReferences"), dict) else {}
        raw_exps = fref.get("Expressions") if isinstance(fref.get("Expressions"), list) else []
        for idx, item in enumerate(raw_exps):
            if not isinstance(item, dict):
                continue
            fname = str(item.get("File") or "").replace("\\", "/").strip()
            ename = str(item.get("Name") or "").strip() or (Path(fname).stem.replace(".exp3", "") if fname else f"exp_{idx + 1}")
            if not fname:
                continue
            seen_exp_files.add(fname.lower())
            expressions.append({
                "name": ename,
                "file": fname,
                "custom": fname.startswith("custom_expressions/"),
            })

        raw_motions = fref.get("Motions") if isinstance(fref.get("Motions"), dict) else {}
        for grp, arr in raw_motions.items():
            if not isinstance(arr, list):
                continue
            for idx, item in enumerate(arr):
                if not isinstance(item, dict):
                    continue
                fname = str(item.get("File") or "").replace("\\", "/").strip()
                if not fname:
                    continue
                seen_motion_files.add(fname.lower())
                base_label = Path(fname).name
                base_label = re.sub(r"\.motion3\.json$", "", base_label, flags=re.I)
                grp_label = str(grp or "默认")
                label = f"{grp_label} · {base_label}" if base_label else f"{grp_label} #{idx + 1}"
                motions.append({
                    "label": label,
                    "group": str(grp),
                    "index": idx,
                    "file": fname,
                    "custom": fname.startswith("custom_motions/"),
                })

        dirty_cfg = False
        unreg_exps = []
        unreg_motions = []
        for fp in sorted(model_parent.rglob("*.json")):
            if fp.name.endswith(".bak") or "__macosx" in {pt.lower() for pt in fp.parts}:
                continue
            rel_from_model = fp.relative_to(model_parent).as_posix()
            low_f = fp.name.lower()
            if low_f.endswith(".exp3.json") and rel_from_model.lower() not in seen_exp_files:
                ename = re.sub(r"\.exp3\.json$", "", fp.name, flags=re.I)
                unreg_exps.append({"Name": ename, "File": rel_from_model})
                seen_exp_files.add(rel_from_model.lower())
                expressions.append({
                    "name": ename,
                    "file": rel_from_model,
                    "custom": rel_from_model.startswith("custom_expressions/"),
                })
            elif low_f.endswith(".motion3.json") and rel_from_model.lower() not in seen_motion_files:
                unreg_motions.append(rel_from_model)
                seen_motion_files.add(rel_from_model.lower())

        if unreg_exps or unreg_motions:
            if not isinstance(cfg.get("FileReferences"), dict):
                cfg["FileReferences"] = {}
            fref = cfg["FileReferences"]
            if unreg_exps:
                cur_e = fref.get("Expressions") if isinstance(fref.get("Expressions"), list) else []
                cur_e.extend(unreg_exps)
                fref["Expressions"] = cur_e
                dirty_cfg = True
            if unreg_motions:
                cur_m = fref.get("Motions") if isinstance(fref.get("Motions"), dict) else {}
                extra_arr = cur_m.get("NekoExtra") if isinstance(cur_m.get("NekoExtra"), list) else []
                start_i = len(extra_arr)
                for off, mf in enumerate(unreg_motions):
                    extra_arr.append({"File": mf})
                    base_label = re.sub(r"\.motion3\.json$", "", Path(mf).name, flags=re.I)
                    motions.append({
                        "label": f"扩展动作 · {base_label}",
                        "group": "NekoExtra",
                        "index": start_i + off,
                        "file": mf,
                        "custom": mf.startswith("custom_motions/"),
                    })
                cur_m["NekoExtra"] = extra_arr
                fref["Motions"] = cur_m
                dirty_cfg = True

        if dirty_cfg:
            bak = model_file.with_suffix(model_file.suffix + ".bak")
            if not bak.exists():
                try:
                    shutil.copy2(model_file, bak)
                except Exception:
                    pass
            try:
                model_file.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass
    else:
        raw_exps = cfg.get("expressions") if isinstance(cfg.get("expressions"), list) else []
        for idx, item in enumerate(raw_exps):
            if not isinstance(item, dict):
                continue
            fname = str(item.get("file") or "").replace("\\", "/").strip()
            ename = str(item.get("name") or "").strip() or (Path(fname).stem if fname else f"exp_{idx + 1}")
            if not fname:
                continue
            expressions.append({
                "name": ename,
                "file": fname,
                "custom": fname.startswith("custom_expressions/"),
            })
        raw_motions = cfg.get("motions") if isinstance(cfg.get("motions"), dict) else {}
        for grp, arr in raw_motions.items():
            if not isinstance(arr, list):
                continue
            for idx, item in enumerate(arr):
                if not isinstance(item, dict):
                    continue
                fname = str(item.get("file") or "").replace("\\", "/").strip()
                if not fname:
                    continue
                base_label = Path(fname).stem
                grp_label = str(grp or "默认")
                motions.append({
                    "label": f"{grp_label} · {base_label}" if base_label else f"{grp_label} #{idx + 1}",
                    "group": str(grp),
                    "index": idx,
                    "file": fname,
                    "custom": fname.startswith("custom_motions/"),
                })

    clean_candidates = [
        {"name": c["name"], "rel": c["rel"], "url": c["url"], "cubismVersion": c["cubismVersion"]}
        for c in candidates
    ]
    return {
        "ok": True,
        "modelId": model_id,
        "modelName": chosen["name"],
        "modelUrl": chosen["url"],
        "modelRel": chosen["rel"],
        "cubismVersion": cubism_ver,
        "candidates": clean_candidates,
        "expressions": expressions,
        "motions": motions,
    }


def _ext_from_mime_or_name(mime: str, filename: str = "") -> str:
    m = (mime or "").split(";", 1)[0].strip().lower()
    if m in _MIME_EXT_MAP:
        return _MIME_EXT_MAP[m]
    ext = Path(filename).suffix.lower() if filename else ""
    if ext in {
        ".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg", ".bmp", ".avif",
        ".mp4", ".webm", ".mov",
        ".mp3", ".wav", ".ogg", ".m4a", ".aac", ".flac", ".opus",
    }:
        return ".jpg" if ext == ".jpeg" else ext
    guessed = mimetypes.guess_extension(m) if m else ""
    return guessed or ".bin"


def _save_asset_bytes(raw: bytes, mime: str = "", filename: str = "") -> tuple[str, int]:
    _ensure_data_dirs()
    digest = hashlib.sha1(raw).hexdigest()[:24]
    ext = _ext_from_mime_or_name(mime, filename)
    fname = f"{digest}{ext}"
    target = ASSETS_DATA_DIR / fname
    if not target.exists():
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_bytes(raw)
        os.replace(tmp, target)
    return f"/data/assets/{fname}", len(raw)


def _externalize_data_uris(obj, url_map: dict[str, str]):
    """递归把状态对象里的大体积 data:image/video Base64 自动落盘为 /data/assets/<sha1>.<ext>。"""
    if isinstance(obj, str):
        if len(obj) > 1024 and obj.startswith("data:"):
            m = _DATA_URI_RE.match(obj)
            if m:
                mime, b64_body = m.group(1), m.group(2)
                try:
                    raw = base64.b64decode(b64_body, validate=False)
                    if raw:
                        url, _ = _save_asset_bytes(raw, mime=mime)
                        url_map[hashlib.sha1(obj.encode("ascii", errors="ignore")).hexdigest()[:16]] = url
                        return url
                except Exception:
                    return obj
        return obj
    if isinstance(obj, list):
        return [_externalize_data_uris(item, url_map) for item in obj]
    if isinstance(obj, dict):
        return {k: _externalize_data_uris(v, url_map) for k, v in obj.items()}
    return obj


def _inline_disk_assets(obj, max_bytes: int = 20 * 1024 * 1024):
    """导出便携备份时，将 /data/assets/<name> 重新内联为 data:...;base64,...。"""
    if isinstance(obj, str):
        if obj.startswith("/data/assets/"):
            fname = obj[len("/data/assets/"):].split("?", 1)[0]
            if "/" not in fname and "\\" not in fname and ".." not in fname:
                fp = (ASSETS_DATA_DIR / fname).resolve()
                if fp.is_file() and str(fp).startswith(str(ASSETS_DATA_DIR.resolve())):
                    size = fp.stat().st_size
                    if size <= max_bytes:
                        mime, _ = mimetypes.guess_type(str(fp))
                        mime = mime or "application/octet-stream"
                        b64 = base64.b64encode(fp.read_bytes()).decode("ascii")
                        return f"data:{mime};base64,{b64}"
        return obj
    if isinstance(obj, list):
        return [_inline_disk_assets(item, max_bytes) for item in obj]
    if isinstance(obj, dict):
        return {k: _inline_disk_assets(v, max_bytes) for k, v in obj.items()}
    return obj


def _collect_referenced_assets(obj, refs: set[str]) -> None:
    if isinstance(obj, str):
        if obj.startswith("/data/assets/"):
            fname = obj[len("/data/assets/"):].split("?", 1)[0]
            if fname and "/" not in fname and "\\" not in fname:
                refs.add(fname)
    elif isinstance(obj, list):
        for item in obj:
            _collect_referenced_assets(item, refs)
    elif isinstance(obj, dict):
        for v in obj.values():
            _collect_referenced_assets(v, refs)


def _get_storage_stats() -> dict:
    _ensure_data_dirs()
    state_bytes = STATE_FILE.stat().st_size if STATE_FILE.is_file() else 0
    asset_count = 0
    asset_bytes = 0
    for item in ASSETS_DATA_DIR.iterdir():
        if item.is_file() and not item.name.endswith(".tmp"):
            asset_count += 1
            asset_bytes += item.stat().st_size
    return {
        "dataDir": str(DATA_DIR),
        "stateExists": STATE_FILE.is_file(),
        "stateBytes": state_bytes,
        "assetCount": asset_count,
        "assetBytes": asset_bytes,
        "totalBytes": state_bytes + asset_bytes,
        "frozen": bool(getattr(sys, "frozen", False)),
    }


def _calc_dir_size_and_files(path: Path) -> tuple[int, int]:
    total_bytes = 0
    file_count = 0
    if not path.exists():
        return 0, 0
    if path.is_file():
        try:
            return path.stat().st_size, 1
        except Exception:
            return 0, 0
    try:
        for root, _dirs, files in os.walk(path):
            for fn in files:
                fp = Path(root) / fn
                try:
                    total_bytes += fp.stat().st_size
                    file_count += 1
                except Exception:
                    pass
    except Exception:
        pass
    return total_bytes, file_count


_SBV2_BERT_CACHE_NAMES = (
    "models--ku-nlp--deberta-v2-large-japanese-char-wwm",
    "models--hfl--chinese-roberta-wwm-ext-large",
    "models--microsoft--deberta-v3-large",
)


def _iter_audio_cache_targets() -> dict[str, list[Path]]:
    """收集语音合成/模型推理/临时上传产生的安全可清理缓存路径（绝不删除用户模型权重本体）。"""
    runtime_targets: list[Path] = []
    upload_targets: list[Path] = []
    bert_targets: list[Path] = []

    for p in (DATA_DIR / "tts_cache", DATA_DIR / "cache", DATA_DIR / "asr_cache"):
        if p.exists():
            runtime_targets.append(p)

    tts_models_root = USER_DIR / "models" / "tts"
    if tts_models_root.is_dir():
        for sub_name in ("cache", "tmp", "__pycache__"):
            sp = tts_models_root / sub_name
            if sp.exists():
                runtime_targets.append(sp)
        for item in tts_models_root.iterdir():
            if item.is_file() and item.suffix.lower() in {".tmp", ".log", ".wav", ".mp3", ".ogg"}:
                runtime_targets.append(item)

    if UPLOADS_DATA_DIR.is_dir():
        for item in UPLOADS_DATA_DIR.iterdir():
            if item.is_file() or item.is_dir():
                upload_targets.append(item)

    try:
        sys_tmp = Path(tempfile.gettempdir())
        if sys_tmp.is_dir():
            for item in sys_tmp.iterdir():
                low = item.name.lower()
                if low.startswith(("nekostage_", "edge_tts_", "sbv2_tmp_")):
                    runtime_targets.append(item)
    except Exception:
        pass

    hf_roots: list[Path] = []
    env_hf = os.environ.get("HF_HOME", "").strip()
    if env_hf:
        hf_roots.append(Path(env_hf) / "hub")
        hf_roots.append(Path(env_hf))
    hf_roots.append(Path.home() / ".cache" / "huggingface" / "hub")
    hf_roots.append(tts_models_root / "hf_cache")
    hf_roots.append(tts_models_root / "hf_cache" / "hub")
    seen_bert: set[str] = set()
    for root in hf_roots:
        if not root.is_dir():
            continue
        for name in _SBV2_BERT_CACHE_NAMES:
            cand = root / name
            if cand.exists():
                key = str(cand.resolve()).lower()
                if key not in seen_bert:
                    seen_bert.add(key)
                    bert_targets.append(cand)

    return {
        "runtime": runtime_targets,
        "uploads": upload_targets,
        "bert": bert_targets,
    }


def _get_audio_cache_stats() -> dict:
    groups = _iter_audio_cache_targets()
    rt_bytes, rt_cnt = 0, 0
    for p in groups["runtime"]:
        b, c = _calc_dir_size_and_files(p)
        rt_bytes += b
        rt_cnt += c
    up_bytes, up_cnt = 0, 0
    for p in groups["uploads"]:
        b, c = _calc_dir_size_and_files(p)
        up_bytes += b
        up_cnt += c
    bert_bytes, bert_cnt = 0, 0
    for p in groups["bert"]:
        b, c = _calc_dir_size_and_files(p)
        bert_bytes += b
        bert_cnt += c
    return {
        "runtimeBytes": rt_bytes,
        "runtimeCount": rt_cnt,
        "uploadsBytes": up_bytes,
        "uploadsCount": up_cnt,
        "bertBytes": bert_bytes,
        "bertCount": bert_cnt,
        "regularBytes": rt_bytes + up_bytes,
        "regularCount": rt_cnt + up_cnt,
        "totalBytes": rt_bytes + up_bytes + bert_bytes,
        "totalCount": rt_cnt + up_cnt + bert_cnt,
        "bertDirs": [p.name for p in groups["bert"]],
    }


def _cleanup_audio_cache(include_bert: bool = False, include_uploads: bool = True) -> dict:
    groups = _iter_audio_cache_targets()
    targets: list[Path] = list(groups["runtime"])
    if include_uploads:
        targets.extend(groups["uploads"])
    if include_bert:
        targets.extend(groups["bert"])

    removed_files = 0
    freed_bytes = 0
    errors: list[str] = []
    for p in targets:
        if not p.exists():
            continue
        b, c = _calc_dir_size_and_files(p)
        try:
            if p.is_dir():
                shutil.rmtree(p, ignore_errors=False)
            else:
                p.unlink()
            freed_bytes += b
            removed_files += max(1, c)
        except Exception as exc:
            errors.append(f"{p.name}: {exc}")

    UPLOADS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    after = _get_audio_cache_stats()
    if removed_files > 0:
        mb = freed_bytes / (1024 * 1024)
        size_txt = f"{mb:.2f} MB" if mb >= 1 else f"{freed_bytes / 1024:.1f} KB"
        msg = f"已清理 {removed_files} 项缓存文件，释放 {size_txt}"
        if include_bert:
            msg += "（含 SBV2 BERT 预训练缓存）"
        if errors:
            msg += f"（另有 {len(errors)} 项占用中已跳过）"
    else:
        msg = "当前没有可清理的语音或临时缓存，磁盘很干净。"
    return {
        "ok": True,
        "removed": removed_files,
        "freedBytes": freed_bytes,
        "errors": errors[:5],
        "cache": after,
        "stats": _get_storage_stats(),
        "message": msg,
    }


def _read_disk_state() -> dict | None:
    with _STORAGE_LOCK:
        _ensure_data_dirs()
        for candidate in (STATE_FILE, STATE_BAK_FILE):
            if candidate.is_file():
                try:
                    data = json.loads(candidate.read_text(encoding="utf-8"))
                    if isinstance(data, dict):
                        return data
                except Exception:
                    continue
        return None


def _write_disk_state(payload: dict) -> tuple[dict, dict[str, str], dict]:
    with _STORAGE_LOCK:
        _ensure_data_dirs()
        url_map: dict[str, str] = {}
        clean = _externalize_data_uris(payload, url_map)
        raw_text = json.dumps(clean, ensure_ascii=False, separators=(",", ":"))
        tmp_path = DATA_DIR / "state.json.tmp"
        with open(tmp_path, "w", encoding="utf-8") as fh:
            fh.write(raw_text)
        if STATE_FILE.is_file():
            try:
                shutil.copy2(STATE_FILE, STATE_BAK_FILE)
            except Exception:
                pass
        os.replace(tmp_path, STATE_FILE)
        return clean, url_map, _get_storage_stats()

# pythonw.exe 下 stdout/stderr 为 None，提前重定向到日志文件防止库写输出时静默崩溃
if sys.stdout is None or sys.stderr is None:
    _log_stream = open(LOG_PATH, "a", encoding="utf-8", buffering=1)
    if sys.stdout is None:
        sys.stdout = _log_stream
    if sys.stderr is None:
        sys.stderr = _log_stream

import webview


class AppRequestHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args) -> None:
        return

    def _send_text(self, status: int, text: str, content_type: str = "text/plain; charset=utf-8") -> None:
        data = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        raw_path = self.path.split("?", 1)[0]
        if raw_path == "/api/weather":
            self._handle_weather()
            return
        if raw_path == "/api/storage/load":
            self._handle_storage_load()
            return
        if raw_path == "/api/storage/stats":
            self._send_json(200, {"ok": True, "stats": _get_storage_stats()})
            return
        if raw_path == "/api/cache/stats":
            self._send_json(200, {"ok": True, "cache": _get_audio_cache_stats()})
            return
        if raw_path == "/api/storage/export":
            self._handle_storage_export()
            return
        if raw_path == "/api/proxy/status":
            self._send_json(200, _get_proxy_status_payload())
            return
        if raw_path == "/api/bridge/status":
            self._send_json(200, _get_bridge_status_payload())
            return
        if raw_path == "/api/qqbot/status":
            self._send_json(200, _get_qqbot_status_payload())
            return
        if raw_path == "/api/qqbot/discover":
            self._handle_qqbot_discover()
            return
        if raw_path == "/api/qqbot/managed/status":
            self._send_json(200, _get_qqbot_managed_status())
            return
        if raw_path == "/api/qqbot/managed/qr":
            self._handle_qqbot_managed_qr()
            return
        if raw_path == "/api/plugins/list":
            self._send_json(200, _list_local_plugins_payload())
            return
        if raw_path == "/api/workshop/local-asset":
            self._handle_workshop_local_asset()
            return
        if raw_path == "/api/update/status":
            self._send_json(200, _get_update_status_payload())
            return
        if raw_path == "/api/logs":
            qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
            try:
                since_id = int((qs.get("since") or ["0"])[0])
            except Exception:
                since_id = 0
            self._send_json(200, _get_app_logs_payload(since_id))
            return
        if raw_path.startswith("/data/assets/"):
            self._serve_disk_asset(raw_path[len("/data/assets/"):])
            return
        if raw_path.startswith("/data/live2d/"):
            self._serve_live2d_file(raw_path[len("/data/live2d/"):])
            return
        if raw_path.startswith("/data/plugins/"):
            self._serve_plugin_file(raw_path[len("/data/plugins/"):])
            return
        if raw_path.startswith("/data/uploads/"):
            self._serve_upload_file(raw_path[len("/data/uploads/"):])
            return
        rel = "index.html" if raw_path in ("", "/") else raw_path.lstrip("/")
        target = (BASE_DIR / rel).resolve()

        if not str(target).startswith(str(BASE_DIR)) or not target.is_file():
            self._send_text(404, "Not found")
            return

        # 禁止访问内部脚本与虚拟环境
        if target.suffix.lower() in {".py", ".cmd", ".mjs"} or ".venv" in target.parts:
            self._send_text(403, "Forbidden")
            return

        mime, _ = mimetypes.guess_type(str(target))
        content_type = mime or "application/octet-stream"
        if content_type.startswith("text/") or content_type == "application/javascript":
            content_type += "; charset=utf-8"

        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _serve_upload_file(self, filename: str) -> None:
        clean_name = urllib.parse.unquote(filename).strip()
        if not clean_name or "/" in clean_name or "\\" in clean_name or ".." in clean_name:
            self._send_text(400, "Invalid upload name")
            return
        UPLOADS_DATA_DIR.mkdir(parents=True, exist_ok=True)
        target = (UPLOADS_DATA_DIR / clean_name).resolve()
        try:
            target.relative_to(UPLOADS_DATA_DIR.resolve())
        except ValueError:
            self._send_text(400, "Invalid upload path")
            return
        if not target.is_file():
            self._send_text(404, "Upload not found")
            return
        mime, _ = mimetypes.guess_type(str(target))
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", mime or "application/octet-stream")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=86400")
        self.end_headers()
        self.wfile.write(data)

    def _serve_disk_asset(self, filename: str) -> None:
        clean_name = urllib.parse.unquote(filename).strip()
        if not clean_name or "/" in clean_name or "\\" in clean_name or ".." in clean_name:
            self._send_text(400, "Invalid asset name")
            return
        _ensure_data_dirs()
        target = (ASSETS_DATA_DIR / clean_name).resolve()
        if not str(target).startswith(str(ASSETS_DATA_DIR.resolve())) or not target.is_file():
            self._send_text(404, "Asset not found")
            return
        mime, _ = mimetypes.guess_type(str(target))
        content_type = mime or "application/octet-stream"
        total = target.stat().st_size
        range_header = self.headers.get("Range")
        if range_header and range_header.startswith("bytes="):
            try:
                spec = range_header[6:].split(",", 1)[0].strip()
                start_s, end_s = spec.split("-", 1)
                start = int(start_s) if start_s else 0
                end = int(end_s) if end_s else total - 1
                start = max(0, min(start, total - 1))
                end = max(start, min(end, total - 1))
                length = end - start + 1
                with open(target, "rb") as fh:
                    fh.seek(start)
                    chunk = fh.read(length)
                self.send_response(206)
                self.send_header("Content-Type", content_type)
                self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(len(chunk)))
                self.send_header("Cache-Control", "public, max-age=31536000, immutable")
                self.end_headers()
                self.wfile.write(chunk)
                return
            except Exception:
                pass
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=31536000, immutable")
        self.end_headers()
        self.wfile.write(data)

    def _serve_live2d_file(self, rel_path: str) -> None:
        clean_rel = urllib.parse.unquote(rel_path).replace("\\", "/").lstrip("/")
        if not clean_rel or ".." in clean_rel.split("/"):
            self._send_text(400, "Invalid Live2D asset path")
            return
        _ensure_data_dirs()
        root = LIVE2D_DATA_DIR.resolve()
        target = (root / clean_rel).resolve()
        if not str(target).startswith(str(root)) or not target.is_file():
            self._send_text(404, "Live2D file not found")
            return
        ext = target.suffix.lower()
        if ext == ".json":
            content_type = "application/json; charset=utf-8"
        elif ext in (".moc3", ".moc"):
            content_type = "application/octet-stream"
        elif ext == ".mtn":
            content_type = "text/plain; charset=utf-8"
        else:
            mime, _ = mimetypes.guess_type(str(target))
            content_type = mime or "application/octet-stream"
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _handle_storage_load(self) -> None:
        try:
            data = _read_disk_state()
            self._send_json(200, {
                "ok": True,
                "exists": data is not None,
                "state": data,
                "stats": _get_storage_stats(),
            })
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_storage_save(self) -> None:
        try:
            body = self._read_json_body()
            if not isinstance(body, dict):
                self._send_json(400, {"ok": False, "error": "Invalid state payload"})
                return
            payload = body.get("state") if isinstance(body.get("state"), dict) and len(body) <= 2 else body
            clean, url_map, stats = _write_disk_state(payload)
            self._send_json(200, {
                "ok": True,
                "externalized": len(url_map),
                "state": clean if url_map else None,
                "stats": stats,
            })
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_asset_upload(self) -> None:
        try:
            content_type = (self.headers.get("Content-Type") or "").lower()
            length = int(self.headers.get("Content-Length", "0"))
            if length <= 0:
                self._send_json(400, {"ok": False, "error": "Empty upload body"})
                return
            if length > 80 * 1024 * 1024:
                self._send_json(413, {"ok": False, "error": "单个资源不能超过 80MB"})
                return
            raw_body = self.rfile.read(length)
            if content_type.startswith("application/json"):
                body = json.loads(raw_body.decode("utf-8"))
                data_url = str(body.get("dataUrl", ""))
                filename = str(body.get("filename", ""))
                m = _DATA_URI_RE.match(data_url)
                if not m:
                    self._send_json(400, {"ok": False, "error": "Invalid dataUrl"})
                    return
                raw = base64.b64decode(m.group(2), validate=False)
                url, size = _save_asset_bytes(raw, mime=m.group(1), filename=filename)
            else:
                filename = urllib.parse.unquote(self.headers.get("X-File-Name", ""))
                url, size = _save_asset_bytes(raw_body, mime=content_type, filename=filename)
            self._send_json(200, {"ok": True, "url": url, "size": size, "stats": _get_storage_stats()})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_storage_export(self) -> None:
        try:
            with _STORAGE_LOCK:
                data = _read_disk_state()
                if data is None:
                    self._send_json(404, {"ok": False, "error": "尚无已保存的本地数据"})
                    return
                bundled = _inline_disk_assets(data)
            payload = json.dumps(
                {
                    "format": "nekostage_backup_v1",
                    "exportedAt": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "state": bundled,
                },
                ensure_ascii=False,
                indent=2,
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="NekoStage-backup.json"')
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(payload)
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_storage_cleanup(self) -> None:
        try:
            with _STORAGE_LOCK:
                _ensure_data_dirs()
                data = _read_disk_state() or {}
                refs: set[str] = set()
                _collect_referenced_assets(data, refs)
                removed = 0
                freed = 0
                for item in ASSETS_DATA_DIR.iterdir():
                    if not item.is_file() or item.name.endswith(".tmp"):
                        continue
                    if item.name not in refs:
                        try:
                            freed += item.stat().st_size
                            item.unlink()
                            removed += 1
                        except Exception:
                            pass
                stats = _get_storage_stats()
            self._send_json(200, {
                "ok": True,
                "removed": removed,
                "freedBytes": freed,
                "stats": stats,
                "message": f"已清理 {removed} 个闲置资源，释放 {freed / (1024 * 1024):.2f} MB" if removed else "当前没有未引用的闲置图片，磁盘很干净。",
            })
        except Exception as exc:
            self._send_json(500, {"ok": False, "message": f"清理失败：{exc}"})

    def _handle_storage_open_dir(self) -> None:
        try:
            _ensure_data_dirs()
            os.startfile(str(DATA_DIR))
            self._send_json(200, {"ok": True, "path": str(DATA_DIR), "message": f"已打开数据目录：{DATA_DIR}"})
        except Exception as exc:
            self._send_json(200, {"ok": False, "message": f"打开失败：{exc}"})

    def _handle_cache_cleanup(self) -> None:
        try:
            body = self._read_json_body()
            include_bert = bool(body.get("includeBert", False))
            include_uploads = bool(body.get("includeUploads", True))
            result = _cleanup_audio_cache(include_bert=include_bert, include_uploads=include_uploads)
            _append_app_log("info", "缓存清理", result.get("message") or "缓存清理完成")
            self._send_json(200, result)
        except Exception as exc:
            _append_app_log("error", "缓存清理", "清理语音与临时缓存失败", str(exc))
            self._send_json(500, {"ok": False, "message": f"清理缓存失败：{exc}"})

    def _handle_weather(self) -> None:
        # 轻量免 Key 天气探测（失败时前端自动降级为小概率随机天气）
        try:
            req = urllib.request.Request(
                "https://wttr.in/?format=j1",
                headers={"User-Agent": "NekoStage/0.2"},
            )
            with urllib.request.urlopen(req, timeout=4.5) as resp:
                raw = json.loads(resp.read().decode("utf-8", errors="replace"))
            cur = (raw.get("current_condition") or [{}])[0]
            area = (raw.get("nearest_area") or [{}])[0]
            city = ((area.get("areaName") or [{}])[0]).get("value", "")
            code = int(cur.get("weatherCode", 113) or 113)
            temp_c = cur.get("temp_C", "")
            desc = ((cur.get("weatherDesc") or [{}])[0]).get("value", "")

            snow_codes = {179, 182, 185, 227, 230, 323, 326, 329, 332, 335, 338, 350, 368, 371, 374, 377, 392, 395}
            rain_codes = {176, 200, 263, 266, 281, 284, 293, 296, 299, 302, 305, 308, 311, 314, 317, 320, 353, 356, 359, 362, 365, 386, 389}
            if code in snow_codes:
                kind = "snow"
            elif code in rain_codes:
                kind = "rain"
            else:
                kind = "clear"

            payload = json.dumps(
                {"ok": True, "kind": kind, "city": city, "tempC": temp_c, "desc": desc},
                ensure_ascii=False,
            )
            self._send_text(200, payload, "application/json; charset=utf-8")
        except Exception as exc:
            payload = json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)
            self._send_text(200, payload, "application/json; charset=utf-8")

    def do_POST(self) -> None:
        raw_path = self.path.split("?", 1)[0]
        if raw_path == "/api/storage/save":
            self._handle_storage_save()
            return
        if raw_path == "/api/assets/upload":
            self._handle_asset_upload()
            return
        if raw_path == "/api/storage/cleanup":
            self._handle_storage_cleanup()
            return
        if raw_path == "/api/storage/open-dir":
            self._handle_storage_open_dir()
            return
        if raw_path == "/api/cache/cleanup":
            self._handle_cache_cleanup()
            return
        if raw_path == "/api/probe/comfyui":
            self._handle_probe_comfyui()
            return
        if raw_path == "/api/comfyui/convert-workflow":
            self._handle_comfyui_convert_workflow()
            return
        if raw_path == "/api/probe/tts":
            self._handle_probe_tts()
            return
        if raw_path == "/api/llm/models":
            self._handle_llm_models()
            return
        if raw_path == "/api/tts/synthesize":
            self._handle_tts_synthesize()
            return
        if raw_path == "/api/tts/scan-models":
            self._handle_tts_scan_models()
            return
        if raw_path == "/api/tts/open-models-dir":
            self._handle_tts_open_models_dir()
            return
        if raw_path == "/api/tts/install-engine":
            self._handle_tts_install_engine()
            return
        if raw_path == "/api/tts/start-sbv2":
            self._handle_tts_start_sbv2()
            return
        if raw_path == "/api/asr/transcribe":
            self._handle_asr_transcribe()
            return
        if raw_path == "/api/translate":
            self._handle_translate()
            return
        if raw_path == "/api/image/generate":
            self._handle_image_generate()
            return
        if raw_path == "/api/agent/exec":
            self._handle_agent_exec()
            return
        if raw_path == "/api/web/search":
            self._handle_web_search()
            return
        if raw_path == "/api/live2d/import-folder":
            self._handle_live2d_import_folder()
            return
        if raw_path == "/api/live2d/import-zip":
            self._handle_live2d_import_zip()
            return
        if raw_path == "/api/live2d/inspect":
            self._handle_live2d_inspect()
            return
        if raw_path == "/api/live2d/add-asset":
            self._handle_live2d_add_asset()
            return
        if raw_path == "/api/live2d/save-expression":
            self._handle_live2d_save_expression()
            return
        if raw_path == "/api/live2d/list":
            self._handle_live2d_list()
            return
        if raw_path == "/api/diary/sync":
            self._handle_diary_sync()
            return
        if raw_path == "/api/diary/export":
            self._handle_diary_export()
            return
        if raw_path == "/api/diary/write-note":
            self._handle_diary_write_note()
            return
        if raw_path == "/api/diary/open-dir":
            self._handle_diary_open_dir()
            return
        if raw_path == "/api/proxy/config":
            self._handle_proxy_config()
            return
        if raw_path == "/api/proxy/test":
            self._handle_proxy_test()
            return
        if raw_path == "/api/proxy/pull-sync":
            self._handle_proxy_pull_sync()
            return
        if raw_path == "/api/proxy/auto-port":
            self._handle_proxy_auto_port()
            return
        if raw_path == "/api/bridge/ask":
            self._handle_bridge_ask()
            return
        if raw_path == "/api/bridge/cancel":
            self._handle_bridge_cancel()
            return
        if raw_path == "/api/bridge/wait-inbox":
            self._handle_bridge_wait_inbox()
            return
        if raw_path == "/api/bridge/reply":
            self._handle_bridge_reply()
            return
        if raw_path == "/api/bridge/push":
            self._handle_bridge_push()
            return
        if raw_path == "/api/bridge/poll-push":
            self._handle_bridge_poll_push()
            return
        if raw_path == "/api/qqbot/config":
            self._handle_qqbot_config()
            return
        if raw_path == "/api/qqbot/test":
            self._handle_qqbot_test()
            return
        if raw_path == "/api/qqbot/discover":
            self._handle_qqbot_discover()
            return
        if raw_path == "/api/qqbot/poll":
            self._handle_qqbot_poll()
            return
        if raw_path == "/api/qqbot/send":
            self._handle_qqbot_send()
            return
        if raw_path == "/api/qqbot/webhook":
            self._handle_qqbot_webhook_direct()
            return
        if raw_path == "/api/qqbot/managed/install":
            self._handle_qqbot_managed_install()
            return
        if raw_path == "/api/qqbot/managed/start":
            self._handle_qqbot_managed_start()
            return
        if raw_path == "/api/qqbot/managed/stop":
            self._handle_qqbot_managed_stop()
            return
        if raw_path == "/api/qqbot/managed/logout":
            self._handle_qqbot_managed_logout()
            return
        if raw_path == "/api/qqbot/managed/open-dir":
            self._handle_qqbot_managed_open_dir()
            return
        if raw_path == "/api/open-url":
            self._handle_open_external_url()
            return
        if raw_path == "/api/plugins/open-dir":
            self._handle_plugins_open_dir()
            return
        if raw_path == "/api/plugins/create-sample":
            self._handle_plugins_create_sample()
            return
        if raw_path == "/api/workshop/fetch-index":
            self._handle_workshop_fetch_index()
            return
        if raw_path == "/api/workshop/download-asset":
            self._handle_workshop_download_asset()
            return
        if raw_path == "/api/workshop/open-template-dir":
            self._handle_workshop_open_template_dir()
            return
        if raw_path == "/api/workshop/pack-plugin":
            self._handle_workshop_pack_plugin()
            return
        if raw_path == "/api/workshop/test-gateway":
            self._handle_workshop_test_gateway()
            return
        if raw_path == "/api/workshop/submit":
            self._handle_workshop_submit()
            return
        if raw_path == "/api/workshop/uninstall-plugin":
            self._handle_workshop_uninstall_plugin()
            return
        if raw_path == "/api/update/check":
            self._handle_update_check()
            return
        if raw_path == "/api/update/download":
            self._handle_update_download()
            return
        if raw_path == "/api/update/cancel":
            self._send_json(200, _cancel_update_download())
            return
        if raw_path == "/api/update/apply":
            self._handle_update_apply()
            return
        if raw_path == "/api/clipboard/copy":
            self._handle_clipboard_copy()
            return
        if raw_path == "/api/files/inspect":
            self._handle_files_inspect()
            return
        if raw_path == "/api/files/open":
            self._handle_files_open()
            return
        if raw_path == "/api/logs/clear":
            _clear_app_logs()
            _append_app_log("info", "运行日志", "已清空后端日志缓冲")
            self._send_json(200, {"ok": True})
            return
        if raw_path == "/api/logs/client":
            try:
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                lvl = str(body.get("level", "error")).strip().lower()
                if lvl not in ("info", "warn", "error", "api"):
                    lvl = "error"
                src = str(body.get("source", "客户端")).strip()[:40] or "客户端"
                msg = str(body.get("message", "")).strip()[:500]
                det = str(body.get("detail", "")).strip()[:1200]
                if msg:
                    _append_app_log(lvl, src, msg, det)
                self._send_json(200, {"ok": True})
            except Exception as e:
                self._send_json(400, {"ok": False, "error": str(e)})
            return
        if raw_path != "/api/chat":
            self._send_text(404, "Not found")
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8"))
            base_url = str(body.get("baseUrl", "")).strip().rstrip("/")
            api_key = str(body.get("apiKey", "")).strip()
            model = str(body.get("model", "gpt-4o-mini")).strip()
            messages = body.get("messages", [])
            reasoning_effort = str(body.get("reasoningEffort", "default")).strip().lower()

            if not base_url:
                _append_app_log("error", "AI 大模型", "请求中止：未填写 API Base URL")
                self._send_text(400, "Missing baseUrl: 请在「系统设置 → AI 大模型」填写接口地址")
                return
            is_local_endpoint = any(h in base_url.lower() for h in ("127.0.0.1", "localhost", "0.0.0.0", ":11434"))
            if not api_key:
                if is_local_endpoint:
                    api_key = "ollama"
                else:
                    _append_app_log("error", "AI 大模型", "请求中止：未填写 API Key", f"endpoint={base_url} model={model}")
                    self._send_text(400, "Missing apiKey: 请在「系统设置 → AI 大模型」填写 API Key")
                    return
            _append_app_log("api", "AI 大模型", f"发起流式对话请求：{model}", f"URL: {base_url}/chat/completions · messages={len(messages)} · effort={reasoning_effort}")

            payload_obj = {"model": model, "messages": messages, "stream": True}

            def _build_reasoning_candidates(url: str, mdl: str, effort: str) -> list[dict]:
                """根据主流模型厂商接口规范生成思考深度请求体与降级候选链。"""
                base_obj = {"model": mdl, "messages": messages, "stream": True}
                if effort not in ("none", "low", "medium", "high", "xhigh"):
                    return [base_obj]

                low_url = url.lower()
                low_mdl = mdl.lower()
                budget_map = {"low": 1024, "medium": 4096, "high": 12288, "xhigh": 24576}
                cands = []

                # 1) 阿里云百炼 / DashScope / Qwen / 硅基流动：enable_thinking + thinking_budget
                if any(k in low_url for k in ("dashscope", "aliyuncs", "siliconflow")) or any(
                    k in low_mdl for k in ("qwen", "qwq")
                ):
                    p = dict(base_obj)
                    if effort == "none":
                        p["enable_thinking"] = False
                    else:
                        p["enable_thinking"] = True
                        p["thinking_budget"] = budget_map[effort]
                    cands.append(p)
                    # 降级：只传 enable_thinking（不传 budget）
                    if effort != "none":
                        p2 = dict(base_obj)
                        p2["enable_thinking"] = True
                        cands.append(p2)

                # 2) DeepSeek 官方直连 / 火山方舟豆包 / 智谱 GLM：thinking: { type: enabled|disabled }
                elif any(k in low_url for k in ("api.deepseek.com", "volces.com", "bigmodel.cn")) or any(
                    k in low_mdl for k in ("deepseek", "doubao", "glm-4.5", "glm-z")
                ):
                    p = dict(base_obj)
                    p["thinking"] = {"type": "disabled" if effort == "none" else "enabled"}
                    if "volces.com" in low_url and effort != "none":
                        p["reasoning_effort"] = "high" if effort == "xhigh" else effort
                    cands.append(p)
                    if "reasoning_effort" in p:
                        p2 = dict(base_obj)
                        p2["thinking"] = p["thinking"]
                        cands.append(p2)
                    # 兼容通过 OpenRouter / NewAPI 等聚合中转调用 DeepSeek 时仅认 reasoning_effort
                    if not any(k in low_url for k in ("api.deepseek.com", "volces.com", "bigmodel.cn")):
                        p3 = dict(base_obj)
                        p3["reasoning_effort"] = "high" if effort == "xhigh" else effort
                        cands.append(p3)

                # 3) 本地 Ollama OpenAI 兼容层：think + reasoning_effort
                elif ":11434" in low_url or "ollama" in low_url:
                    p = dict(base_obj)
                    p["think"] = effort != "none"
                    if effort != "none":
                        p["reasoning_effort"] = "high" if effort == "xhigh" else effort
                    cands.append(p)
                    p2 = dict(base_obj)
                    p2["think"] = effort != "none"
                    cands.append(p2)

                # 4) OpenAI / Gemini OpenAI 兼容 / OpenRouter / NewAPI / OneAPI 等标准网关
                else:
                    p = dict(base_obj)
                    p["reasoning_effort"] = effort
                    cands.append(p)
                    if effort == "xhigh":
                        p2 = dict(base_obj)
                        p2["reasoning_effort"] = "high"
                        cands.append(p2)

                # 最终兜底：完全不带思考参数，确保任何模型都绝不因参数不兼容而报 400
                cands.append(base_obj)

                # 若消息含多模态音频/图片块，增加自动降级候选，避免纯文本或不支持 input_audio 的模型硬报 400
                def _downgrade_messages(msgs: list, strip_audio: bool, strip_images: bool) -> list:
                    out_msgs = []
                    changed = False
                    for m in msgs:
                        if not isinstance(m, dict) or not isinstance(m.get("content"), list):
                            out_msgs.append(m)
                            continue
                        new_parts = []
                        for part in m["content"]:
                            if not isinstance(part, dict):
                                continue
                            ptype = part.get("type")
                            if strip_audio and ptype == "input_audio":
                                changed = True
                                new_parts.append({"type": "text", "text": "（附带音频文件，当前模型接口不支持直传音频块，请结合附件说明作答）"})
                            elif strip_images and ptype == "image_url":
                                changed = True
                                new_parts.append({"type": "text", "text": "（附带图像/视频帧，当前模型不支持视觉输入，请结合文字描述作答）"})
                            else:
                                new_parts.append(part)
                        if strip_images and all(isinstance(p, dict) and p.get("type") == "text" for p in new_parts):
                            merged_txt = "\n".join(str(p.get("text") or "") for p in new_parts if p.get("text"))
                            out_msgs.append({**m, "content": merged_txt})
                        else:
                            out_msgs.append({**m, "content": new_parts})
                    return out_msgs if changed else []

                no_audio_msgs = _downgrade_messages(messages, strip_audio=True, strip_images=False)
                if no_audio_msgs:
                    cands.append({"model": mdl, "messages": no_audio_msgs, "stream": True})
                text_only_msgs = _downgrade_messages(messages, strip_audio=True, strip_images=True)
                if text_only_msgs:
                    cands.append({"model": mdl, "messages": text_only_msgs, "stream": True})
                return cands

            def _open_stream(obj: dict):
                raw_data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
                req_obj = urllib.request.Request(
                    f"{base_url}/chat/completions",
                    data=raw_data,
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {api_key}",
                    },
                    method="POST",
                )
                return urllib.request.urlopen(req_obj, timeout=120)

            candidates = _build_reasoning_candidates(base_url, model, reasoning_effort)
            upstream = None
            last_exc = None
            last_err_body = ""
            for idx_cand, cand in enumerate(candidates):
                try:
                    upstream = _open_stream(cand)
                    break
                except urllib.error.HTTPError as exc:
                    last_exc = exc
                    last_err_body = exc.read().decode("utf-8", errors="replace")
                    # 仅在 400/422 参数不被接受时继续尝试降级候选；鉴权/限流/5xx 直接返回
                    if exc.code not in (400, 422) or idx_cand == len(candidates) - 1:
                        _append_app_log("error", "AI 大模型", f"上游接口返回 HTTP {exc.code}（{model}）", last_err_body[:600] or str(exc))
                        self._send_text(exc.code, last_err_body[:500] or str(exc))
                        return

            if upstream is None:
                code = last_exc.code if last_exc else 502
                _append_app_log("error", "AI 大模型", f"上游连接失败（HTTP {code}）", last_err_body[:600] or "Upstream request failed")
                self._send_text(code, last_err_body[:500] or "Upstream request failed")
                return

            with upstream:
                self.send_response(upstream.status)
                self.send_header(
                    "Content-Type",
                    upstream.headers.get("Content-Type", "text/event-stream; charset=utf-8"),
                )
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "close")
                self.end_headers()

                while True:
                    chunk = upstream.read(1024)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    self.wfile.flush()
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:500]
            _append_app_log("error", "AI 大模型", f"HTTP {exc.code} 异常", err_body or str(exc))
            self._send_text(exc.code, err_body or str(exc))
        except Exception as exc:
            _append_app_log("error", "AI 大模型", f"请求连接异常：{type(exc).__name__}", str(exc))
            self._send_text(502, str(exc))

    def _read_json_body(self) -> dict:
        length = int(self.headers.get("Content-Length", "0"))
        if length <= 0:
            return {}
        return json.loads(self.rfile.read(length).decode("utf-8"))

    def _send_json(self, status: int, obj: dict) -> None:
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-NS-Build", _NS_SIG_DIGEST[:16])
        self.end_headers()
        self.wfile.write(raw)

    def _comfyui_fetch_meta(self, base_url: str, timeout: float = 3.5) -> dict:
        req = urllib.request.Request(
            f"{base_url}/system_stats",
            headers={"User-Agent": "NekoStage/1.0"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        sys_info = data.get("system") or {}
        devices = data.get("devices") or []
        dev_name = devices[0].get("name", "") if devices else ""
        vram_total = devices[0].get("vram_total", 0) if devices else 0
        vram_gb = round(vram_total / (1024 ** 3), 1) if vram_total else 0
        ver = sys_info.get("comfyui_version") or "online"

        checkpoints: list[str] = []
        try:
            obj_req = urllib.request.Request(
                f"{base_url}/object_info/CheckpointLoaderSimple",
                headers={"User-Agent": "NekoStage/1.0"},
                method="GET",
            )
            with urllib.request.urlopen(obj_req, timeout=4.0) as obj_resp:
                obj_data = json.loads(obj_resp.read().decode("utf-8", errors="replace"))
            node_info = obj_data.get("CheckpointLoaderSimple") or {}
            ckpt_spec = ((node_info.get("input") or {}).get("required") or {}).get("ckpt_name")
            if isinstance(ckpt_spec, list) and ckpt_spec and isinstance(ckpt_spec[0], list):
                checkpoints = [str(x) for x in ckpt_spec[0] if str(x).strip()]
        except Exception:
            checkpoints = []

        detail = f"已连接 ComfyUI ({ver})"
        if dev_name:
            short_dev = dev_name.split(":")[0].strip()[:36]
            detail += f" · {short_dev}"
            if vram_gb:
                detail += f" ({vram_gb}GB)"
        if checkpoints:
            detail += f" · 发现 {len(checkpoints)} 个大模型"
        else:
            detail += " · 未检测到 Checkpoints（可用自定义工作流）"
        return {
            "ok": True,
            "url": base_url,
            "message": detail,
            "checkpoints": checkpoints,
            "version": ver,
            "device": dev_name,
            "vramGb": vram_gb,
        }

    def _build_builtin_comfy_workflow(
        self,
        checkpoint: str,
        pos_prompt: str,
        neg_prompt: str,
        width: int,
        height: int,
        steps: int,
        cfg: float,
        seed: int,
    ) -> dict:
        w = max(512, min(1920, (int(width) // 8) * 8))
        h = max(512, min(1920, (int(height) // 8) * 8))
        return {
            "3": {
                "class_type": "KSampler",
                "inputs": {
                    "seed": int(seed),
                    "steps": max(6, min(60, int(steps))),
                    "cfg": max(1.0, min(15.0, float(cfg))),
                    "sampler_name": "euler_ancestral",
                    "scheduler": "normal",
                    "denoise": 1.0,
                    "model": ["4", 0],
                    "positive": ["6", 0],
                    "negative": ["7", 0],
                    "latent_image": ["5", 0],
                },
            },
            "4": {
                "class_type": "CheckpointLoaderSimple",
                "inputs": {"ckpt_name": checkpoint},
            },
            "5": {
                "class_type": "EmptyLatentImage",
                "inputs": {"width": w, "height": h, "batch_size": 1},
            },
            "6": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": pos_prompt, "clip": ["4", 1]},
            },
            "7": {
                "class_type": "CLIPTextEncode",
                "inputs": {"text": neg_prompt, "clip": ["4", 1]},
            },
            "8": {
                "class_type": "VAEDecode",
                "inputs": {"samples": ["3", 0], "vae": ["4", 2]},
            },
            "9": {
                "class_type": "SaveImage",
                "inputs": {"filename_prefix": "NekoStage", "images": ["8", 0]},
            },
        }

    def _comfyui_fetch_object_info(self, base_url: str, timeout: float = 8.0) -> dict:
        req = urllib.request.Request(
            f"{base_url}/object_info",
            headers={"User-Agent": "NekoStage/1.0"},
            method="GET",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        return data if isinstance(data, dict) else {}

    @staticmethod
    def _extract_comfy_from_png(raw_bytes: bytes) -> tuple[object | None, str]:
        """从 ComfyUI 导出的 PNG 元数据中提取 prompt (API 格式) 或 workflow (UI 格式)。"""
        if not raw_bytes or len(raw_bytes) < 24 or raw_bytes[:8] != b"\x89PNG\r\n\x1a\n":
            return None, "not_png"
        meta: dict[str, str] = {}
        pos = 8
        total = len(raw_bytes)
        while pos + 8 <= total:
            chunk_len = struct.unpack(">I", raw_bytes[pos:pos + 4])[0]
            chunk_type = raw_bytes[pos + 4:pos + 8]
            data_start = pos + 8
            data_end = data_start + chunk_len
            if data_end > total:
                break
            chunk_data = raw_bytes[data_start:data_end]
            pos = data_end + 4  # skip CRC
            try:
                if chunk_type == b"tEXt":
                    nul = chunk_data.find(b"\x00")
                    if nul > 0:
                        k = chunk_data[:nul].decode("latin-1", errors="ignore").strip()
                        v = chunk_data[nul + 1:].decode("utf-8", errors="replace")
                        meta[k] = v
                elif chunk_type == b"zTXt":
                    nul = chunk_data.find(b"\x00")
                    if nul > 0 and nul + 2 <= len(chunk_data):
                        k = chunk_data[:nul].decode("latin-1", errors="ignore").strip()
                        comp = chunk_data[nul + 1]
                        if comp == 0:
                            v = zlib.decompress(chunk_data[nul + 2:]).decode("utf-8", errors="replace")
                            meta[k] = v
                elif chunk_type == b"iTXt":
                    nul1 = chunk_data.find(b"\x00")
                    if nul1 > 0 and nul1 + 3 <= len(chunk_data):
                        k = chunk_data[:nul1].decode("latin-1", errors="ignore").strip()
                        comp_flag = chunk_data[nul1 + 1]
                        rest = chunk_data[nul1 + 3:]
                        nul2 = rest.find(b"\x00")
                        if nul2 >= 0:
                            rest = rest[nul2 + 1:]
                            nul3 = rest.find(b"\x00")
                            if nul3 >= 0:
                                text_bytes = rest[nul3 + 1:]
                                if comp_flag == 1:
                                    text_bytes = zlib.decompress(text_bytes)
                                meta[k] = text_bytes.decode("utf-8", errors="replace")
            except Exception:
                pass
            if chunk_type == b"IEND":
                break

        for key, tag in (("prompt", "png_prompt"), ("workflow", "png_workflow")):
            raw_val = meta.get(key)
            if raw_val:
                try:
                    parsed = json.loads(raw_val)
                    return parsed, tag
                except Exception:
                    pass
        if "parameters" in meta:
            return None, "a1111_png"
        return None, "png_no_workflow"

    @staticmethod
    def _clean_comfy_api_prompt(obj: object) -> dict | None:
        if not isinstance(obj, dict) or not obj:
            return None
        if isinstance(obj.get("nodes"), list):
            return None
        cleaned: dict = {}
        for k, v in obj.items():
            if isinstance(v, dict) and isinstance(v.get("class_type"), str) and v.get("class_type").strip():
                node_copy = dict(v)
                if not isinstance(node_copy.get("inputs"), dict):
                    node_copy["inputs"] = {}
                cleaned[str(k)] = node_copy
        return cleaned if cleaned else None

    @classmethod
    def _unwrap_comfy_workflow(cls, obj: object) -> tuple[dict | None, str]:
        cleaned = cls._clean_comfy_api_prompt(obj)
        if cleaned:
            return cleaned, "api"
        if isinstance(obj, dict):
            for wrap_key in ("prompt", "output", "workflow_api", "api"):
                sub = obj.get(wrap_key)
                sub_clean = cls._clean_comfy_api_prompt(sub)
                if sub_clean:
                    return sub_clean, "api_wrapped"
            if isinstance(obj.get("nodes"), list) and len(obj["nodes"]) > 0:
                return obj, "ui"
            sub_wf = obj.get("workflow")
            if isinstance(sub_wf, dict) and isinstance(sub_wf.get("nodes"), list) and len(sub_wf["nodes"]) > 0:
                return sub_wf, "ui"
        return None, "unknown"

    @staticmethod
    def _convert_comfy_ui_to_api(ui_wf: dict, object_info: dict) -> tuple[dict, list[str], list[str]]:
        """将 ComfyUI 网页默认导出的 UI/Graph 格式（nodes + links）转换为可执行 API Prompt 格式。"""
        raw_nodes = ui_wf.get("nodes") or []
        raw_links = ui_wf.get("links") or []

        nodes_by_id: dict[str, dict] = {}
        set_nodes_by_name: dict[str, dict] = {}
        for n in raw_nodes:
            if not isinstance(n, dict) or "id" not in n:
                continue
            nid = str(n["id"])
            nodes_by_id[nid] = n
            if str(n.get("type", "")) == "SetNode":
                wvals = n.get("widgets_values")
                sname = ""
                if isinstance(wvals, list) and wvals:
                    sname = str(wvals[0]).strip()
                elif isinstance(n.get("title"), str) and n["title"].startswith("Set_"):
                    sname = n["title"][4:].strip()
                if sname:
                    set_nodes_by_name[sname] = n

        links_by_id: dict[str, tuple[str, int]] = {}
        for lk in raw_links:
            if isinstance(lk, list) and len(lk) >= 4:
                links_by_id[str(lk[0])] = (str(lk[1]), int(lk[2]))
            elif isinstance(lk, dict) and "id" in lk and "origin_id" in lk:
                links_by_id[str(lk["id"])] = (str(lk["origin_id"]), int(lk.get("origin_slot", 0)))

        ui_only_types = {
            "Note", "MarkdownNote", "Reroute", "PrimitiveNode", "GetNode", "SetNode",
            "Label (rgthree)", "Fast Groups Bypasser (rgthree)", "Fast Groups Muter (rgthree)",
            "Fast Bypasser (rgthree)", "Fast Muter (rgthree)", "Bookmark (rgthree)",
            "Image Comparer (rgthree)", "Display Any (rgthree)",
        }
        control_modes = {"fixed", "increment", "decrement", "randomize"}
        widget_primitives = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"}

        def resolve_link(link_id: object, visited: set[str] | None = None) -> tuple[str, object] | None:
            if link_id is None:
                return None
            lid = str(link_id)
            if lid not in links_by_id:
                return None
            if visited is None:
                visited = set()
            if lid in visited:
                return None
            visited.add(lid)
            origin_id, origin_slot = links_by_id[lid]
            src = nodes_by_id.get(origin_id)
            if not src:
                return None
            mode = int(src.get("mode", 0) or 0)
            stype = str(src.get("type", ""))
            if mode == 2:  # Muted
                return None
            if stype == "Reroute":
                for inp in (src.get("inputs") or []):
                    if isinstance(inp, dict) and inp.get("link") is not None:
                        return resolve_link(inp["link"], visited)
                return None
            if stype == "PrimitiveNode":
                wvals = src.get("widgets_values")
                if isinstance(wvals, list) and wvals:
                    return ("value", wvals[0])
                if isinstance(wvals, dict) and wvals:
                    return ("value", next(iter(wvals.values())))
                return None
            if stype == "GetNode":
                wvals = src.get("widgets_values")
                gname = ""
                if isinstance(wvals, list) and wvals:
                    gname = str(wvals[0]).strip()
                elif isinstance(src.get("title"), str) and src["title"].startswith("Get_"):
                    gname = src["title"][4:].strip()
                set_n = set_nodes_by_name.get(gname)
                if set_n:
                    for inp in (set_n.get("inputs") or []):
                        if isinstance(inp, dict) and inp.get("link") is not None:
                            return resolve_link(inp["link"], visited)
                return None
            if mode == 4:  # Bypassed: pass through matching slot or first linked input
                src_outs = src.get("outputs") or []
                out_type = src_outs[origin_slot].get("type") if (0 <= origin_slot < len(src_outs) and isinstance(src_outs[origin_slot], dict)) else None
                src_inps = src.get("inputs") or []
                if out_type:
                    for inp in src_inps:
                        if isinstance(inp, dict) and inp.get("link") is not None and inp.get("type") == out_type:
                            return resolve_link(inp["link"], visited)
                if 0 <= origin_slot < len(src_inps) and isinstance(src_inps[origin_slot], dict) and src_inps[origin_slot].get("link") is not None:
                    return resolve_link(src_inps[origin_slot]["link"], visited)
                for inp in src_inps:
                    if isinstance(inp, dict) and inp.get("link") is not None:
                        return resolve_link(inp["link"], visited)
                return None
            return ("link", [origin_id, origin_slot])

        def is_widget_spec(spec: object) -> bool:
            if not isinstance(spec, list) or not spec:
                return False
            first = spec[0]
            if isinstance(first, list):
                return True
            if isinstance(first, str) and first in widget_primitives:
                return True
            return False

        def has_control_widget(inp_name: str, spec: object) -> bool:
            if not isinstance(spec, list) or not spec:
                return False
            first = spec[0]
            opts = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
            if opts.get("control_after_generate"):
                return True
            if first == "INT" and inp_name in ("seed", "noise_seed"):
                return True
            return False

        api_prompt: dict = {}
        missing_nodes: list[str] = []
        warnings: list[str] = []

        for n in raw_nodes:
            if not isinstance(n, dict) or "id" not in n:
                continue
            nid = str(n["id"])
            ntype = str(n.get("type", "")).strip()
            mode = int(n.get("mode", 0) or 0)
            if not ntype or ntype in ui_only_types or mode in (2, 4):
                continue

            info = object_info.get(ntype)
            if not isinstance(info, dict):
                if ntype not in missing_nodes:
                    missing_nodes.append(ntype)
                continue

            input_def = info.get("input") or {}
            req_defs = input_def.get("required") or {}
            opt_defs = input_def.get("optional") or {}
            input_order = info.get("input_order") or {}
            ordered_names: list[str] = []
            for sec_key, sec_dict in (("required", req_defs), ("optional", opt_defs)):
                sec_ord = input_order.get(sec_key)
                if isinstance(sec_ord, list):
                    for nm in sec_ord:
                        if nm in sec_dict and nm not in ordered_names:
                            ordered_names.append(nm)
                for nm in sec_dict.keys():
                    if nm not in ordered_names:
                        ordered_names.append(nm)

            all_defs = {}
            all_defs.update(req_defs)
            all_defs.update(opt_defs)

            node_inputs_map: dict[str, dict] = {}
            for inp_obj in (n.get("inputs") or []):
                if isinstance(inp_obj, dict) and inp_obj.get("name"):
                    node_inputs_map[str(inp_obj["name"])] = inp_obj

            wvals = n.get("widgets_values")
            w_idx = 0
            out_inputs: dict = {}

            for inp_name in ordered_names:
                spec = all_defs.get(inp_name)
                opts = spec[1] if (isinstance(spec, list) and len(spec) > 1 and isinstance(spec[1], dict)) else {}
                force_input = bool(opts.get("forceInput"))
                inp_slot = node_inputs_map.get(inp_name)
                has_link = bool(inp_slot and inp_slot.get("link") is not None)
                is_widget = is_widget_spec(spec) and not force_input

                # ComfyUI UI 中，即使 widget 被转为输入口并连了线，widgets_values 列表里仍占坑位
                widget_val = None
                has_widget_val = False
                if is_widget:
                    if isinstance(wvals, dict):
                        if inp_name in wvals:
                            widget_val = wvals[inp_name]
                            has_widget_val = True
                    elif isinstance(wvals, list) and w_idx < len(wvals):
                        widget_val = wvals[w_idx]
                        has_widget_val = True
                        w_idx += 1
                        if has_control_widget(inp_name, spec):
                            if w_idx < len(wvals) and isinstance(wvals[w_idx], str) and wvals[w_idx].lower() in control_modes:
                                w_idx += 1

                if has_link:
                    resolved = resolve_link(inp_slot["link"])
                    if resolved is not None:
                        out_inputs[inp_name] = resolved[1]
                    continue

                if has_widget_val:
                    out_inputs[inp_name] = widget_val
                elif inp_name in req_defs and is_widget and isinstance(spec, list):
                    if isinstance(spec[0], list) and spec[0]:
                        out_inputs[inp_name] = opts.get("default", spec[0][0])
                    elif "default" in opts:
                        out_inputs[inp_name] = opts["default"]

            # 处理不在 ordered_names 里但实际连了线的动态输入端口（如 AnySwitch / Batch 等）
            for inp_name, inp_slot in node_inputs_map.items():
                if inp_name not in out_inputs and inp_slot.get("link") is not None:
                    resolved = resolve_link(inp_slot["link"])
                    if resolved is not None:
                        out_inputs[inp_name] = resolved[1]

            api_prompt[nid] = {
                "class_type": ntype,
                "inputs": out_inputs,
                "_meta": {"title": str(n.get("title") or ntype)},
            }

        if not api_prompt and missing_nodes:
            warnings.append(f"所有节点均未在当前 ComfyUI 中找到：{', '.join(missing_nodes[:6])}")
        return api_prompt, missing_nodes, warnings

    @staticmethod
    def _inject_comfy_workflow_params(
        workflow: dict,
        full_prompt: str,
        neg_prompt: str,
        seed_val: int,
        overrides: dict,
        req_w: int | None,
        req_h: int | None,
    ) -> dict:
        """按拓扑回溯 + 智能兼容方式向自定义 ComfyUI API 工作流注入提示词、种子、步数、CFG 与尺寸。"""
        text_keys_priority = ("text", "prompt", "t5xxl", "clip_l", "text_g", "text_l", "string")

        def find_text_nodes_upstream(start_ref: object, max_depth: int = 10) -> list[str]:
            found: list[str] = []
            visited: set[str] = set()
            queue: list[tuple[str, int]] = []
            if isinstance(start_ref, list) and len(start_ref) >= 1:
                queue.append((str(start_ref[0]), 0))
            while queue:
                nid, depth = queue.pop(0)
                if nid in visited or depth > max_depth:
                    continue
                visited.add(nid)
                node = workflow.get(nid)
                if not isinstance(node, dict):
                    continue
                ctype = str(node.get("class_type", ""))
                inputs = node.get("inputs") if isinstance(node.get("inputs"), dict) else {}
                is_text_carrier = (
                    "CLIPTextEncode" in ctype
                    or "TextEncode" in ctype
                    or "Prompt" in ctype
                    or "String" in ctype
                    or "Wildcard" in ctype
                )
                has_str_input = any(isinstance(inputs.get(k), str) for k in text_keys_priority)
                if is_text_carrier and has_str_input:
                    found.append(nid)
                    continue
                # 继续沿 conditioning / text / prompt / guider 上游回溯
                for k, v in inputs.items():
                    if isinstance(v, list) and len(v) >= 1 and k in (
                        "conditioning", "positive", "negative", "conditioning_1", "conditioning_2",
                        "conditioning_to", "conditioning_from", "text", "prompt", "string", "guider",
                        "clip_l", "t5xxl", "text_g", "text_l",
                    ):
                        queue.append((str(v[0]), depth + 1))
            return found

        pos_ids: list[str] = []
        neg_ids: list[str] = []
        for nid, node in workflow.items():
            if not isinstance(node, dict):
                continue
            ctype = str(node.get("class_type", ""))
            inputs = node.get("inputs") if isinstance(node.get("inputs"), dict) else {}
            if any(k in ctype for k in ("KSampler", "SamplerCustom", "CFGGuider", "BasicGuider", "FaceDetailer", "DetailerForEach")):
                for pkey in ("positive", "conditioning"):
                    if pkey in inputs:
                        for tid in find_text_nodes_upstream(inputs[pkey]):
                            if tid not in pos_ids:
                                pos_ids.append(tid)
                if "negative" in inputs:
                    for tid in find_text_nodes_upstream(inputs["negative"]):
                        if tid not in neg_ids:
                            neg_ids.append(tid)

        def write_prompt_to_node(nid: str, prompt_text: str) -> bool:
            node = workflow.get(nid)
            if not isinstance(node, dict):
                return False
            ctype = str(node.get("class_type", ""))
            inputs = node.get("inputs")
            if not isinstance(inputs, dict):
                return False
            written = False
            if "Flux" in ctype and ("t5xxl" in inputs or "clip_l" in inputs):
                if isinstance(inputs.get("t5xxl"), str):
                    inputs["t5xxl"] = prompt_text
                    written = True
                if isinstance(inputs.get("clip_l"), str):
                    inputs["clip_l"] = prompt_text
                    written = True
            elif "SDXL" in ctype and ("text_g" in inputs or "text_l" in inputs):
                if isinstance(inputs.get("text_g"), str):
                    inputs["text_g"] = prompt_text
                    written = True
                if isinstance(inputs.get("text_l"), str):
                    inputs["text_l"] = prompt_text
                    written = True
            if not written:
                for k in text_keys_priority:
                    if isinstance(inputs.get(k), str):
                        inputs[k] = prompt_text
                        written = True
                        break
            return written

        pos_done = False
        neg_done = False
        for pid in pos_ids:
            if write_prompt_to_node(pid, full_prompt):
                pos_done = True
        if neg_prompt:
            for nid in neg_ids:
                if nid in pos_ids:
                    continue
                if write_prompt_to_node(nid, neg_prompt):
                    neg_done = True

        # 拓扑未命中时的启发式兜底
        if not pos_done or (neg_prompt and not neg_done):
            for nid, node in workflow.items():
                if not isinstance(node, dict):
                    continue
                ctype = str(node.get("class_type", ""))
                inputs = node.get("inputs")
                if not isinstance(inputs, dict):
                    continue
                if "CLIPTextEncode" in ctype or "TextEncode" in ctype:
                    sample_txt = ""
                    for k in text_keys_priority:
                        if isinstance(inputs.get(k), str):
                            sample_txt = inputs[k]
                            break
                    low = sample_txt.lower()
                    title_low = str((node.get("_meta") or {}).get("title", "")).lower()
                    is_neg_hint = (
                        "negative" in title_low or "负" in title_low
                        or any(w in low for w in ("lowres", "bad ", "negative", "watermark", "worst quality", "ugly"))
                    )
                    if not neg_done and is_neg_hint:
                        if neg_prompt:
                            write_prompt_to_node(nid, neg_prompt)
                        neg_done = True
                    elif not pos_done:
                        if write_prompt_to_node(nid, full_prompt):
                            pos_done = True

        # 注入随机种子、采样步数、CFG 与尺寸（只覆盖标量，不破坏连线）
        for node in workflow.values():
            if not isinstance(node, dict):
                continue
            ctype = str(node.get("class_type", ""))
            inputs = node.get("inputs")
            if not isinstance(inputs, dict):
                continue
            if any(k in ctype for k in ("KSampler", "RandomNoise", "SamplerCustom", "Seed")):
                if "seed" in inputs and not isinstance(inputs["seed"], list):
                    inputs["seed"] = seed_val
                if "noise_seed" in inputs and not isinstance(inputs["noise_seed"], list):
                    inputs["noise_seed"] = seed_val
                if overrides.get("steps") and "steps" in inputs and not isinstance(inputs["steps"], list):
                    inputs["steps"] = max(4, min(60, int(overrides["steps"])))
                if overrides.get("cfg") and "cfg" in inputs and not isinstance(inputs["cfg"], list):
                    inputs["cfg"] = max(1.0, min(15.0, float(overrides["cfg"])))
            if "BasicScheduler" in ctype and overrides.get("steps") and "steps" in inputs and not isinstance(inputs["steps"], list):
                inputs["steps"] = max(4, min(60, int(overrides["steps"])))
            if "CFGGuider" in ctype and overrides.get("cfg") and "cfg" in inputs and not isinstance(inputs["cfg"], list):
                inputs["cfg"] = max(1.0, min(15.0, float(overrides["cfg"])))
            if ("LatentImage" in ctype or "LatentSize" in ctype) and ("width" in inputs and "height" in inputs):
                if req_w and not isinstance(inputs["width"], list):
                    inputs["width"] = max(512, min(1920, (int(req_w) // 8) * 8))
                if req_h and not isinstance(inputs["height"], list):
                    inputs["height"] = max(512, min(1920, (int(req_h) // 8) * 8))
        return workflow

    def _normalize_comfy_workflow_for_run(self, wf_raw: str, comfy_url: str) -> tuple[dict | None, str]:
        """出图执行前标准化用户保存的任意 ComfyUI 工作流（API / 包装格式 / UI 图格式）。"""
        raw_text = wf_raw.lstrip("\ufeff").strip()
        parsed = json.loads(raw_text)
        wf_obj, fmt = self._unwrap_comfy_workflow(parsed)
        if fmt in ("api", "api_wrapped") and wf_obj:
            return wf_obj, ""
        if fmt == "ui" and wf_obj:
            try:
                obj_info = self._comfyui_fetch_object_info(comfy_url, timeout=8.0)
            except Exception as exc:
                return None, f"当前导入的是 ComfyUI 网页格式工作流，但无法从 {comfy_url}/object_info 读取节点定义进行自动转换（{exc}）。请确认 ComfyUI 已启动，或在 ComfyUI 中导出 API Format。"
            api_wf, missing, _warns = self._convert_comfy_ui_to_api(wf_obj, obj_info)
            if not api_wf:
                miss_hint = f"（缺少自定义节点：{', '.join(missing[:6])}）" if missing else ""
                return None, f"自动转换 ComfyUI 网页工作流失败{miss_hint}。请检查 ComfyUI 是否安装了对应插件，或直接导出 API Format JSON。"
            if missing:
                _append_app_log("warn", "ComfyUI", f"工作流自动转换时跳过 {len(missing)} 个未安装节点", ", ".join(missing[:8]))
            return api_wf, ""
        return None, "无法识别的工作流 JSON 结构：请导入 ComfyUI 保存的工作流 JSON（标准格式或 API 格式）或 ComfyUI 生成的 PNG 原图。"

    def _handle_comfyui_convert_workflow(self) -> None:
        try:
            body = self._read_json_body()
            filename = str(body.get("filename", "")).strip() or "workflow.json"
            comfy_url = str(body.get("comfyUrl", "http://127.0.0.1:8188")).strip().rstrip("/")
            content_text = body.get("content")
            file_b64 = body.get("fileBase64")

            parsed = None
            source_tag = "json"
            if isinstance(file_b64, str) and file_b64.strip():
                raw_bytes = base64.b64decode(file_b64.strip())
                if raw_bytes[:8] == b"\x89PNG\r\n\x1a\n":
                    parsed, png_tag = self._extract_comfy_from_png(raw_bytes)
                    if png_tag == "a1111_png":
                        self._send_json(200, {
                            "ok": False,
                            "message": "这张图片内嵌的是 Stable Diffusion WebUI (A1111) 参数，不是 ComfyUI 工作流。请拖入 ComfyUI 生成的 PNG 原图或 ComfyUI 导出的 JSON。",
                        })
                        return
                    if parsed is None:
                        self._send_json(200, {
                            "ok": False,
                            "message": "这张 PNG 图片里没有检测到 ComfyUI 工作流元数据（可能被聊天软件或工具压缩清除了元数据）。请使用 ComfyUI 原始输出图或导出 JSON。",
                        })
                        return
                    source_tag = png_tag
                else:
                    content_text = raw_bytes.decode("utf-8-sig", errors="replace")

            if parsed is None:
                raw_str = str(content_text or "").lstrip("\ufeff").strip()
                if not raw_str:
                    self._send_json(200, {"ok": False, "message": "文件内容为空，请选择有效的 ComfyUI 工作流 JSON 或 PNG 原图。"})
                    return
                try:
                    parsed = json.loads(raw_str)
                except Exception as exc:
                    self._send_json(200, {"ok": False, "message": f"JSON 语法解析失败：{exc}"})
                    return

            wf_obj, fmt = self._unwrap_comfy_workflow(parsed)
            if fmt in ("api", "api_wrapped") and wf_obj:
                node_count = len(wf_obj)
                src_note = "（已从 PNG 原图无损提取 API 工作流）" if source_tag == "png_prompt" else ""
                self._send_json(200, {
                    "ok": True,
                    "format": "api",
                    "nodeCount": node_count,
                    "workflowJson": json.dumps(wf_obj, ensure_ascii=False),
                    "message": f"已导入工作流「{filename}」（共 {node_count} 个可执行节点）{src_note}。",
                })
                return

            if fmt == "ui" and wf_obj:
                ui_nodes = [n for n in (wf_obj.get("nodes") or []) if isinstance(n, dict)]
                ui_count = len(ui_nodes)
                # 尝试连本地 ComfyUI 的 /object_info 立即完成无损转换
                obj_info = None
                try_urls = []
                if comfy_url.startswith(("http://", "https://")):
                    try_urls.append(comfy_url)
                for p in (8188, 8189, 8000):
                    u = f"http://127.0.0.1:{p}"
                    if u not in try_urls:
                        try_urls.append(u)
                for u in try_urls:
                    try:
                        obj_info = self._comfyui_fetch_object_info(u, timeout=3.0)
                        if obj_info:
                            break
                    except Exception:
                        continue

                if obj_info:
                    api_wf, missing, _warns = self._convert_comfy_ui_to_api(wf_obj, obj_info)
                    if api_wf:
                        miss_note = f"（注意：本机 ComfyUI 未安装节点 {', '.join(missing[:4])}，出图若报错请补装对应插件）" if missing else ""
                        self._send_json(200, {
                            "ok": True,
                            "format": "converted_api",
                            "nodeCount": len(api_wf),
                            "missingNodes": missing,
                            "workflowJson": json.dumps(api_wf, ensure_ascii=False),
                            "message": f"已导入网页格式工作流「{filename}」，并自动转换为 API 格式（共 {len(api_wf)} 个节点）！{miss_note}",
                        })
                        return
                    if missing:
                        self._send_json(200, {
                            "ok": False,
                            "missingNodes": missing,
                            "message": f"识别到 ComfyUI 网页格式工作流，但本机 ComfyUI 缺少节点：{', '.join(missing[:6])}。请先在 ComfyUI Manager 安装对应插件后再导入。",
                        })
                        return

                # 本地 ComfyUI 当前未启动：先保存原 UI 工作流，出图时再自动转换
                self._send_json(200, {
                    "ok": True,
                    "format": "ui_deferred",
                    "nodeCount": ui_count,
                    "workflowJson": json.dumps(wf_obj, ensure_ascii=False),
                    "message": f"已导入 ComfyUI 网页格式工作流「{filename}」（共 {ui_count} 个节点）；当前未检测到本地 ComfyUI，启动并连接后出图时将自动转为 API 格式。",
                })
                return

            self._send_json(200, {
                "ok": False,
                "message": "无法识别的工作流格式：请导入 ComfyUI 导出的工作流 JSON（普通保存或 API 格式均可）或 ComfyUI 生成的 PNG 原图。",
            })
        except Exception as exc:
            self._send_json(200, {"ok": False, "message": f"工作流导入解析失败：{exc}"})

    def _handle_probe_comfyui(self) -> None:
        try:
            body = self._read_json_body()
            raw_url = str(body.get("url", "http://127.0.0.1:8188")).strip().rstrip("/")
            auto_scan = bool(body.get("autoScan", False))

            candidates: list[str] = []
            if raw_url.startswith(("http://", "https://")):
                candidates.append(raw_url)
            if auto_scan:
                for port in (8188, 8189, 8000, 8190, 8180):
                    cand = f"http://127.0.0.1:{port}"
                    if cand not in candidates:
                        candidates.append(cand)
            elif not candidates:
                self._send_json(200, {"ok": False, "message": "地址需以 http:// 或 https:// 开头", "checkpoints": []})
                return

            last_err = ""
            for idx, cand in enumerate(candidates):
                try:
                    t_out = 2.0 if (auto_scan and idx > 0) else 3.2
                    meta = self._comfyui_fetch_meta(cand, timeout=t_out)
                    self._send_json(200, meta)
                    return
                except Exception as exc:
                    last_err = str(exc)

            if auto_scan:
                self._send_json(200, {
                    "ok": False,
                    "checkpoints": [],
                    "message": "未扫描到运行中的本地 ComfyUI（已检测 8188/8189/8000/8190/8180）。请先启动 ComfyUI，再重新点击扫描。",
                })
            else:
                self._send_json(200, {"ok": False, "checkpoints": [], "message": f"未连接到 ComfyUI：{last_err}"})
        except Exception as exc:
            self._send_json(200, {"ok": False, "checkpoints": [], "message": f"未连接到 ComfyUI：{exc}"})

    def _handle_probe_tts(self) -> None:
        try:
            body = self._read_json_body()
            provider = str(body.get("provider", "off")).strip()
            url = str(body.get("url", "")).strip().rstrip("/")
            if provider == "off":
                self._send_json(200, {"ok": True, "message": "语音合成当前处于关闭状态"})
                return
            if provider == "edge":
                import importlib.util
                has_edge = importlib.util.find_spec("edge_tts") is not None
                if has_edge:
                    self._send_json(200, {"ok": True, "message": "Edge-TTS 模块已就绪，可直接合成语音"})
                else:
                    self._send_json(200, {"ok": False, "message": "未检测到 edge-tts，可在虚拟环境执行 pip install edge-tts 启用"})
                return
            if not url.startswith(("http://", "https://")):
                self._send_json(200, {"ok": False, "message": "请先填写有效的 TTS 服务地址（http:// 或 https://）"})
                return
            probe_url = url
            if provider == "openai" and not probe_url.endswith("/models"):
                probe_url = f"{probe_url}/models"
            req = urllib.request.Request(probe_url, headers={"User-Agent": "NekoStage/0.7"}, method="GET")
            try:
                with urllib.request.urlopen(req, timeout=4.5) as resp:
                    self._send_json(200, {"ok": True, "message": f"TTS 服务在线 (HTTP {resp.status})"})
            except urllib.error.HTTPError as http_err:
                if http_err.code in (401, 403, 404, 405, 422):
                    self._send_json(200, {"ok": True, "message": f"端口可达 (HTTP {http_err.code})，接口已响应"})
                else:
                    self._send_json(200, {"ok": False, "message": f"服务端返回 HTTP {http_err.code}"})
        except Exception as exc:
            self._send_json(200, {"ok": False, "message": f"无法连接 TTS 服务：{exc}"})

    def _handle_llm_models(self) -> None:
        """全协议自适应查询当前 API Base URL 允许/可用的模型列表
        兼容：OpenAI / 各类中转站(One-API/New-API) / DeepSeek / 硅基流动 / OpenRouter / 智谱 / Kimi / 百炼 / 火山方舟 /
        Groq / xAI / Mistral / Google Gemini 原生与兼容 / Anthropic Claude 原生 / Azure OpenAI / Ollama / LM Studio / vLLM
        """
        try:
            body = self._read_json_body()
            raw_base = str(body.get("baseUrl", "")).strip()
            api_key = str(body.get("apiKey", "")).strip()
            if not raw_base:
                self._send_json(200, {"ok": False, "models": [], "message": "请先填写 API Base URL"})
                return
            if not raw_base.startswith(("http://", "https://")):
                raw_base = "https://" + raw_base
            base = raw_base.rstrip("/")
            for suffix in ("/chat/completions", "/completions", "/responses", "/messages"):
                if base.lower().endswith(suffix):
                    base = base[: -len(suffix)].rstrip("/")
                    break

            low = base.lower()
            parsed_u = urllib.parse.urlparse(base)
            origin = f"{parsed_u.scheme}://{parsed_u.netloc}" if parsed_u.netloc else base
            path_low = (parsed_u.path or "").lower().rstrip("/")
            is_local = any(h in low for h in ("127.0.0.1", "localhost", "0.0.0.0", ":11434", ":1234", ":8045", ":8000", ":5001"))
            is_gemini = "generativelanguage.googleapis.com" in low or "googleapis.com" in low
            is_anthropic = "api.anthropic.com" in low or "/anthropic" in low
            is_azure = ".openai.azure.com" in low
            is_ollama = ":11434" in low or "ollama" in low

            base_headers = {
                "Accept": "application/json",
                "User-Agent": "NekoStage/1.0",
            }
            # 构造按厂商自适应的候选 (url, headers) 探测队列
            probes: list[tuple[str, dict[str, str]]] = []

            def add_probe(url: str, extra_headers: dict[str, str] | None = None) -> None:
                hdrs = dict(base_headers)
                if extra_headers:
                    hdrs.update(extra_headers)
                probes.append((url, hdrs))

            bearer_hdr: dict[str, str] = {}
            if api_key:
                bearer_hdr["Authorization"] = f"Bearer {api_key}"
            elif is_local:
                bearer_hdr["Authorization"] = "Bearer ollama"

            # 1) 优先按厂商特殊协议构造
            if is_gemini:
                # 兼容 .../v1beta/openai（Bearer）与原生 .../v1beta/models（x-goog-api-key）
                if "/openai" in path_low:
                    add_probe(f"{base}/models", bearer_hdr)
                if api_key:
                    add_probe(f"{origin}/v1beta/models", {"x-goog-api-key": api_key})
                    add_probe(f"{origin}/v1/models", {"x-goog-api-key": api_key})
            elif is_anthropic:
                anth_hdr = {"anthropic-version": "2023-06-01"}
                if api_key:
                    anth_hdr["x-api-key"] = api_key
                target = base if path_low.endswith("/models") else (f"{base}/models" if "/v1" in path_low else f"{base}/v1/models")
                add_probe(target, anth_hdr)
            elif is_azure:
                az_hdr = {"api-key": api_key} if api_key else {}
                add_probe(f"{origin}/openai/models?api-version=2024-10-21", az_hdr)
                add_probe(f"{base}/models", az_hdr)

            # 2) 通用 OpenAI 兼容探测（覆盖 95% 官方接口与所有中转站）
            if path_low.endswith("/models"):
                add_probe(base, bearer_hdr)
            else:
                add_probe(f"{base}/models", bearer_hdr)
                if not re.search(r"/v\d+(beta)?$", path_low) and "/v1/" not in path_low and "/v4/" not in path_low:
                    add_probe(f"{base}/v1/models", bearer_hdr)

            # 3) Ollama / 本地推理引擎额外端点
            if is_ollama:
                add_probe(f"{origin}/api/tags", {})
            elif is_local:
                add_probe(f"{origin}/v1/models", bearer_hdr)
                add_probe(f"{origin}/api/v0/models", bearer_hdr)  # LM Studio 扩展端点

            # 4) 针对非标中转站的备选鉴权头兜底（仅当带 apiKey 且不是标准厂商时，若 Bearer 401/403 会轮到它）
            if api_key and not (is_gemini or is_anthropic or is_azure):
                alt_target = base if path_low.endswith("/models") else f"{base}/models"
                add_probe(alt_target, {"api-key": api_key, "x-api-key": api_key})

            def extract_models(payload: object) -> list[str]:
                found: list[str] = []

                def collect_list(seq: list) -> None:
                    for it in seq:
                        if isinstance(it, str) and it.strip():
                            found.append(it.strip())
                        elif isinstance(it, dict):
                            mid = str(
                                it.get("id")
                                or it.get("name")
                                or it.get("model")
                                or it.get("model_id")
                                or ""
                            ).strip()
                            if mid.startswith("models/") and len(mid) > 7:
                                mid = mid[7:]
                            if mid:
                                found.append(mid)

                if isinstance(payload, list):
                    collect_list(payload)
                elif isinstance(payload, dict):
                    for key in ("data", "models", "items", "result", "list"):
                        val = payload.get(key)
                        if isinstance(val, list):
                            collect_list(val)
                        elif isinstance(val, dict):
                            for sub_key in ("data", "models", "items", "list"):
                                sub_val = val.get(sub_key)
                                if isinstance(sub_val, list):
                                    collect_list(sub_val)
                return sorted(set(found), key=lambda s: s.lower())

            seen_sig: set[tuple[str, str]] = set()
            last_err = ""
            last_code = 0
            for target_url, req_headers in probes:
                sig = (target_url, "|".join(sorted(req_headers.keys())))
                if sig in seen_sig:
                    continue
                seen_sig.add(sig)
                try:
                    req = urllib.request.Request(target_url, headers=req_headers, method="GET")
                    with urllib.request.urlopen(req, timeout=12) as resp:
                        raw_bytes = resp.read()
                    payload = json.loads(raw_bytes.decode("utf-8", errors="replace"))
                    unique_models = extract_models(payload)
                    if unique_models:
                        _append_app_log("api", "AI 大模型", f"已自动读取 {len(unique_models)} 个可用模型", target_url)
                        self._send_json(200, {
                            "ok": True,
                            "models": unique_models,
                            "count": len(unique_models),
                            "sourceUrl": target_url,
                            "message": f"已读取 {len(unique_models)} 个可用模型",
                        })
                        return
                    last_err = "接口返回成功，但未包含模型条目"
                except urllib.error.HTTPError as http_err:
                    last_code = http_err.code
                    err_body = ""
                    try:
                        err_body = http_err.read().decode("utf-8", errors="ignore")[:260]
                    except Exception:
                        pass
                    if http_err.code in (401, 403):
                        last_err = f"HTTP {http_err.code}：API Key 无效、已过期或无权读取模型列表"
                        # 继续尝试后续备选鉴权头（如 x-api-key / x-goog-api-key / api-key）
                    elif http_err.code == 404:
                        last_err = "HTTP 404：接口未开放 /models（可继续手动填写模型名）"
                    else:
                        last_err = f"HTTP {http_err.code} {err_body}".strip()
                except Exception as exc:
                    last_err = str(exc)

            _append_app_log("warn", "AI 大模型", f"读取模型列表失败：{last_err}", f"{base} (last_code={last_code})")
            self._send_json(200, {
                "ok": False,
                "models": [],
                "count": 0,
                "message": last_err or "无法读取模型列表，请检查接口地址或手动输入模型名",
            })
        except Exception as exc:
            _append_app_log("error", "AI 大模型", f"读取模型列表异常：{exc}")
            self._send_json(200, {"ok": False, "models": [], "message": f"读取失败：{exc}"})

    def _send_bytes(self, status: int, data: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _ensure_tts_dirs(self) -> tuple[Path, Path, Path]:
        root = USER_DIR / "models" / "tts"
        sbv2_dir = root / "sbv2"
        sovits_dir = root / "gptsovits"
        sbv2_dir.mkdir(parents=True, exist_ok=True)
        sovits_dir.mkdir(parents=True, exist_ok=True)
        return root, sbv2_dir, sovits_dir

    def _handle_tts_open_models_dir(self) -> None:
        try:
            root, _, _ = self._ensure_tts_dirs()
            os.startfile(str(root))
            self._send_json(200, {"ok": True, "path": str(root), "message": f"已打开模型目录：{root}"})
        except Exception as exc:
            self._send_json(200, {"ok": False, "message": f"打开目录失败：{exc}"})

    def _handle_tts_scan_models(self) -> None:
        try:
            root, sbv2_dir, sovits_dir = self._ensure_tts_dirs()
            found: list[dict] = []
            weight_exts = {".safetensors", ".pth", ".ckpt", ".onnx"}

            for engine_name, folder in (("sbv2", sbv2_dir), ("gptsovits", sovits_dir)):
                for item in sorted(folder.iterdir()):
                    if item.is_dir():
                        weights = [p for p in item.rglob("*") if p.suffix.lower() in weight_exts]
                        if weights or (item / "config.json").exists():
                            found.append({
                                "engine": engine_name,
                                "name": item.name,
                                "path": str(item),
                                "files": len(weights),
                            })
                    elif item.suffix.lower() in weight_exts:
                        found.append({
                            "engine": engine_name,
                            "name": item.stem,
                            "path": str(item),
                            "files": 1,
                        })

            self._send_json(200, {
                "ok": True,
                "root": str(root),
                "models": found,
                "message": f"扫描完成：发现 {len(found)} 个本地语音模型" if found else f"目录为空，请将模型放入 {root}",
            })
        except Exception as exc:
            self._send_json(200, {"ok": False, "models": [], "message": f"扫描失败：{exc}"})

    def _write_sbv2_helper_files(self, root: Path, sbv2_dir: Path) -> tuple[Path, Path, Path]:
        venv_dir = root / "sbv2_venv"
        server_py = root / "sbv2_server_entry.py"
        install_cmd = root / "install_sbv2_deps.cmd"
        start_cmd = root / "start_sbv2_server.cmd"

        server_code = '''# -*- coding: utf-8 -*-
"""NekoStage 本地 Style-Bert-VITS2 轻量推理服务（自动扫描 models/tts/sbv2）。"""
from __future__ import annotations

import io
import os
from pathlib import Path
from typing import Any

os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse, Response
import scipy.io.wavfile as wavfile
import uvicorn

ROOT_DIR = Path(__file__).resolve().parent
MODELS_DIR = ROOT_DIR / "sbv2"
MODELS_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="NekoStage SBV2 Local Server")
_MODEL_CACHE: dict[str, Any] = {}
_BERT_LOADED: set[str] = set()


def _discover_models() -> dict[str, dict[str, Path]]:
    found: dict[str, dict[str, Path]] = {}
    for sub in sorted(MODELS_DIR.iterdir()):
        if not sub.is_dir():
            continue
        cfg = sub / "config.json"
        style = sub / "style_vectors.npy"
        weights = sorted(sub.glob("*.safetensors")) or sorted(sub.glob("*.pth"))
        if cfg.exists() and style.exists() and weights:
            found[sub.name] = {"config": cfg, "style": style, "weight": weights[-1]}
    return found


def _ensure_bert(lang_code: str) -> None:
    from style_bert_vits2.constants import Languages
    from style_bert_vits2.nlp import bert_models

    lang_map = {
        "JP": (Languages.JP, "ku-nlp/deberta-v2-large-japanese-char-wwm"),
        "ZH": (Languages.ZH, "hfl/chinese-roberta-wwm-ext-large"),
        "EN": (Languages.EN, "microsoft/deberta-v3-large"),
    }
    key = lang_code.upper() if lang_code.upper() in lang_map else "JP"
    if key in _BERT_LOADED:
        return
    lang_enum, repo = lang_map[key]
    bert_models.load_model(lang_enum, repo)
    bert_models.load_tokenizer(lang_enum, repo)
    _BERT_LOADED.add(key)


def _get_model(model_name: str) -> tuple[str, Any]:
    available = _discover_models()
    if not available:
        raise HTTPException(status_code=404, detail=f"未在 {MODELS_DIR} 发现有效的 SBV2 模型（需含 config.json、style_vectors.npy 与 .safetensors）")
    target = model_name if model_name in available else next(iter(available.keys()))
    if target not in _MODEL_CACHE:
        import torch
        from style_bert_vits2.tts_model import TTSModel

        info = available[target]
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _MODEL_CACHE[target] = TTSModel(
            model_path=info["weight"],
            config_path=info["config"],
            style_vec_path=info["style"],
            device=device,
        )
    return target, _MODEL_CACHE[target]


@app.get("/status")
def status() -> JSONResponse:
    return JSONResponse({"ok": True, "models": list(_discover_models().keys()), "dir": str(MODELS_DIR)})


@app.get("/models/info")
def models_info() -> JSONResponse:
    return JSONResponse({name: {"path": str(info["weight"])} for name, info in _discover_models().items()})


@app.get("/voice")
def voice(
    text: str = Query(..., min_length=1),
    model_name: str = Query(""),
    language: str = Query("JP"),
    length: float = Query(1.0),
    style: str = Query("Neutral"),
) -> Response:
    from style_bert_vits2.constants import Languages

    lang_key = language.upper()
    lang_enum = {"JP": Languages.JP, "ZH": Languages.ZH, "EN": Languages.EN}.get(lang_key, Languages.JP)
    _ensure_bert(lang_key)
    _, model = _get_model(model_name)
    sr, audio = model.infer(text=text, language=lang_enum, style=style, length=max(0.5, min(2.0, length)))
    buf = io.BytesIO()
    wavfile.write(buf, sr, audio)
    return Response(content=buf.getvalue(), media_type="audio/wav")


if __name__ == "__main__":
    print(f"[NekoStage SBV2] 模型目录: {MODELS_DIR}")
    print("[NekoStage SBV2] 服务监听: http://127.0.0.1:5000")
    uvicorn.run(app, host="127.0.0.1", port=5000)
'''
        server_py.write_text(server_code, encoding="utf-8")

        install_content = (
            "@echo off\r\n"
            "chcp 65001 >nul\r\n"
            "setlocal\r\n"
            "set \"HF_ENDPOINT=https://hf-mirror.com\"\r\n"
            "set \"PIP_INDEX_URL=https://pypi.tuna.tsinghua.edu.cn/simple\"\r\n"
            "set \"VENV_DIR=%~dp0sbv2_venv\"\r\n"
            "echo ============================================================\r\n"
            "echo  NekoStage Style-Bert-VITS2 独立虚拟环境安装向导\r\n"
            "echo  镜像加速: 清华 PyPI + HF-Mirror (不污染主程序环境)\r\n"
            "echo ============================================================\r\n"
            "if not exist \"%VENV_DIR%\\Scripts\\python.exe\" (\r\n"
            "  echo [1/4] 正在创建独立虚拟环境 sbv2_venv ...\r\n"
            f"  \"{sys.executable}\" -m venv \"%VENV_DIR%\"\r\n"
            "  if errorlevel 1 (\r\n"
            "    echo [错误] 虚拟环境创建失败，请检查 Python 安装。\r\n"
            "    pause\r\n"
            "    exit /b 1\r\n"
            "  )\r\n"
            ") else (\r\n"
            "  echo [1/4] 检测到已有 sbv2_venv，将直接复用并更新依赖。\r\n"
            ")\r\n"
            "set \"VENV_PY=%VENV_DIR%\\Scripts\\python.exe\"\r\n"
            "echo [2/4] 升级 pip 与预编译日语分词器 (pyopenjtalk-prebuilt)...\r\n"
            "\"%VENV_PY%\" -m pip install -U pip wheel setuptools\r\n"
            "\"%VENV_PY%\" -m pip install --prefer-binary -U pyopenjtalk-prebuilt\r\n"
            "echo [3/4] 安装本地推理服务依赖 (FastAPI / Uvicorn / SciPy)...\r\n"
            "\"%VENV_PY%\" -m pip install --prefer-binary -U fastapi uvicorn scipy numpy\r\n"
            "echo [4/4] 安装 style-bert-vits2 核心库...\r\n"
            "\"%VENV_PY%\" -m pip install --prefer-binary -U style-bert-vits2\r\n"
            "if errorlevel 1 (\r\n"
            "  echo [提示] 常规安装受阻，尝试跳过重复编译 pyopenjtalk 并补齐运行依赖...\r\n"
            "  \"%VENV_PY%\" -m pip install --prefer-binary --no-deps -U style-bert-vits2\r\n"
            "  \"%VENV_PY%\" -m pip install --prefer-binary -U torch torchaudio transformers loguru pydantic safetensors g2p-en pypinyin cn2an jieba num2words\r\n"
            ")\r\n"
            "echo.\r\n"
            "echo ============================================================\r\n"
            "echo  安装流程结束！\r\n"
            f"echo  1. 请将 SBV2 模型文件夹放入：{sbv2_dir}\r\n"
            "echo     （每个模型目录内需包含 config.json / style_vectors.npy / *.safetensors）\r\n"
            "echo  2. 回到 NekoStage「语音合成 TTS」点击「启动 SBV2 本地服务」即可！\r\n"
            "echo ============================================================\r\n"
            "pause\r\n"
        )
        install_cmd.write_text(install_content, encoding="utf-8")

        start_content = (
            "@echo off\r\n"
            "chcp 65001 >nul\r\n"
            "setlocal\r\n"
            "set \"HF_ENDPOINT=https://hf-mirror.com\"\r\n"
            "set \"VENV_PY=%~dp0sbv2_venv\\Scripts\\python.exe\"\r\n"
            "if not exist \"%VENV_PY%\" (\r\n"
            "  echo [错误] 尚未安装 SBV2 独立虚拟环境，请先在 NekoStage 点击「装 SBV2 依赖/分词器」。\r\n"
            "  pause\r\n"
            "  exit /b 1\r\n"
            ")\r\n"
            "echo [NekoStage] 正在启动本地 Style-Bert-VITS2 推理服务 (127.0.0.1:5000)...\r\n"
            "echo 首次发声时会自动经由 hf-mirror 下载对应语言的 BERT 分词模型，请保持窗口开启。\r\n"
            "\"%VENV_PY%\" \"%~dp0sbv2_server_entry.py\"\r\n"
            "pause\r\n"
        )
        start_cmd.write_text(start_content, encoding="utf-8")
        return install_cmd, start_cmd, venv_dir

    def _handle_tts_install_engine(self) -> None:
        try:
            body = self._read_json_body()
            engine = str(body.get("engine", "edge")).strip().lower()
            root, sbv2_dir, _ = self._ensure_tts_dirs()

            if engine == "edge":
                proc = subprocess.run(
                    [sys.executable, "-m", "pip", "install", "-U", "edge-tts", "-i", "https://pypi.tuna.tsinghua.edu.cn/simple"],
                    capture_output=True,
                    text=True,
                    timeout=180,
                )
                if proc.returncode == 0:
                    self._send_json(200, {"ok": True, "message": "Edge-TTS 安装成功，现在可以直接试听与朗读！"})
                else:
                    err = (proc.stderr or proc.stdout or "")[-260:].strip()
                    self._send_json(200, {"ok": False, "message": f"Edge-TTS 安装失败：{err}"})
                return

            if engine == "sbv2":
                install_cmd, start_cmd, _ = self._write_sbv2_helper_files(root, sbv2_dir)
                subprocess.Popen(
                    ["cmd", "/c", "start", "NekoStage SBV2 独立环境安装", str(install_cmd)],
                    cwd=str(root),
                )
                self._send_json(200, {
                    "ok": True,
                    "message": f"已弹出独立虚拟环境安装窗口（使用清华源 + HF-Mirror + 预编译分词器），同时生成了 {start_cmd.name}。",
                })
                return

            self._send_json(200, {"ok": False, "message": f"未知引擎类型：{engine}"})
        except Exception as exc:
            self._send_json(200, {"ok": False, "message": f"安装操作失败：{exc}"})

    def _handle_tts_start_sbv2(self) -> None:
        try:
            root, sbv2_dir, _ = self._ensure_tts_dirs()
            _, start_cmd, venv_dir = self._write_sbv2_helper_files(root, sbv2_dir)
            venv_py = venv_dir / "Scripts" / "python.exe"
            if not venv_py.exists():
                self._send_json(200, {
                    "ok": False,
                    "message": "尚未检测到独立环境 models/tts/sbv2_venv，请先点击「装 SBV2 依赖/分词器」完成安装。",
                })
                return
            subprocess.Popen(
                ["cmd", "/c", "start", "NekoStage SBV2 本地服务", str(start_cmd)],
                cwd=str(root),
            )
            self._send_json(200, {
                "ok": True,
                "url": "http://127.0.0.1:5000",
                "message": "已拉起本地 SBV2 推理服务窗口 (http://127.0.0.1:5000)，稍等几秒后即可试听！",
            })
        except Exception as exc:
            self._send_json(200, {"ok": False, "message": f"启动 SBV2 服务失败：{exc}"})

    def _handle_tts_synthesize(self) -> None:
        try:
            body = self._read_json_body()
            provider = str(body.get("provider", "off")).strip().lower()
            text = str(body.get("text", "")).strip()
            voice = str(body.get("voice", "zh-CN-XiaoyiNeural")).strip() or "zh-CN-XiaoyiNeural"
            url = str(body.get("url", "")).strip().rstrip("/")
            api_key = str(body.get("apiKey", "")).strip()
            rate = float(body.get("rate", 1.0) or 1.0)
            lang = str(body.get("lang", "auto")).strip().lower()

            if not text:
                self._send_json(400, {"ok": False, "message": "试听或朗读文本为空"})
                return

            if provider == "edge":
                try:
                    import edge_tts
                except ImportError:
                    self._send_json(400, {"ok": False, "message": "未安装 edge-tts，请先点击「一键安装 Edge-TTS」"})
                    return
                pct = int(round((rate - 1.0) * 100))
                rate_str = f"{pct:+d}%"
                with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
                    tmp_path = tmp.name
                try:
                    async def _run_edge() -> None:
                        comm = edge_tts.Communicate(text=text, voice=voice, rate=rate_str)
                        await comm.save(tmp_path)

                    asyncio.run(_run_edge())
                    audio_bytes = Path(tmp_path).read_bytes()
                    self._send_bytes(200, audio_bytes, "audio/mpeg")
                finally:
                    try:
                        os.remove(tmp_path)
                    except OSError:
                        pass
                return

            if provider == "sbv2":
                base = url or "http://127.0.0.1:5000"
                sbv2_lang = {"ja": "JP", "zh": "ZH", "en": "EN"}.get(lang, "JP")
                length = round(1.0 / max(0.5, min(2.0, rate)), 2)
                params = urllib.parse.urlencode({
                    "text": text,
                    "model_name": voice,
                    "language": sbv2_lang,
                    "length": str(length),
                })
                req = urllib.request.Request(f"{base}/voice?{params}", method="GET")
                with urllib.request.urlopen(req, timeout=45) as resp:
                    audio_bytes = resp.read()
                    ctype = resp.headers.get("Content-Type", "audio/wav")
                self._send_bytes(200, audio_bytes, ctype)
                return

            if provider == "openai":
                if not url:
                    self._send_json(400, {"ok": False, "message": "请填写 OpenAI 兼容 TTS 地址"})
                    return
                endpoint = url if url.endswith("/audio/speech") else f"{url}/audio/speech"
                payload = json.dumps({
                    "model": "tts-1",
                    "input": text,
                    "voice": voice or "alloy",
                    "speed": max(0.5, min(2.0, rate)),
                    "response_format": "mp3",
                }, ensure_ascii=False).encode("utf-8")
                headers = {"Content-Type": "application/json"}
                if api_key:
                    headers["Authorization"] = f"Bearer {api_key}"
                req = urllib.request.Request(endpoint, data=payload, headers=headers, method="POST")
                with urllib.request.urlopen(req, timeout=45) as resp:
                    audio_bytes = resp.read()
                    ctype = resp.headers.get("Content-Type", "audio/mpeg")
                self._send_bytes(200, audio_bytes, ctype)
                return

            if provider == "gptsovits":
                base = url or "http://127.0.0.1:9880"
                g_lang = {"ja": "ja", "zh": "zh", "en": "en", "ko": "ko"}.get(lang, "ja")
                params = urllib.parse.urlencode({"text": text, "text_lang": g_lang, "speed_factor": str(rate)})
                req = urllib.request.Request(f"{base}/tts?{params}", method="GET")
                with urllib.request.urlopen(req, timeout=45) as resp:
                    audio_bytes = resp.read()
                    ctype = resp.headers.get("Content-Type", "audio/wav")
                self._send_bytes(200, audio_bytes, ctype)
                return

            self._send_json(400, {"ok": False, "message": "当前语音引擎已关闭，请先选择一个语音引擎"})
        except Exception as exc:
            _append_app_log("error", "语音合成", f"TTS 合成失败：{type(exc).__name__}", str(exc))
            self._send_json(502, {"ok": False, "message": f"语音合成失败：{exc}"})

    def _handle_translate(self) -> None:
        try:
            body = self._read_json_body()
            text = str(body.get("text", "")).strip()
            target_lang = str(body.get("targetLang", "ja")).strip()
            base_url = str(body.get("baseUrl", "")).strip().rstrip("/")
            api_key = str(body.get("apiKey", "")).strip()
            model = str(body.get("model", "gpt-4o-mini")).strip()
            if not text or not base_url or not api_key:
                self._send_json(200, {"ok": False, "translated": text})
                return
            lang_map = {"ja": "自然口语化的动漫日语", "en": "自然口语化英语", "ko": "自然口语化韩语", "zh": "自然口语化中文"}
            lang_desc = lang_map.get(target_lang, target_lang)
            payload = json.dumps({
                "model": model,
                "messages": [
                    {"role": "system", "content": f"你是视觉小说台词配音翻译。只输出翻译后的{lang_desc}纯文本，不要任何解释、引号或括号动作描写。"},
                    {"role": "user", "content": text},
                ],
                "stream": False,
            }, ensure_ascii=False).encode("utf-8")
            req = urllib.request.Request(
                f"{base_url}/chat/completions",
                data=payload,
                headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            translated = (data.get("choices") or [{}])[0].get("message", {}).get("content", "").strip()
            self._send_json(200, {"ok": bool(translated), "translated": translated or text})
        except Exception:
            self._send_json(200, {"ok": False, "translated": ""})

    def _handle_image_generate(self) -> None:
        try:
            body = self._read_json_body()
            provider = str(body.get("provider", "off")).strip().lower()
            prompt = str(body.get("prompt", "")).strip()
            pos_prefix = str(body.get("posPrefix", "")).strip()
            neg_prompt = str(body.get("negPrompt", "")).strip()
            full_prompt = f"{pos_prefix} {prompt}".strip() if pos_prefix else prompt
            overrides = body.get("overrides") if isinstance(body.get("overrides"), dict) else {}

            if not full_prompt:
                self._send_json(200, {"ok": False, "message": "生图提示词为空"})
                return

            if provider == "comfyui":
                comfy_url = str(body.get("comfyUrl", "http://127.0.0.1:8188")).strip().rstrip("/")
                wf_raw = str(body.get("workflowJson", "")).strip()
                checkpoint = str(body.get("checkpoint", "")).strip()
                quality_preset = str(body.get("qualityPreset", "balanced")).strip().lower()
                kind = str(body.get("kind", "cg")).strip().lower()
                seed_val = int(overrides.get("seed") or random.randint(1, 2**31 - 1))

                if wf_raw:
                    workflow, wf_err = self._normalize_comfy_workflow_for_run(wf_raw, comfy_url)
                    if wf_err or not workflow:
                        self._send_json(200, {"ok": False, "message": wf_err or "自定义工作流解析失败"})
                        return
                    apply_user_size = bool(body.get("applySizeToWorkflow"))
                    req_w = overrides.get("width") or (body.get("width") if apply_user_size else None)
                    req_h = overrides.get("height") or (body.get("height") if apply_user_size else None)
                    self._inject_comfy_workflow_params(
                        workflow=workflow,
                        full_prompt=full_prompt,
                        neg_prompt=neg_prompt,
                        seed_val=seed_val,
                        overrides=overrides,
                        req_w=int(req_w) if req_w else None,
                        req_h=int(req_h) if req_h else None,
                    )
                else:
                    # 零门槛内置标准文生图工作流：无需手动导出 JSON
                    if not checkpoint:
                        try:
                            meta = self._comfyui_fetch_meta(comfy_url, timeout=4.0)
                            ckpts = meta.get("checkpoints") or []
                            if ckpts:
                                checkpoint = ckpts[0]
                        except Exception:
                            checkpoint = ""
                    if not checkpoint:
                        self._send_json(200, {
                            "ok": False,
                            "message": "ComfyUI 已连接但未检测到任何 Checkpoint 大模型。请将模型放入 ComfyUI/models/checkpoints 后点「一键扫描并拉取模型」，或展开「进阶：自定义工作流」导入自己的 JSON。",
                        })
                        return
                    q_map = {
                        "fast": (20, 6.5),
                        "balanced": (28, 7.0),
                        "fine": (36, 7.5),
                    }
                    base_steps, base_cfg = q_map.get(quality_preset, (28, 7.0))
                    default_w, default_h = (1152, 768) if kind == "bg" else (1024, 1024)
                    steps_val = int(overrides.get("steps") or base_steps)
                    cfg_val = float(overrides.get("cfg") or base_cfg)
                    width_val = int(overrides.get("width") or body.get("width") or default_w)
                    height_val = int(overrides.get("height") or body.get("height") or default_h)
                    workflow = self._build_builtin_comfy_workflow(
                        checkpoint=checkpoint,
                        pos_prompt=full_prompt,
                        neg_prompt=neg_prompt or "lowres, bad anatomy, bad hands, text, watermark, blurry",
                        width=width_val,
                        height=height_val,
                        steps=steps_val,
                        cfg=cfg_val,
                        seed=seed_val,
                    )

                client_id = f"nekostage_{random.randint(1000, 9999)}"
                queue_payload = json.dumps({"prompt": workflow, "client_id": client_id}).encode("utf-8")
                q_req = urllib.request.Request(
                    f"{comfy_url}/prompt",
                    data=queue_payload,
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                try:
                    with urllib.request.urlopen(q_req, timeout=20) as resp:
                        q_res = json.loads(resp.read().decode("utf-8", errors="replace"))
                except urllib.error.HTTPError as http_err:
                    err_body = http_err.read().decode("utf-8", errors="replace")[:320]
                    self._send_json(200, {
                        "ok": False,
                        "message": f"ComfyUI 拒绝了工作流（HTTP {http_err.code}）：请确认所选大模型或工作流节点完整。详情：{err_body}",
                    })
                    return
                prompt_id = q_res.get("prompt_id")
                if not prompt_id:
                    self._send_json(200, {"ok": False, "message": "ComfyUI 未返回任务 ID"})
                    return

                # 轮询等待出图（最多 150 秒，检测异常立刻返回）
                img_meta = None
                comfy_exec_err = ""
                deadline = time.time() + 150
                while time.time() < deadline:
                    time.sleep(1.0)
                    h_req = urllib.request.Request(f"{comfy_url}/history/{prompt_id}", method="GET")
                    with urllib.request.urlopen(h_req, timeout=15) as h_resp:
                        hist = json.loads(h_resp.read().decode("utf-8", errors="replace"))
                    entry = hist.get(prompt_id)
                    if entry:
                        st = entry.get("status") or {}
                        if st.get("status_str") == "error":
                            comfy_exec_err = "ComfyUI 执行该工作流时报错，请检查 ComfyUI 控制台（常见原因：模型与分辨率不匹配或显存不足）。"
                            break
                        if entry.get("outputs"):
                            for out in entry["outputs"].values():
                                imgs = out.get("images") or []
                                if imgs:
                                    img_meta = imgs[0]
                                    break
                    if img_meta:
                        break

                if comfy_exec_err:
                    self._send_json(200, {"ok": False, "message": comfy_exec_err})
                    return
                if not img_meta:
                    self._send_json(200, {"ok": False, "message": "ComfyUI 出图超时（超过 150 秒）"})
                    return

                view_qs = urllib.parse.urlencode({
                    "filename": img_meta.get("filename", ""),
                    "subfolder": img_meta.get("subfolder", ""),
                    "type": img_meta.get("type", "output"),
                })
                with urllib.request.urlopen(f"{comfy_url}/view?{view_qs}", timeout=30) as v_resp:
                    raw_img = v_resp.read()
                    mime = v_resp.headers.get("Content-Type", "image/png")
                b64 = base64.b64encode(raw_img).decode("ascii")
                self._send_json(200, {
                    "ok": True,
                    "dataUrl": f"data:{mime};base64,{b64}",
                    "provider": "comfyui",
                    "usedBuiltin": not bool(wf_raw),
                    "checkpoint": checkpoint,
                })
                return

            if provider == "openai_image":
                api_url = str(body.get("imgApiUrl", "")).strip().rstrip("/")
                api_key = str(body.get("imgApiKey", "")).strip()
                model = str(body.get("imgApiModel", "gpt-image-1")).strip() or "gpt-image-1"
                if overrides.get("size"):
                    size = str(overrides.get("size"))
                elif overrides.get("width") and overrides.get("height"):
                    ov_w = max(512, min(1920, (int(overrides["width"]) // 8) * 8))
                    ov_h = max(512, min(1920, (int(overrides["height"]) // 8) * 8))
                    size = f"{ov_w}x{ov_h}"
                elif body.get("size"):
                    size = str(body.get("size"))
                elif body.get("width") and body.get("height"):
                    b_w = max(512, min(1920, (int(body["width"]) // 8) * 8))
                    b_h = max(512, min(1920, (int(body["height"]) // 8) * 8))
                    size = f"{b_w}x{b_h}"
                else:
                    size = "1024x1024"
                if not api_url or not api_key:
                    self._send_json(200, {"ok": False, "message": "AI 绘图 API 地址或 Key 未填写"})
                    return
                endpoint = api_url if api_url.endswith("/images/generations") else f"{api_url}/images/generations"
                payload = json.dumps({
                    "model": model,
                    "prompt": full_prompt,
                    "n": 1,
                    "size": size,
                }, ensure_ascii=False).encode("utf-8")
                req = urllib.request.Request(
                    endpoint,
                    data=payload,
                    headers={"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=90) as resp:
                    data = json.loads(resp.read().decode("utf-8", errors="replace"))
                first = (data.get("data") or [{}])[0]
                if first.get("b64_json"):
                    self._send_json(200, {
                        "ok": True,
                        "dataUrl": f"data:image/png;base64,{first['b64_json']}",
                        "provider": "openai_image",
                    })
                    return
                if first.get("url"):
                    with urllib.request.urlopen(first["url"], timeout=45) as img_resp:
                        raw_img = img_resp.read()
                        mime = img_resp.headers.get("Content-Type", "image/png")
                    b64 = base64.b64encode(raw_img).decode("ascii")
                    self._send_json(200, {"ok": True, "dataUrl": f"data:{mime};base64,{b64}", "provider": "openai_image"})
                    return
                self._send_json(200, {"ok": False, "message": "绘图接口未返回图片数据"})
                return

            self._send_json(200, {"ok": False, "message": "当前绘画引擎已关闭，请在「系统设置 → 绘画引擎」启用。"})
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="replace")[:320]
            _append_app_log("error", "绘画引擎", f"绘图接口返回 HTTP {exc.code}", err_body or str(exc))
            self._send_json(200, {"ok": False, "message": f"绘图接口 HTTP {exc.code}: {err_body}"})
        except Exception as exc:
            _append_app_log("error", "绘画引擎", f"生图异常：{type(exc).__name__}", str(exc))
            self._send_json(200, {"ok": False, "message": f"生图失败：{exc}"})

    def _safe_resolve_workdir(self, workdir: str, rel_path: str = "") -> Path:
        root = Path(workdir).resolve() if workdir else AGENT_OUTPUTS_DIR.resolve()
        root.mkdir(parents=True, exist_ok=True)
        if not rel_path:
            return root
        cleaned = str(rel_path).strip().lstrip("/\\")
        target = (root / cleaned).resolve()
        try:
            target.relative_to(root)
        except ValueError:
            raise ValueError("路径超出白名单工作目录范围")
        return target

    def _set_windows_clipboard(self, text: str) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        CF_UNICODETEXT = 13
        GMEM_MOVEABLE = 0x0002
        kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalFree.argtypes = [wintypes.HGLOBAL]
        user32.OpenClipboard.argtypes = [wintypes.HWND]
        user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
        user32.SetClipboardData.restype = wintypes.HANDLE

        data = text.encode("utf-16-le") + b"\x00\x00"
        opened = False
        for _ in range(8):
            if user32.OpenClipboard(None):
                opened = True
                break
            time.sleep(0.02)
        if not opened:
            raise RuntimeError("系统剪贴板正被占用")
        hmem = None
        try:
            user32.EmptyClipboard()
            hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
            if not hmem:
                raise MemoryError("GlobalAlloc failed")
            ptr = kernel32.GlobalLock(hmem)
            if not ptr:
                raise MemoryError("GlobalLock failed")
            try:
                ctypes.memmove(ptr, data, len(data))
            finally:
                kernel32.GlobalUnlock(hmem)
            if not user32.SetClipboardData(CF_UNICODETEXT, hmem):
                raise RuntimeError("SetClipboardData failed")
            hmem = None  # 所有权已移交系统剪贴板
        finally:
            if hmem:
                kernel32.GlobalFree(hmem)
            user32.CloseClipboard()

    def _get_windows_clipboard(self) -> str:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        CF_UNICODETEXT = 13
        user32.OpenClipboard.argtypes = [wintypes.HWND]
        user32.GetClipboardData.argtypes = [wintypes.UINT]
        user32.GetClipboardData.restype = wintypes.HANDLE
        kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
        if not user32.IsClipboardFormatAvailable(CF_UNICODETEXT):
            return ""
        if not user32.OpenClipboard(None):
            return ""
        try:
            hdata = user32.GetClipboardData(CF_UNICODETEXT)
            if not hdata:
                return ""
            ptr = kernel32.GlobalLock(hdata)
            if not ptr:
                return ""
            try:
                return ctypes.wstring_at(ptr)
            finally:
                kernel32.GlobalUnlock(hdata)
        finally:
            user32.CloseClipboard()

    def _encode_rgb_png(self, rgb_rows: list[bytes], width: int, height: int) -> bytes:
        def _chunk(tag: bytes, data: bytes) -> bytes:
            crc = zlib.crc32(tag + data) & 0xFFFFFFFF
            return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

        raw = b"".join(b"\x00" + row for row in rgb_rows)
        ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
        return (
            b"\x89PNG\r\n\x1a\n"
            + _chunk(b"IHDR", ihdr)
            + _chunk(b"IDAT", zlib.compress(raw, level=6))
            + _chunk(b"IEND", b"")
        )

    def _capture_screen_png_win32(self, x: int, y: int, w: int, h: int, max_width: int = 1440) -> tuple[bytes, int, int]:
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        user32.GetDC.argtypes = [wintypes.HWND]
        user32.GetDC.restype = wintypes.HDC
        user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
        user32.ReleaseDC.restype = ctypes.c_int
        gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
        gdi32.CreateCompatibleDC.restype = wintypes.HDC
        gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HDC, ctypes.c_int, ctypes.c_int]
        gdi32.CreateCompatibleBitmap.restype = wintypes.HBITMAP
        gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
        gdi32.SelectObject.restype = wintypes.HGDIOBJ
        gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
        gdi32.DeleteDC.argtypes = [wintypes.HDC]
        gdi32.SetStretchBltMode.argtypes = [wintypes.HDC, ctypes.c_int]
        gdi32.StretchBlt.argtypes = [
            wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
        ]
        gdi32.BitBlt.argtypes = [
            wintypes.HDC, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
            wintypes.HDC, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
        ]
        gdi32.GetDIBits.argtypes = [
            wintypes.HDC, wintypes.HBITMAP, wintypes.UINT, wintypes.UINT,
            ctypes.c_void_p, ctypes.c_void_p, wintypes.UINT,
        ]

        SRCCOPY = 0x00CC0020
        CAPTUREBLT = 0x40000000
        HALFTONE = 4
        BI_RGB = 0
        DIB_RGB_COLORS = 0

        out_w, out_h = w, h
        if w > max_width and w > 0:
            out_w = max_width
            out_h = max(1, int(round(h * (max_width / float(w)))))

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        hdc_scr = user32.GetDC(None)
        if not hdc_scr:
            raise RuntimeError("无法获取桌面显存上下文（可能处于锁屏或无桌面会话）")
        hdc_mem = gdi32.CreateCompatibleDC(hdc_scr)
        hbmp = gdi32.CreateCompatibleBitmap(hdc_scr, out_w, out_h)
        if not hdc_mem or not hbmp:
            if hbmp:
                gdi32.DeleteObject(hbmp)
            if hdc_mem:
                gdi32.DeleteDC(hdc_mem)
            user32.ReleaseDC(None, hdc_scr)
            raise RuntimeError("创建兼容位图失败")

        old_obj = gdi32.SelectObject(hdc_mem, hbmp)
        try:
            if out_w != w or out_h != h:
                gdi32.SetStretchBltMode(hdc_mem, HALFTONE)
                ok = gdi32.StretchBlt(hdc_mem, 0, 0, out_w, out_h, hdc_scr, x, y, w, h, SRCCOPY | CAPTUREBLT)
                if not ok:
                    ok = gdi32.StretchBlt(hdc_mem, 0, 0, out_w, out_h, hdc_scr, x, y, w, h, SRCCOPY)
            else:
                ok = gdi32.BitBlt(hdc_mem, 0, 0, out_w, out_h, hdc_scr, x, y, SRCCOPY | CAPTUREBLT)
                if not ok:
                    ok = gdi32.BitBlt(hdc_mem, 0, 0, out_w, out_h, hdc_scr, x, y, SRCCOPY)
            if not ok:
                raise RuntimeError("桌面画面拷贝失败（当前可能处于锁屏、无桌面会话或 UAC 安全桌面）")

            bmi = BITMAPINFOHEADER()
            bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
            bmi.biWidth = out_w
            bmi.biHeight = -out_h  # top-down DIB
            bmi.biPlanes = 1
            bmi.biBitCount = 24
            bmi.biCompression = BI_RGB
            stride = ((out_w * 3 + 3) & ~3)
            buf = ctypes.create_string_buffer(stride * out_h)
            lines = gdi32.GetDIBits(hdc_mem, hbmp, 0, out_h, buf, ctypes.byref(bmi), DIB_RGB_COLORS)
            if lines <= 0:
                raise RuntimeError("读取位图像素失败")

            raw = buf.raw
            rgb_rows = []
            row_len = out_w * 3
            for row_i in range(out_h):
                off = row_i * stride
                bgr = raw[off: off + row_len]
                # BGR -> RGB 切片互换（纯 C 级切片，极快）
                rgb = bytearray(row_len)
                rgb[0::3] = bgr[2::3]
                rgb[1::3] = bgr[1::3]
                rgb[2::3] = bgr[0::3]
                rgb_rows.append(bytes(rgb))
            return self._encode_rgb_png(rgb_rows, out_w, out_h), out_w, out_h
        finally:
            gdi32.SelectObject(hdc_mem, old_obj)
            gdi32.DeleteObject(hbmp)
            gdi32.DeleteDC(hdc_mem)
            user32.ReleaseDC(None, hdc_scr)

    def _handle_clipboard_copy(self) -> None:
        try:
            body = self._read_json_body()
            text = str(body.get("text", ""))
            if not text:
                self._send_json(200, {"ok": False, "error": "复制内容为空"})
                return
            self._set_windows_clipboard(text)
            self._send_json(200, {"ok": True, "length": len(text)})
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"写入系统剪贴板失败：{exc}"})

    def _extract_docx_text(self, raw_bytes: bytes) -> str:
        import io
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            if "word/document.xml" not in zf.namelist():
                return ""
            root = ET.fromstring(zf.read("word/document.xml"))
            paras = []
            for p in root.iter():
                if p.tag.endswith("}p"):
                    texts = [t.text for t in p.iter() if t.tag.endswith("}t") and t.text]
                    if texts:
                        paras.append("".join(texts))
            return "\n".join(paras)

    def _extract_xlsx_text(self, raw_bytes: bytes) -> str:
        import io
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            shared = []
            if "xl/sharedStrings.xml" in zf.namelist():
                sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in sroot.iter():
                    if si.tag.endswith("}si"):
                        shared.append("".join(t.text or "" for t in si.iter() if t.tag.endswith("}t")))
            sheets = sorted(n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml"))
            out_lines = []
            for sname in sheets[:4]:
                out_lines.append(f"--- {Path(sname).stem} ---")
                root = ET.fromstring(zf.read(sname))
                for row in root.iter():
                    if not row.tag.endswith("}row"):
                        continue
                    vals = []
                    for c in row:
                        if not c.tag.endswith("}c"):
                            continue
                        ctype = c.attrib.get("t", "")
                        vnode = next((ch for ch in c if ch.tag.endswith("}v")), None)
                        if vnode is None or vnode.text is None:
                            is_node = next((ch for ch in c if ch.tag.endswith("}is")), None)
                            if is_node is not None:
                                vals.append("".join(t.text or "" for t in is_node.iter() if t.tag.endswith("}t")))
                            continue
                        val = vnode.text
                        if ctype == "s":
                            idx = int(val) if val.isdigit() else -1
                            vals.append(shared[idx] if 0 <= idx < len(shared) else val)
                        else:
                            vals.append(val)
                    if vals:
                        out_lines.append("\t".join(vals))
                    if len(out_lines) >= 180:
                        break
            return "\n".join(out_lines)

    def _extract_pptx_text(self, raw_bytes: bytes) -> str:
        import io
        with zipfile.ZipFile(io.BytesIO(raw_bytes)) as zf:
            slides = sorted(n for n in zf.namelist() if n.startswith("ppt/slides/slide") and n.endswith(".xml"))
            blocks = []
            for idx, sname in enumerate(slides[:30], 1):
                root = ET.fromstring(zf.read(sname))
                texts = [t.text.strip() for t in root.iter() if t.tag.endswith("}t") and t.text and t.text.strip()]
                if texts:
                    blocks.append(f"[Slide {idx}] " + " ".join(texts))
            return "\n".join(blocks)

    def _extract_pdf_text(self, raw_bytes: bytes) -> tuple[str, int]:
        page_count = len(re.findall(rb"/Type\s*/Page\b", raw_bytes))
        chunks: list[str] = []
        # 解析 FlateDecode 流与直接文本流中的 Tj/TJ 字串
        streams = [raw_bytes]
        for m in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", raw_bytes, re.S):
            blob = m.group(1)
            try:
                streams.append(zlib.decompress(blob))
            except Exception:
                pass
        for st in streams:
            for tm in re.finditer(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*Tj", st):
                try:
                    raw_s = tm.group(1).replace(rb"\(", b"(").replace(rb"\)", b")").replace(rb"\\", b"\\")
                    txt = raw_s.decode("utf-8", errors="ignore").strip()
                    if len(txt) >= 2:
                        chunks.append(txt)
                except Exception:
                    pass
            for arr in re.finditer(rb"\[(.*?)\]\s*TJ", st, re.S):
                parts = []
                for sm in re.finditer(rb"\(([^()\\]*(?:\\.[^()\\]*)*)\)", arr.group(1)):
                    raw_s = sm.group(1).replace(rb"\(", b"(").replace(rb"\)", b")").replace(rb"\\", b"\\")
                    parts.append(raw_s.decode("utf-8", errors="ignore"))
                joined = "".join(parts).strip()
                if len(joined) >= 2:
                    chunks.append(joined)
        text = "\n".join(chunks)
        text = re.sub(r"\n{3,}", "\n\n", text).strip()
        return text, max(page_count, 1 if raw_bytes.startswith(b"%PDF") else 0)

    def _handle_files_inspect(self) -> None:
        try:
            body = self._read_json_body()
            raw_name = str(body.get("name") or "attachment.bin").strip()
            safe_base = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", Path(raw_name).name).strip() or "attachment.bin"
            mime = str(body.get("mime") or "").strip().lower()
            b64_data = str(body.get("dataBase64") or "").strip()
            if "," in b64_data and b64_data.lower().startswith("data:"):
                b64_data = b64_data.split(",", 1)[1]
            if not b64_data:
                self._send_json(200, {"ok": False, "error": "文件内容为空"})
                return
            raw_bytes = base64.b64decode(b64_data)
            if len(raw_bytes) > 64 * 1024 * 1024:
                self._send_json(200, {"ok": False, "error": "单个文件超过 64MB 上限"})
                return

            UPLOADS_DATA_DIR.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d_%H%M%S")
            short_hash = hashlib.sha1(raw_bytes[:65536]).hexdigest()[:8]
            ext = Path(safe_base).suffix.lower()
            stem = Path(safe_base).stem[:48] or "file"
            saved_name = f"{stamp}_{short_hash}_{stem}{ext}"
            saved_path = (UPLOADS_DATA_DIR / saved_name).resolve()
            saved_path.write_bytes(raw_bytes)
            rel_url = f"/data/uploads/{urllib.parse.quote(saved_name)}"

            kind = "file"
            text_preview = ""
            page_count = 0
            line_count = 0
            truncated = False

            image_exts = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".avif"}
            video_exts = {".mp4", ".webm", ".mov", ".mkv", ".avi", ".m4v"}
            audio_exts = {".mp3", ".wav", ".ogg", ".m4a", ".flac", ".aac", ".opus"}
            text_exts = {
                ".txt", ".md", ".markdown", ".json", ".jsonl", ".csv", ".tsv", ".xml", ".yaml", ".yml",
                ".ini", ".cfg", ".toml", ".env", ".log", ".sql", ".py", ".js", ".mjs", ".cjs", ".ts",
                ".tsx", ".jsx", ".html", ".htm", ".css", ".scss", ".less", ".vue", ".svelte", ".c",
                ".cc", ".cpp", ".h", ".hpp", ".cs", ".java", ".kt", ".go", ".rs", ".rb", ".php", ".sh",
                ".ps1", ".bat", ".cmd", ".srt", ".vtt", ".lrc", ".ass",
            }

            if mime.startswith("image/") or ext in image_exts:
                kind = "image"
            elif mime.startswith("video/") or ext in video_exts:
                kind = "video"
            elif mime.startswith("audio/") or ext in audio_exts:
                kind = "audio"
            elif ext == ".docx":
                kind = "document"
                try:
                    text_preview = self._extract_docx_text(raw_bytes)
                except Exception as exc:
                    text_preview = f"（DOCX 解析提示：{exc}）"
            elif ext == ".xlsx":
                kind = "document"
                try:
                    text_preview = self._extract_xlsx_text(raw_bytes)
                except Exception as exc:
                    text_preview = f"（XLSX 解析提示：{exc}）"
            elif ext == ".pptx":
                kind = "document"
                try:
                    text_preview = self._extract_pptx_text(raw_bytes)
                except Exception as exc:
                    text_preview = f"（PPTX 解析提示：{exc}）"
            elif ext == ".pdf" or mime == "application/pdf":
                kind = "document"
                try:
                    text_preview, page_count = self._extract_pdf_text(raw_bytes)
                    if not text_preview:
                        text_preview = f"（该 PDF 共约 {page_count or '?'} 页，可能为扫描件或含特殊字体编码，未提取到纯文本）"
                except Exception as exc:
                    text_preview = f"（PDF 解析提示：{exc}）"
            elif mime.startswith("text/") or ext in text_exts:
                kind = "document"
                decoded = ""
                for enc in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
                    try:
                        decoded = raw_bytes.decode(enc)
                        break
                    except Exception:
                        continue
                text_preview = decoded
            else:
                # 尝试检测是否为无后缀纯文本
                sample = raw_bytes[:4096]
                if sample and b"\x00" not in sample:
                    try:
                        text_preview = raw_bytes.decode("utf-8")
                        kind = "document"
                    except Exception:
                        kind = "file"

            if text_preview:
                line_count = text_preview.count("\n") + 1
                if len(text_preview) > 12000:
                    text_preview = text_preview[:12000]
                    truncated = True

            self._send_json(200, {
                "ok": True,
                "kind": kind,
                "name": safe_base,
                "ext": ext,
                "mime": mime or (mimetypes.guess_type(safe_base)[0] or "application/octet-stream"),
                "size": len(raw_bytes),
                "savedPath": str(saved_path),
                "url": rel_url,
                "textPreview": text_preview,
                "truncated": truncated,
                "lineCount": line_count,
                "pageCount": page_count,
            })
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"解析附件失败：{exc}"})

    def _handle_files_open(self) -> None:
        try:
            body = self._read_json_body()
            raw_path = str(body.get("path") or "").strip()
            reveal = bool(body.get("reveal", False))
            if not raw_path:
                self._send_json(200, {"ok": False, "error": "路径为空"})
                return
            p = Path(raw_path).resolve()
            if not p.exists():
                self._send_json(200, {"ok": False, "error": f"路径不存在：{p}"})
                return
            if reveal:
                if p.is_dir():
                    subprocess.Popen(["explorer", str(p)])
                else:
                    subprocess.Popen(["explorer", f"/select,{str(p)}"])
            else:
                os.startfile(str(p))
            self._send_json(200, {"ok": True, "path": str(p)})
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"打开失败：{exc}"})

    def _handle_asr_transcribe(self) -> None:
        """代理 OpenAI / 本地 Whisper 兼容的 /audio/transcriptions 语音识别接口。"""
        try:
            body = self._read_json_body()
            raw_b64 = str(body.get("audioBase64") or "").strip()
            mime_type = str(body.get("mimeType") or "audio/webm").split(";", 1)[0].strip().lower()
            filename = str(body.get("filename") or "").strip()
            base_url = str(body.get("baseUrl") or "").strip().rstrip("/")
            api_key = str(body.get("apiKey") or "").strip()
            model = str(body.get("model") or "whisper-1").strip() or "whisper-1"
            language = str(body.get("language") or "").strip()
            prompt_hint = str(body.get("prompt") or "").strip()

            if not raw_b64:
                self._send_json(200, {"ok": False, "error": "未收到录音音频数据"})
                return
            if not base_url:
                self._send_json(200, {"ok": False, "error": "未配置 Whisper 接口地址（Base URL）"})
                return

            if raw_b64.startswith("data:") and "," in raw_b64:
                header, raw_b64 = raw_b64.split(",", 1)
                m_head = re.match(r"data:([^;]+)", header, re.I)
                if m_head:
                    mime_type = m_head.group(1).strip().lower()

            try:
                audio_bytes = base64.b64decode(raw_b64)
            except Exception as exc:
                self._send_json(200, {"ok": False, "error": f"录音音频解码失败：{exc}"})
                return

            if len(audio_bytes) < 64:
                self._send_json(200, {"ok": False, "error": "录音内容过短，未检测到有效语音"})
                return

            ext_map = {
                "audio/webm": ".webm",
                "audio/ogg": ".ogg",
                "audio/wav": ".wav",
                "audio/x-wav": ".wav",
                "audio/mpeg": ".mp3",
                "audio/mp3": ".mp3",
                "audio/mp4": ".m4a",
                "audio/x-m4a": ".m4a",
                "audio/flac": ".flac",
            }
            ext = ext_map.get(mime_type, ".webm")
            if not filename:
                filename = f"speech{ext}"
            elif "." not in filename:
                filename = f"{filename}{ext}"

            # 统一拼接 endpoint：允许用户填完整 /audio/transcriptions 或仅填 /v1 根路径
            low_u = base_url.lower()
            if low_u.endswith("/audio/transcriptions") or low_u.endswith("/inference"):
                endpoint = base_url
            else:
                endpoint = f"{base_url}/audio/transcriptions"

            # 语言码规范化（zh-CN -> zh, ja-JP -> ja, auto -> 不传）
            iso_lang = ""
            if language and language.lower() != "auto":
                iso_lang = language.split("-", 1)[0].split("_", 1)[0].strip().lower()

            boundary = f"----NekoStageASR{int(time.time() * 1000)}{random.randint(1000, 9999)}"
            parts: list[bytes] = []

            def _add_field(name: str, value: str) -> None:
                parts.append(
                    (
                        f"--{boundary}\r\n"
                        f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                        f"{value}\r\n"
                    ).encode("utf-8")
                )

            _add_field("model", model)
            _add_field("response_format", "json")
            if iso_lang:
                _add_field("language", iso_lang)
            if prompt_hint:
                _add_field("prompt", prompt_hint[:240])

            parts.append(
                (
                    f"--{boundary}\r\n"
                    f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
                    f"Content-Type: {mime_type or 'audio/webm'}\r\n\r\n"
                ).encode("utf-8")
                + audio_bytes
                + b"\r\n"
            )
            parts.append(f"--{boundary}--\r\n".encode("utf-8"))
            payload_bytes = b"".join(parts)

            headers = {
                "Content-Type": f"multipart/form-data; boundary={boundary}",
                "Accept": "application/json",
            }
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"

            req = urllib.request.Request(endpoint, data=payload_bytes, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=45) as resp:
                resp_raw = resp.read().decode("utf-8", errors="replace").strip()

            text_out = ""
            try:
                parsed = json.loads(resp_raw)
                if isinstance(parsed, dict):
                    text_out = str(parsed.get("text") or parsed.get("transcript") or "").strip()
                elif isinstance(parsed, str):
                    text_out = parsed.strip()
            except Exception:
                text_out = resp_raw

            self._send_json(200, {"ok": True, "text": text_out, "endpoint": endpoint})
        except urllib.error.HTTPError as exc:
            err_body = ""
            try:
                err_body = exc.read().decode("utf-8", errors="replace")[:320]
            except Exception:
                pass
            _append_app_log("error", "语音识别", f"Whisper 返回 HTTP {exc.code}", err_body or str(exc.reason))
            self._send_json(200, {"ok": False, "error": f"Whisper 接口返回 HTTP {exc.code}：{err_body or exc.reason}"})
        except urllib.error.URLError as exc:
            _append_app_log("error", "语音识别", "无法连接 Whisper 服务", str(exc.reason))
            self._send_json(200, {"ok": False, "error": f"无法连接 Whisper 语音识别服务：{exc.reason}"})
        except Exception as exc:
            _append_app_log("error", "语音识别", f"语音识别失败：{type(exc).__name__}", str(exc))
            self._send_json(200, {"ok": False, "error": f"语音识别失败：{exc}"})

    def _handle_agent_exec(self) -> None:
        try:
            body = self._read_json_body()
            action = str(body.get("action", "")).strip().lower()
            params = body.get("params") if isinstance(body.get("params"), dict) else {}
            workdir = str(body.get("workdir", "")).strip()

            if action == "observe":
                user32 = ctypes.windll.user32
                user32.GetForegroundWindow.restype = wintypes.HWND
                user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
                fg_hwnd = user32.GetForegroundWindow()
                buf = ctypes.create_unicode_buffer(512)
                user32.GetWindowTextW(fg_hwnd, buf, 512)
                fg_title = buf.value.strip()

                fg_proc = ""
                try:
                    pid = wintypes.DWORD(0)
                    user32.GetWindowThreadProcessId(fg_hwnd, ctypes.byref(pid))
                    if pid.value:
                        kernel32 = ctypes.windll.kernel32
                        hproc = kernel32.OpenProcess(0x1000, False, pid.value)
                        if hproc:
                            try:
                                pbuf = ctypes.create_unicode_buffer(512)
                                sz = wintypes.DWORD(512)
                                if kernel32.QueryFullProcessImageNameW(hproc, 0, pbuf, ctypes.byref(sz)):
                                    fg_proc = Path(pbuf.value).stem
                            finally:
                                kernel32.CloseHandle(hproc)
                except Exception:
                    pass

                windows_list: list[str] = []
                try:
                    enum_proc_t = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

                    def _enum_cb(hwnd, _lparam):
                        if user32.IsWindowVisible(hwnd) and len(windows_list) < 8:
                            length = user32.GetWindowTextLengthW(hwnd)
                            if length > 0:
                                wbuf = ctypes.create_unicode_buffer(min(length + 1, 256))
                                user32.GetWindowTextW(hwnd, wbuf, len(wbuf))
                                wt = wbuf.value.strip()
                                if wt and wt not in windows_list:
                                    windows_list.append(wt)
                        return True

                    user32.EnumWindows(enum_proc_t(_enum_cb), 0)
                except Exception:
                    pass

                clip = ""
                try:
                    clip = self._get_windows_clipboard().strip()[:600]
                except Exception:
                    pass

                now_str = time.strftime("%Y-%m-%d %H:%M:%S")
                win_str = " / ".join(windows_list) if windows_list else "（无）"
                fg_disp = f"{fg_title or '（未知）'}" + (f" ({fg_proc}.exe)" if fg_proc else "")
                self._send_json(200, {
                    "ok": True,
                    "foregroundTitle": fg_title,
                    "foregroundProcess": fg_proc,
                    "windows": windows_list,
                    "clipboard": clip,
                    "summary": f"当前时间：{now_str}\n焦点窗口：{fg_disp}\n桌面可见窗口：{win_str}\n剪贴板：{clip or '（空）'}",
                })
                return

            if action == "screen":
                cap_mode = str(params.get("mode") or params.get("path") or "full").strip().lower()
                if cap_mode not in ("full", "window"):
                    cap_mode = "full"
                user32 = ctypes.windll.user32
                user32.GetForegroundWindow.restype = wintypes.HWND
                user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
                user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
                fg_hwnd = user32.GetForegroundWindow()
                tbuf = ctypes.create_unicode_buffer(256)
                user32.GetWindowTextW(fg_hwnd, tbuf, 256)
                win_title = tbuf.value.strip()

                scr_w = int(user32.GetSystemMetrics(0)) or 1920
                scr_h = int(user32.GetSystemMetrics(1)) or 1080
                cap_x, cap_y, cap_w, cap_h = 0, 0, scr_w, scr_h
                if cap_mode == "window" and fg_hwnd:
                    rc = wintypes.RECT()
                    if user32.GetWindowRect(fg_hwnd, ctypes.byref(rc)):
                        rw = rc.right - rc.left
                        rh = rc.bottom - rc.top
                        if rw >= 200 and rh >= 140:
                            cap_x = max(0, rc.left)
                            cap_y = max(0, rc.top)
                            cap_w = min(scr_w - cap_x, rw)
                            cap_h = min(scr_h - cap_y, rh)

                png_bytes, w_px, h_px = self._capture_screen_png_win32(cap_x, cap_y, cap_w, cap_h, max_width=1440)
                UPLOADS_DATA_DIR.mkdir(parents=True, exist_ok=True)
                latest_path = (UPLOADS_DATA_DIR / f"screen_{int(time.time())}.png").resolve()
                latest_path.write_bytes(png_bytes)
                b64 = base64.b64encode(png_bytes).decode("ascii")
                mode_cn = "当前焦点窗口" if cap_mode == "window" else "主屏幕全屏"
                self._send_json(200, {
                    "ok": True,
                    "dataUrl": f"data:image/png;base64,{b64}",
                    "savedPath": str(latest_path),
                    "url": f"/data/uploads/{urllib.parse.quote(latest_path.name)}",
                    "width": w_px,
                    "height": h_px,
                    "windowTitle": win_title,
                    "summary": f"已截取{mode_cn}（{w_px}×{h_px}，焦点窗口：{win_title or '桌面'}）。",
                })
                return

            if action == "set_clipboard":
                val = str(params.get("text") or params.get("path") or "")
                self._set_windows_clipboard(val)
                self._send_json(200, {"ok": True, "summary": f"已写入剪贴板（{len(val)} 字）。"})
                return

            if action == "open":
                target = str(params.get("target", "")).strip()
                if not target:
                    self._send_json(200, {"ok": False, "summary": "缺少要打开的网址或程序路径"})
                    return
                os.startfile(target)
                self._send_json(200, {"ok": True, "summary": f"已打开：{target}"})
                return

            if action == "open_dir":
                rel = str(params.get("path", "")).strip()
                fp = self._safe_resolve_workdir(workdir, rel)
                if fp.is_file():
                    subprocess.Popen(["explorer", f"/select,{str(fp)}"])
                else:
                    subprocess.Popen(["explorer", str(fp)])
                self._send_json(200, {"ok": True, "savedPath": str(fp), "summary": f"已在资源管理器中打开：{fp}"})
                return

            if action == "list_dir":
                rel = str(params.get("path", "")).strip()
                folder = self._safe_resolve_workdir(workdir, rel)
                items = [f"{'[目录]' if p.is_dir() else '[文件]'} {p.name}" for p in sorted(folder.iterdir())[:80]]
                self._send_json(200, {"ok": True, "workdir": str(folder), "summary": f"目录 {folder} 内容：\n" + ("\n".join(items) or "（空）")})
                return

            if action == "search_files":
                keyword = str(params.get("query") or params.get("path") or "").strip().lower()
                if not keyword:
                    self._send_json(200, {"ok": False, "summary": "搜索关键词为空"})
                    return
                root = self._safe_resolve_workdir(workdir, "")
                hits = []
                for p in root.rglob("*"):
                    if len(hits) >= 40:
                        break
                    rel_s = str(p.relative_to(root))
                    if keyword in p.name.lower():
                        hits.append(f"[匹配名] {rel_s}")
                        continue
                    if p.is_file() and p.stat().st_size <= 256 * 1024 and p.suffix.lower() in {".txt", ".md", ".json", ".py", ".js", ".ts", ".html", ".css", ".csv", ".log"}:
                        try:
                            txt = p.read_text(encoding="utf-8", errors="ignore")
                            idx = txt.lower().find(keyword)
                            if idx >= 0:
                                snippet = txt[max(0, idx - 24): idx + 72].replace("\n", " ")
                                hits.append(f"[内容] {rel_s}: …{snippet}…")
                        except Exception:
                            pass
                self._send_json(200, {"ok": True, "summary": f"在 {root} 搜索「{keyword}」命中 {len(hits)} 项：\n" + ("\n".join(hits) or "（无匹配）")})
                return

            if action == "read_file":
                rel = str(params.get("path", "")).strip()
                fp = self._safe_resolve_workdir(workdir, rel)
                content = fp.read_text(encoding="utf-8", errors="replace")[:6000]
                self._send_json(200, {"ok": True, "savedPath": str(fp), "summary": f"文件 {fp.name} 内容：\n{content}"})
                return

            if action == "write_file":
                rel = str(params.get("path", "")).strip()
                if not rel:
                    rel = f"ai_output_{time.strftime('%Y%m%d_%H%M%S')}.md"
                content = str(params.get("content", ""))
                fp = self._safe_resolve_workdir(workdir, rel)
                fp.parent.mkdir(parents=True, exist_ok=True)
                fp.write_text(content, encoding="utf-8")
                self._send_json(200, {
                    "ok": True,
                    "savedPath": str(fp),
                    "relPath": rel,
                    "bytes": len(content.encode("utf-8")),
                    "summary": f"已将文件保存到电脑：{fp}（{len(content)} 字）",
                })
                return

            if action == "append_file":
                rel = str(params.get("path", "")).strip()
                if not rel:
                    rel = f"ai_notes_{time.strftime('%Y%m%d')}.md"
                content = str(params.get("content", ""))
                fp = self._safe_resolve_workdir(workdir, rel)
                fp.parent.mkdir(parents=True, exist_ok=True)
                with fp.open("a", encoding="utf-8") as fh:
                    if fp.stat().st_size > 0 and not content.startswith("\n"):
                        fh.write("\n")
                    fh.write(content)
                self._send_json(200, {
                    "ok": True,
                    "savedPath": str(fp),
                    "relPath": rel,
                    "bytes": len(content.encode("utf-8")),
                    "summary": f"已追加内容到文件：{fp}",
                })
                return

            if action == "shell":
                cmd = str(params.get("command", "")).strip()
                if not cmd:
                    self._send_json(200, {"ok": False, "summary": "命令为空"})
                    return
                cwd_path = self._safe_resolve_workdir(workdir, "")
                proc = subprocess.run(
                    ["powershell", "-NoProfile", "-Command", cmd],
                    cwd=str(cwd_path),
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    errors="replace",
                    timeout=18,
                )
                out = (proc.stdout or "").strip()
                err = (proc.stderr or "").strip()
                merged = (out + ("\n[stderr] " + err if err else "")).strip()[:2400]
                self._send_json(200, {
                    "ok": proc.returncode == 0,
                    "summary": f"命令退出码 {proc.returncode}：\n{merged or '（无输出）'}",
                })
                return

            self._send_json(200, {"ok": False, "summary": f"不支持的操作：{action}"})
        except Exception as exc:
            self._send_json(200, {"ok": False, "summary": f"执行失败：{exc}"})

    def _handle_web_search(self) -> None:
        try:
            import re as _re
            body = self._read_json_body()
            query = str(body.get("query", "")).strip()
            if not query:
                self._send_json(200, {"ok": False, "summary": "搜索关键词为空"})
                return
            qs = urllib.parse.urlencode({"q": query})
            req = urllib.request.Request(
                f"https://html.duckduckgo.com/html/?{qs}",
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) NekoStage/0.7"},
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                html = resp.read().decode("utf-8", errors="replace")
            snippets = _re.findall(r'class="result__snippet"[^>]*>(.*?)</a>', html, _re.S)
            titles = _re.findall(r'class="result__a"[^>]*>(.*?)</a>', html, _re.S)
            clean = lambda s: _re.sub(r"<[^>]+>", "", s).replace("&quot;", '"').replace("&amp;", "&").strip()
            lines = []
            for idx in range(min(5, len(titles))):
                t = clean(titles[idx])
                sn = clean(snippets[idx]) if idx < len(snippets) else ""
                lines.append(f"{idx + 1}. {t} — {sn}")
            self._send_json(200, {
                "ok": bool(lines),
                "summary": "\n".join(lines) if lines else "未检索到公开摘要结果。",
            })
        except Exception as exc:
            self._send_json(200, {"ok": False, "summary": f"联网搜索失败：{exc}"})

    def _handle_live2d_import_folder(self) -> None:
        try:
            body = self._read_json_body()
            src_str = str(body.get("folderPath") or "").strip()
            if not src_str:
                self._send_json(400, {"ok": False, "error": "未提供模型文件夹路径"})
                return
            src = Path(src_str).expanduser().resolve()
            if not src.is_dir():
                self._send_json(400, {"ok": False, "error": f"目录不存在：{src}"})
                return
            _ensure_data_dirs()
            model_id = f"l2d_{int(time.time())}_{random.randint(1000, 9999)}"
            dest = (LIVE2D_DATA_DIR / model_id / _safe_l2d_slug(src.name, "model")).resolve()
            dest.parent.mkdir(parents=True, exist_ok=True)

            def _ignore(_dir: str, names: list[str]) -> list[str]:
                return [n for n in names if n.lower() in {"__macosx", ".git", ".ds_store", "thumbs.db"}]

            shutil.copytree(src, dest, ignore=_ignore)
            info = _scan_live2d_model_dir(model_id, LIVE2D_DATA_DIR / model_id)
            if not info.get("ok"):
                shutil.rmtree(LIVE2D_DATA_DIR / model_id, ignore_errors=True)
            self._send_json(200, info)
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"导入 Live2D 文件夹失败：{exc}"})

    def _handle_live2d_import_zip(self) -> None:
        try:
            body = self._read_json_body()
            zip_path_str = str(body.get("zipPath") or "").strip()
            data_b64 = str(body.get("dataBase64") or "").strip()
            tmp_zip: Path | None = None

            if zip_path_str:
                src_zip = Path(zip_path_str).expanduser().resolve()
                if not src_zip.is_file():
                    self._send_json(400, {"ok": False, "error": f"压缩包不存在：{src_zip}"})
                    return
            elif data_b64:
                if "," in data_b64 and data_b64.startswith("data:"):
                    data_b64 = data_b64.split(",", 1)[1]
                raw = base64.b64decode(data_b64, validate=False)
                if not raw:
                    self._send_json(400, {"ok": False, "error": "压缩包数据为空"})
                    return
                fd, tmp_name = tempfile.mkstemp(prefix="neko_l2d_", suffix=".zip")
                os.close(fd)
                tmp_zip = Path(tmp_name)
                tmp_zip.write_bytes(raw)
                src_zip = tmp_zip
            else:
                self._send_json(400, {"ok": False, "error": "缺少 zipPath 或 dataBase64"})
                return

            _ensure_data_dirs()
            model_id = f"l2d_{int(time.time())}_{random.randint(1000, 9999)}"
            dest_root = (LIVE2D_DATA_DIR / model_id).resolve()
            dest_root.mkdir(parents=True, exist_ok=True)
            try:
                with zipfile.ZipFile(src_zip, "r") as zf:
                    for member in zf.infolist():
                        fixed_name = _fix_zip_member_name(member).replace("\\", "/")
                        parts = [p for p in fixed_name.split("/") if p and p != "."]
                        if not parts or any(p == ".." for p in parts):
                            continue
                        if any(p.lower() in {"__macosx", ".ds_store", "thumbs.db"} for p in parts):
                            continue
                        out_path = (dest_root / "/".join(parts)).resolve()
                        if not str(out_path).startswith(str(dest_root)):
                            continue
                        if member.is_dir():
                            out_path.mkdir(parents=True, exist_ok=True)
                        else:
                            out_path.parent.mkdir(parents=True, exist_ok=True)
                            with zf.open(member, "r") as src_fh, open(out_path, "wb") as dst_fh:
                                shutil.copyfileobj(src_fh, dst_fh)
            finally:
                if tmp_zip and tmp_zip.exists():
                    try:
                        tmp_zip.unlink()
                    except Exception:
                        pass

            info = _scan_live2d_model_dir(model_id, dest_root)
            if not info.get("ok"):
                shutil.rmtree(dest_root, ignore_errors=True)
            self._send_json(200, info)
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"解压导入 Live2D 失败：{exc}"})

    def _handle_live2d_inspect(self) -> None:
        try:
            body = self._read_json_body()
            resolved = _resolve_live2d_model_file(
                model_url=str(body.get("modelUrl") or ""),
                model_id=str(body.get("modelId") or ""),
                model_rel=str(body.get("modelRel") or ""),
            )
            if not resolved:
                self._send_json(200, {"ok": False, "error": "找不到对应的 Live2D 模型目录"})
                return
            model_id, model_dir, target = resolved
            pref_rel = target.relative_to(model_dir).as_posix() if target.is_file() else str(body.get("modelRel") or "")
            self._send_json(200, _scan_live2d_model_dir(model_id, model_dir, preferred_rel=pref_rel))
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"解析 Live2D 模型失败：{exc}"})

    def _handle_live2d_add_asset(self) -> None:
        try:
            body = self._read_json_body()
            resolved = _resolve_live2d_model_file(model_url=str(body.get("modelUrl") or ""))
            if not resolved or not resolved[2].is_file():
                self._send_json(200, {"ok": False, "error": "请先导入 Live2D 模型后再添加动作或表情"})
                return
            model_id, model_dir, model_file = resolved
            model_parent = model_file.parent
            is_c4 = model_file.name.lower().endswith(".model3.json")
            kind = str(body.get("kind") or "motion").strip().lower()
            raw_name = str(body.get("name") or "").strip()
            filename = str(body.get("filename") or "").strip()
            content_text = str(body.get("contentText") or "")
            if not content_text.strip():
                self._send_json(200, {"ok": False, "error": "导入文件内容为空"})
                return

            stem = _safe_l2d_slug(
                raw_name or re.sub(r"\.(exp3?|motion3)\.json$|\.mtn$", "", Path(filename).name, flags=re.I),
                "custom_asset",
            )
            cfg = json.loads(model_file.read_text(encoding="utf-8-sig"))
            bak = model_file.with_suffix(model_file.suffix + ".bak")
            if not bak.exists():
                shutil.copy2(model_file, bak)

            if kind == "expression":
                sub_dir = model_parent / "custom_expressions"
                sub_dir.mkdir(parents=True, exist_ok=True)
                ext = ".exp3.json" if is_c4 else ".exp.json"
                dest_file = sub_dir / f"{stem}{ext}"
                dest_file.write_text(content_text, encoding="utf-8")
                rel_ref = dest_file.relative_to(model_parent).as_posix()
                display_name = raw_name or stem
                if is_c4:
                    fref = cfg.setdefault("FileReferences", {})
                    arr = fref.setdefault("Expressions", [])
                    arr = [x for x in arr if not (isinstance(x, dict) and (x.get("Name") == display_name or x.get("File") == rel_ref))]
                    arr.append({"Name": display_name, "File": rel_ref})
                    fref["Expressions"] = arr
                else:
                    arr = cfg.setdefault("expressions", [])
                    arr = [x for x in arr if not (isinstance(x, dict) and (x.get("name") == display_name or x.get("file") == rel_ref))]
                    arr.append({"name": display_name, "file": rel_ref})
                    cfg["expressions"] = arr
                model_file.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
                info = _scan_live2d_model_dir(model_id, model_dir, preferred_rel=model_file.relative_to(model_dir).as_posix())
                info["added"] = {"kind": "expression", "name": display_name, "file": rel_ref}
                self._send_json(200, info)
                return

            sub_dir = model_parent / "custom_motions"
            sub_dir.mkdir(parents=True, exist_ok=True)
            ext = ".motion3.json" if is_c4 else (".mtn" if filename.lower().endswith(".mtn") else ".motion3.json")
            dest_file = sub_dir / f"{stem}{ext}"
            dest_file.write_text(content_text, encoding="utf-8")
            rel_ref = dest_file.relative_to(model_parent).as_posix()
            group_name = "CustomMotions"
            if is_c4:
                fref = cfg.setdefault("FileReferences", {})
                motions_dict = fref.setdefault("Motions", {})
                arr = motions_dict.setdefault(group_name, [])
                arr = [x for x in arr if not (isinstance(x, dict) and x.get("File") == rel_ref)]
                idx = len(arr)
                arr.append({"File": rel_ref})
                motions_dict[group_name] = arr
            else:
                motions_dict = cfg.setdefault("motions", {})
                arr = motions_dict.setdefault(group_name, [])
                arr = [x for x in arr if not (isinstance(x, dict) and x.get("file") == rel_ref)]
                idx = len(arr)
                arr.append({"file": rel_ref})
                motions_dict[group_name] = arr
            model_file.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            info = _scan_live2d_model_dir(model_id, model_dir, preferred_rel=model_file.relative_to(model_dir).as_posix())
            info["added"] = {"kind": "motion", "group": group_name, "index": idx, "file": rel_ref}
            self._send_json(200, info)
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"导入外部动作/表情失败：{exc}"})

    def _handle_live2d_save_expression(self) -> None:
        try:
            body = self._read_json_body()
            resolved = _resolve_live2d_model_file(model_url=str(body.get("modelUrl") or ""))
            if not resolved or not resolved[2].is_file():
                self._send_json(200, {"ok": False, "error": "找不到目标 Live2D 模型"})
                return
            model_id, model_dir, model_file = resolved
            model_parent = model_file.parent
            is_c4 = model_file.name.lower().endswith(".model3.json")
            raw_name = str(body.get("name") or "").strip() or f"custom_{int(time.time()) % 10000}"
            params = body.get("parameters") or []
            if not isinstance(params, list) or not params:
                self._send_json(200, {"ok": False, "error": "请先调整至少一个表情参数"})
                return

            slug = _safe_l2d_slug(raw_name, "custom_exp")
            sub_dir = model_parent / "custom_expressions"
            sub_dir.mkdir(parents=True, exist_ok=True)
            cfg = json.loads(model_file.read_text(encoding="utf-8-sig"))
            bak = model_file.with_suffix(model_file.suffix + ".bak")
            if not bak.exists():
                shutil.copy2(model_file, bak)

            if is_c4:
                exp_payload = {
                    "Type": "Live2D Expression",
                    "FadeInTime": 0.35,
                    "FadeOutTime": 0.35,
                    "Parameters": [
                        {
                            "Id": str(p.get("id") or ""),
                            "Value": float(p.get("value", 0.0)),
                            "Blend": str(p.get("blend") or "Overwrite"),
                        }
                        for p in params
                        if isinstance(p, dict) and p.get("id")
                    ],
                }
                dest_file = sub_dir / f"{slug}.exp3.json"
                dest_file.write_text(json.dumps(exp_payload, ensure_ascii=False, indent=2), encoding="utf-8")
                rel_ref = dest_file.relative_to(model_parent).as_posix()
                fref = cfg.setdefault("FileReferences", {})
                arr = fref.setdefault("Expressions", [])
                arr = [x for x in arr if not (isinstance(x, dict) and (x.get("Name") == raw_name or x.get("File") == rel_ref))]
                arr.append({"Name": raw_name, "File": rel_ref})
                fref["Expressions"] = arr
            else:
                exp_payload = {
                    "type": "Live2D Expression",
                    "fade_in": 350,
                    "fade_out": 350,
                    "params": [
                        {"id": str(p.get("id") or ""), "val": float(p.get("value", 0.0)), "calc": "set"}
                        for p in params
                        if isinstance(p, dict) and p.get("id")
                    ],
                }
                dest_file = sub_dir / f"{slug}.exp.json"
                dest_file.write_text(json.dumps(exp_payload, ensure_ascii=False, indent=2), encoding="utf-8")
                rel_ref = dest_file.relative_to(model_parent).as_posix()
                arr = cfg.setdefault("expressions", [])
                arr = [x for x in arr if not (isinstance(x, dict) and (x.get("name") == raw_name or x.get("file") == rel_ref))]
                arr.append({"name": raw_name, "file": rel_ref})
                cfg["expressions"] = arr

            model_file.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            info = _scan_live2d_model_dir(model_id, model_dir, preferred_rel=model_file.relative_to(model_dir).as_posix())
            info["savedExpression"] = raw_name
            self._send_json(200, info)
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"保存自定义表情失败：{exc}"})

    def _handle_live2d_list(self) -> None:
        try:
            _ensure_data_dirs()
            models = []
            for d in sorted(LIVE2D_DATA_DIR.iterdir(), reverse=True):
                if not d.is_dir():
                    continue
                info = _scan_live2d_model_dir(d.name, d)
                if info.get("ok"):
                    models.append(info)
            self._send_json(200, {"ok": True, "models": models})
        except Exception as exc:
            self._send_json(200, {"ok": False, "models": [], "error": str(exc)})

    def _handle_diary_sync(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            folder = _resolve_shared_diary_dir(str(body.get("folder") or ""))
            limit = max(1, min(60, int(body.get("limit") or 24)))
            include_self = bool(body.get("includeSelf", True))
            entries = _scan_shared_diary_entries(folder, limit=limit, include_self=include_self)
            self._send_json(200, {
                "ok": True,
                "folder": str(folder),
                "defaultFolder": str(SHARED_DIARY_DEFAULT_DIR),
                "entries": entries,
                "externalCount": sum(1 for e in entries if e.get("origin") == "external"),
                "selfCount": sum(1 for e in entries if e.get("origin") == "nekostage"),
            })
        except Exception as exc:
            self._send_json(200, {"ok": False, "entries": [], "error": f"同步共享日记失败：{exc}"})

    def _handle_diary_export(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            folder = _resolve_shared_diary_dir(str(body.get("folder") or ""))
            out_dir = folder / "from_nekostage"
            out_dir.mkdir(parents=True, exist_ok=True)
            date_key = re.sub(r"[^0-9-]", "", str(body.get("dateKey") or time.strftime("%Y-%m-%d")))[:10] or time.strftime("%Y-%m-%d")
            ymd = date_key.replace("-", "")
            char_name = str(body.get("charName") or "猫猫").strip() or "猫猫"
            title = str(body.get("title") or f"{date_key} 舞台日记").strip()
            summary = str(body.get("summary") or "").strip()
            important = bool(body.get("important", False))
            notes = body.get("notes") if isinstance(body.get("notes"), list) else []
            dialogues = body.get("dialogues") if isinstance(body.get("dialogues"), list) else []
            custom_slug = _safe_l2d_slug(char_name, "char")
            fname = f"{ymd}-nekostage-{custom_slug}.md"
            target = out_dir / fname

            tags = ["NekoStage", char_name]
            if important:
                tags.append("重要纪念日")
            tag_yaml = ", ".join(tags)
            safe_sum = (summary or title).replace("\n", " ").replace('"', "'")[:180]
            lines = [
                "---",
                f"date: {date_key}",
                "source: NekoStage",
                f"character: {char_name}",
                f"tags: [{tag_yaml}]",
                f'summary: "{safe_sum}"',
                "---",
                "",
                f"# {date_key} · {title}",
                "",
            ]
            if summary:
                lines.append("## 当日摘要")
                lines.append(summary)
                lines.append("")
            if notes:
                lines.append("## AI 随身小本本摘录")
                for n in notes[:20]:
                    if isinstance(n, dict):
                        nt = str(n.get("title") or "记录").strip()
                        nb = str(n.get("text") or "").strip()
                        if nb:
                            lines.append(f"- **{nt}**：{nb}")
                    elif isinstance(n, str) and n.strip():
                        lines.append(f"- {n.strip()}")
                lines.append("")
            if dialogues:
                lines.append("## 关键对话节选")
                for d in dialogues[-16:]:
                    if not isinstance(d, dict):
                        continue
                    speaker = str(d.get("speaker") or d.get("role") or "").strip()
                    content = str(d.get("content") or "").strip()
                    if content:
                        lines.append(f"- **{speaker}**：{content}")
                lines.append("")

            target.write_text("\n".join(lines), encoding="utf-8")
            self._send_json(200, {
                "ok": True,
                "path": str(target),
                "filename": fname,
                "folder": str(folder),
            })
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"导出共享日记失败：{exc}"})

    def _handle_diary_write_note(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            folder = _resolve_shared_diary_dir(str(body.get("folder") or ""))
            out_dir = folder / "from_nekostage"
            out_dir.mkdir(parents=True, exist_ok=True)
            title = str(body.get("title") or "给外部伙伴的留言").strip()[:60]
            content = str(body.get("content") or "").strip()
            char_name = str(body.get("charName") or "猫猫").strip() or "猫猫"
            if not content:
                self._send_json(200, {"ok": False, "error": "留言内容不能为空"})
                return
            date_key = time.strftime("%Y-%m-%d")
            ymd = time.strftime("%Y%m%d")
            hhmm = time.strftime("%H%M")
            slug = _safe_l2d_slug(title, "note")[:24]
            fname = f"{ymd}-{hhmm}-nekostage-{slug}.md"
            target = out_dir / fname
            safe_sum = content.replace("\n", " ").replace('"', "'")[:120]
            md = "\n".join([
                "---",
                f"date: {date_key}",
                "source: NekoStage",
                f"character: {char_name}",
                f"tags: [NekoStage, 便签, {char_name}]",
                f'summary: "{safe_sum}"',
                "---",
                "",
                f"# {title}",
                "",
                content,
                "",
            ])
            target.write_text(md, encoding="utf-8")
            self._send_json(200, {"ok": True, "path": str(target), "filename": fname})
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"写入共享便签失败：{exc}"})

    def _handle_diary_open_dir(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            folder = _resolve_shared_diary_dir(str(body.get("folder") or ""))
            os.startfile(str(folder))
            self._send_json(200, {"ok": True, "folder": str(folder)})
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"打开目录失败：{exc}"})

    def _handle_proxy_config(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            res = _apply_proxy_config(body if isinstance(body, dict) else {})
            self._send_json(200, res)
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"更新本地反代配置失败：{exc}"})

    def _handle_proxy_test(self) -> None:
        try:
            st = _get_proxy_status_payload()
            if not st.get("running") or not st.get("actualPort"):
                self._send_json(200, {"ok": False, "error": "本地反代接口尚未开启，请先打开上方开关。"})
                return
            port = int(st["actualPort"])
            api_key = str(_PROXY_CONFIG.get("apiKey") or "").strip()
            headers = {}
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            t0 = time.time()
            req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/models", headers=headers, method="GET")
            with urllib.request.urlopen(req, timeout=6) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
            elapsed_ms = int((time.time() - t0) * 1000)
            parsed = json.loads(raw)
            models = [m.get("id") for m in (parsed.get("data") or []) if isinstance(m, dict)]
            self._send_json(200, {
                "ok": True,
                "elapsedMs": elapsed_ms,
                "models": models,
                "baseUrl": f"http://127.0.0.1:{port}/v1",
            })
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"自检失败：{exc}"})

    def _handle_proxy_pull_sync(self) -> None:
        with _PROXY_LOCK:
            items = list(_PROXY_SYNC_QUEUE)
            _PROXY_SYNC_QUEUE.clear()
        self._send_json(200, {"ok": True, "items": items})

    def _handle_proxy_auto_port(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            preferred = int(body.get("preferred") or 18790)
            host = "0.0.0.0" if body.get("allowLan") else "127.0.0.1"
            free_port = _find_free_local_port(preferred, host)
            self._send_json(200, {"ok": True, "port": free_port, "changed": free_port != preferred})
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"探测空闲端口失败：{exc}"})

    def _handle_bridge_ask(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            req_id = f"req_{int(time.time() * 1000)}_{random.randint(100, 999)}"
            timeout_sec = max(15, min(240, int(body.get("timeoutSec") or 180)))
            ev = threading.Event()
            item = {
                "id": req_id,
                "userText": str(body.get("userText") or "").strip(),
                "charId": str(body.get("charId") or "").strip(),
                "charName": str(body.get("charName") or "猫猫").strip(),
                "charBio": str(body.get("charBio") or "").strip(),
                "charPrompt": str(body.get("charPrompt") or "").strip(),
                "fullSystemPrompt": str(body.get("fullSystemPrompt") or "").strip(),
                "playerName": str(body.get("playerName") or "你").strip(),
                "sceneName": str(body.get("sceneName") or "").strip(),
                "emotionHint": str(body.get("emotionHint") or "").strip(),
                "outfitsHint": str(body.get("outfitsHint") or "").strip(),
                "activeOutfit": str(body.get("activeOutfit") or "").strip(),
                "profileFingerprint": str(body.get("profileFingerprint") or "").strip(),
                "attachments": body.get("attachments") if isinstance(body.get("attachments"), list) else [],
                "recentHistory": body.get("recentHistory") if isinstance(body.get("recentHistory"), list) else [],
                "createdAt": int(time.time() * 1000),
            }
            with _BRIDGE_LOCK:
                _BRIDGE_PENDING[req_id] = item
                _BRIDGE_EVENTS[req_id] = ev
                _BRIDGE_REPLIES.pop(req_id, None)
                _BRIDGE_NEW_INBOX_EVENT.set()
            _write_bridge_state_file()

            signaled = ev.wait(timeout=timeout_sec)
            with _BRIDGE_LOCK:
                _BRIDGE_PENDING.pop(req_id, None)
                _BRIDGE_EVENTS.pop(req_id, None)
                result = _BRIDGE_REPLIES.pop(req_id, None)
                if not _BRIDGE_PENDING:
                    _BRIDGE_NEW_INBOX_EVENT.clear()

            if not signaled or not result:
                self._send_json(200, {
                    "ok": False,
                    "timeout": True,
                    "requestId": req_id,
                    "error": "等待外部 AI 回复超时（请确认已在外部 AI 中启动守候脚本 bridge_agent.py wait）",
                })
                return
            if result.get("cancelled"):
                self._send_json(200, {"ok": False, "cancelled": True, "requestId": req_id, "error": "已取消等待"})
                return
            self._send_json(200, {
                "ok": True,
                "requestId": req_id,
                "reply": str(result.get("reply") or ""),
            })
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": f"信箱发送失败：{exc}"})

    def _handle_bridge_cancel(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            req_id = str(body.get("requestId") or "").strip()
            with _BRIDGE_LOCK:
                targets = [req_id] if req_id and req_id in _BRIDGE_EVENTS else list(_BRIDGE_EVENTS.keys())
                for rid in targets:
                    _BRIDGE_REPLIES[rid] = {"cancelled": True}
                    ev = _BRIDGE_EVENTS.get(rid)
                    if ev:
                        ev.set()
                if not _BRIDGE_PENDING:
                    _BRIDGE_NEW_INBOX_EVENT.clear()
            self._send_json(200, {"ok": True, "cancelledCount": len(targets)})
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": str(exc)})

    def _handle_bridge_wait_inbox(self) -> None:
        global _BRIDGE_LISTENER_LAST_SEEN
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            wait_sec = max(1, min(30, int(body.get("waitSec") or 25)))
            with _BRIDGE_LOCK:
                _BRIDGE_LISTENER_LAST_SEEN = time.time()
                item = _peek_oldest_bridge_pending()
                if item:
                    self._send_json(200, {"ok": True, "item": item})
                    return
                _BRIDGE_NEW_INBOX_EVENT.clear()

            _BRIDGE_NEW_INBOX_EVENT.wait(timeout=wait_sec)
            with _BRIDGE_LOCK:
                _BRIDGE_LISTENER_LAST_SEEN = time.time()
                item = _peek_oldest_bridge_pending()
            self._send_json(200, {"ok": True, "item": item})
        except Exception as exc:
            self._send_json(200, {"ok": False, "item": None, "error": str(exc)})

    def _handle_bridge_reply(self) -> None:
        global _BRIDGE_LISTENER_LAST_SEEN
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            reply_text = str(body.get("reply") or "").strip()
            req_id = str(body.get("requestId") or "").strip()
            if not reply_text:
                self._send_json(200, {"ok": False, "error": "reply 不能为空"})
                return
            with _BRIDGE_LOCK:
                _BRIDGE_LISTENER_LAST_SEEN = time.time()
                if not req_id or req_id not in _BRIDGE_EVENTS:
                    oldest = _peek_oldest_bridge_pending()
                    req_id = oldest["id"] if oldest else ""
                if req_id and req_id in _BRIDGE_EVENTS:
                    _BRIDGE_REPLIES[req_id] = {"reply": reply_text}
                    _BRIDGE_EVENTS[req_id].set()
                    self._send_json(200, {"ok": True, "mode": "reply", "requestId": req_id})
                    return
                # 若此时没有等待中的问题，自动降级为向舞台主动推送，防止外部 AI 回复丢失
                _BRIDGE_PUSH_QUEUE.append({
                    "id": f"push_{int(time.time() * 1000)}",
                    "reply": reply_text,
                    "charName": str(body.get("charName") or "").strip(),
                    "ts": int(time.time() * 1000),
                })
            self._send_json(200, {"ok": True, "mode": "push_fallback", "message": "无待回复请求，已转为主动推送至舞台"})
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": str(exc)})

    def _handle_bridge_push(self) -> None:
        global _BRIDGE_LISTENER_LAST_SEEN
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            reply_text = str(body.get("reply") or body.get("text") or "").strip()
            if not reply_text:
                self._send_json(200, {"ok": False, "error": "推送内容不能为空"})
                return
            with _BRIDGE_LOCK:
                _BRIDGE_LISTENER_LAST_SEEN = time.time()
                _BRIDGE_PUSH_QUEUE.append({
                    "id": f"push_{int(time.time() * 1000)}_{random.randint(10, 99)}",
                    "reply": reply_text,
                    "charName": str(body.get("charName") or "").strip(),
                    "ts": int(time.time() * 1000),
                })
                if len(_BRIDGE_PUSH_QUEUE) > 20:
                    del _BRIDGE_PUSH_QUEUE[:-20]
            self._send_json(200, {"ok": True, "queued": len(_BRIDGE_PUSH_QUEUE)})
        except Exception as exc:
            self._send_json(200, {"ok": False, "error": str(exc)})

    def _handle_bridge_poll_push(self) -> None:
        with _BRIDGE_LOCK:
            items = list(_BRIDGE_PUSH_QUEUE)
            _BRIDGE_PUSH_QUEUE.clear()
            listener_online = (time.time() - _BRIDGE_LISTENER_LAST_SEEN) < 65.0
        self._send_json(200, {"ok": True, "items": items, "listenerOnline": listener_online})

    def _serve_plugin_file(self, rel_path: str) -> None:
        clean = urllib.parse.unquote(rel_path).replace("\\", "/").lstrip("/")
        if not clean or ".." in clean.split("/"):
            self._send_text(400, "Invalid plugin path")
            return
        PLUGINS_DATA_DIR.mkdir(parents=True, exist_ok=True)
        base = PLUGINS_DATA_DIR.resolve()
        target = (base / clean).resolve()
        try:
            target.relative_to(base)
        except ValueError:
            self._send_text(400, "Invalid plugin path")
            return
        allowed_ext = {".js", ".mjs", ".css", ".json", ".svg", ".png", ".jpg", ".jpeg", ".webp", ".gif", ".txt", ".md"}
        if not target.is_file() or target.suffix.lower() not in allowed_ext:
            self._send_text(404, "Plugin asset not found")
            return
        mime, _ = mimetypes.guess_type(str(target))
        content_type = mime or "application/octet-stream"
        if target.suffix.lower() in {".js", ".mjs"}:
            content_type = "application/javascript; charset=utf-8"
        elif content_type.startswith("text/") or content_type == "application/json":
            content_type += "; charset=utf-8"
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _handle_plugins_open_dir(self) -> None:
        PLUGINS_DATA_DIR.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(PLUGINS_DATA_DIR.resolve()))
            self._send_json(200, {"ok": True, "dir": str(PLUGINS_DATA_DIR.resolve())})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_plugins_create_sample(self) -> None:
        try:
            info = _create_sample_plugin()
            self._send_json(200, {"ok": True, "plugin": info, "dir": str(PLUGINS_DATA_DIR.resolve())})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_qqbot_config(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            status = _apply_qqbot_config(body if isinstance(body, dict) else {})
            self._send_json(200, status)
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_qqbot_test(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            with _QQBOT_LOCK:
                onebot_url = str(body.get("onebotUrl") or _QQBOT_CONFIG.get("onebotUrl") or "http://127.0.0.1:3000").strip().rstrip("/")
                token = str(body.get("accessToken") if "accessToken" in body else _QQBOT_CONFIG.get("accessToken") or "").strip()
            res = _onebot_api_call(onebot_url, "/get_login_info", {}, token=token, timeout=8)
            data = res.get("data") if isinstance(res.get("data"), dict) else {}
            nickname = str(data.get("nickname") or "")
            user_id = str(data.get("user_id") or "")
            _append_qqbot_log("TEST", f"连通成功：{nickname or 'Bot'} ({user_id or '?'})", True)
            self._send_json(200, {"ok": True, "nickname": nickname, "userId": user_id, "raw": res})
        except Exception as exc:
            _append_qqbot_log("TEST", f"连接失败：{exc}", False)
            self._send_json(502, {"ok": False, "error": str(exc)})

    def _handle_qqbot_poll(self) -> None:
        with _QQBOT_LOCK:
            items = list(_QQBOT_INBOX)
            _QQBOT_INBOX.clear()
        self._send_json(200, {"ok": True, "items": items, "status": _get_qqbot_status_payload()})

    def _handle_qqbot_send(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            msg_type = str(body.get("messageType") or "private").strip().lower()
            user_id = str(body.get("userId") or "").strip()
            group_id = str(body.get("groupId") or "").strip()
            text = str(body.get("text") or "").strip()
            if not text:
                self._send_json(400, {"ok": False, "error": "回复文本为空"})
                return
            with _QQBOT_LOCK:
                onebot_url = str(body.get("onebotUrl") or _QQBOT_CONFIG.get("onebotUrl") or "http://127.0.0.1:3000").strip().rstrip("/")
                token = str(_QQBOT_CONFIG.get("accessToken") or "").strip()
            if msg_type == "group" and group_id:
                endpoint = "/send_group_msg"
                payload = {"group_id": int(group_id) if group_id.isdigit() else group_id, "message": text}
                target_desc = f"群 {group_id}"
            elif user_id:
                endpoint = "/send_private_msg"
                payload = {"user_id": int(user_id) if user_id.isdigit() else user_id, "message": text}
                target_desc = f"私聊 {user_id}"
            else:
                self._send_json(400, {"ok": False, "error": "缺少 userId 或 groupId"})
                return
            res = _onebot_api_call(onebot_url, endpoint, payload, token=token, timeout=12)
            with _QQBOT_LOCK:
                _QQBOT_CONFIG["sentCount"] = int(_QQBOT_CONFIG.get("sentCount") or 0) + 1
            _append_qqbot_log("SEND", f"→ {target_desc}: {text[:42]}", True)
            self._send_json(200, {"ok": True, "result": res})
        except Exception as exc:
            _append_qqbot_log("SEND", f"发送失败：{exc}", False)
            self._send_json(502, {"ok": False, "error": str(exc)})

    def _handle_qqbot_webhook_direct(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw_bytes = self.rfile.read(length) if length > 0 else b"{}"
            evt = json.loads(raw_bytes.decode("utf-8"))
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": f"Invalid JSON: {exc}"})
            return
        accepted, reason = _ingest_onebot_event(evt, self.headers)
        self._send_json(200, {"ok": True, "accepted": accepted, "reason": reason})

    def _handle_qqbot_managed_qr(self) -> None:
        qr_path = _find_qqbot_qr_file()
        if not qr_path or not qr_path.is_file():
            self._send_json(404, {"ok": False, "error": "二维码尚未生成"})
            return
        try:
            raw = qr_path.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "image/png")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_qqbot_discover(self) -> None:
        try:
            extra_ports: list[int] = []
            if self.command == "POST":
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
                if isinstance(body, dict) and isinstance(body.get("ports"), list):
                    for p in body.get("ports") or []:
                        try:
                            pi = int(p)
                            if 1024 <= pi <= 65535:
                                extra_ports.append(pi)
                        except Exception:
                            pass
            res = _discover_local_onebot_endpoints(extra_ports=extra_ports)
            self._send_json(200, res)
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_qqbot_managed_install(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            custom_url = str(body.get("downloadUrl") or "").strip() if isinstance(body, dict) else ""
            engine = str(body.get("engine") or "").strip().lower() if isinstance(body, dict) else ""
            res = _start_qqbot_managed_install(custom_url=custom_url, engine=engine)
            self._send_json(200, res)
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_qqbot_managed_start(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if not isinstance(body, dict):
                body = {}
            res = _start_qqbot_managed_process(
                force_relogin=bool(body.get("forceRelogin")),
                sign_server_url=str(body.get("signServerUrl") or "").strip(),
                onebot_port=body.get("onebotPort"),
                listen_port=body.get("listenPort"),
                engine=str(body.get("engine") or "").strip().lower(),
                native_qq_path=str(body.get("nativeQqPath") or "").strip(),
            )
            self._send_json(200 if res.get("ok") else 400, res)
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_qqbot_managed_stop(self) -> None:
        _stop_qqbot_managed()
        self._send_json(200, _get_qqbot_managed_status())

    def _handle_qqbot_managed_logout(self) -> None:
        res = _logout_qqbot_managed()
        self._send_json(200, res)

    def _handle_qqbot_managed_open_dir(self) -> None:
        QQBOT_DATA_DIR.mkdir(parents=True, exist_ok=True)
        try:
            os.startfile(str(QQBOT_DATA_DIR.resolve()))
            self._send_json(200, {"ok": True, "dir": str(QQBOT_DATA_DIR.resolve())})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_open_external_url(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            url = str(body.get("url") or "").strip() if isinstance(body, dict) else ""
            low = url.lower()
            if not (low.startswith("https://") or low.startswith("http://") or low.startswith("tencent://")):
                self._send_json(400, {"ok": False, "error": "仅支持打开 http/https/tencent 链接"})
                return
            webbrowser.open(url)
            self._send_json(200, {"ok": True, "url": url})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_workshop_local_asset(self) -> None:
        qs = urllib.parse.parse_qs(self.path.split("?", 1)[1]) if "?" in self.path else {}
        rel = str((qs.get("path") or [""])[0]).strip()
        try:
            safe_rel = _sanitize_workshop_rel_path(rel)
            root = WORKSHOP_TEMPLATE_DIR.resolve()
            if not root.is_dir():
                self._send_text(404, "Template dir not found")
                return
            target = (root / safe_rel).resolve()
            target.relative_to(root)
            if not target.is_file() or target.suffix.lower() not in WORKSHOP_PREVIEW_ALLOWED_EXTS:
                self._send_text(404, "Asset not found")
                return
            data = target.read_bytes()
            mime, _ = mimetypes.guess_type(str(target))
            self.send_response(200)
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(data)
        except Exception:
            self._send_text(404, "Invalid asset path")

    def _handle_workshop_open_template_dir(self) -> None:
        try:
            WORKSHOP_TEMPLATE_DIR.mkdir(parents=True, exist_ok=True)
            os.startfile(str(WORKSHOP_TEMPLATE_DIR.resolve()))
            self._send_json(200, {"ok": True, "dir": str(WORKSHOP_TEMPLATE_DIR.resolve())})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_workshop_fetch_index(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if not isinstance(body, dict):
                body = {}
            payload = _workshop_fetch_index_payload(body)
            status_code = 200 if payload.get("ok") else 502
            self._send_json(status_code, payload)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc), "hasLocalTemplate": WORKSHOP_TEMPLATE_DIR.is_dir()})
        except Exception as exc:
            _append_app_log("error", "创意工坊", f"拉取社区索引异常：{exc}")
            self._send_json(500, {"ok": False, "error": str(exc), "hasLocalTemplate": WORKSHOP_TEMPLATE_DIR.is_dir()})

    def _handle_update_check(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if not isinstance(body, dict):
                body = {}
            payload = _check_app_update_payload(body)
            self._send_json(200 if payload.get("ok") else 502, payload)
        except Exception as exc:
            _append_app_log("error", "版本更新", f"检查更新异常：{exc}")
            self._send_json(500, {"ok": False, "error": str(exc), "currentVersion": __version__})

    def _handle_update_download(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if not isinstance(body, dict):
                body = {}
            payload = _start_update_download_payload(body)
            self._send_json(200 if payload.get("ok") else 400, payload)
        except Exception as exc:
            _append_app_log("error", "版本更新", f"启动更新下载异常：{exc}")
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_update_apply(self) -> None:
        try:
            payload = _apply_staged_update_payload()
            self._send_json(200 if payload.get("ok") else 400, payload)
        except Exception as exc:
            _append_app_log("error", "版本更新", f"应用更新异常：{exc}")
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_workshop_download_asset(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if not isinstance(body, dict):
                body = {}
            payload = _workshop_download_asset_payload(body)
            status_code = 200 if payload.get("ok") else 502
            self._send_json(status_code, payload)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            _append_app_log("error", "创意工坊", f"下载工坊资源异常：{exc}")
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_workshop_pack_plugin(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if not isinstance(body, dict):
                body = {}
            plugin_id = str(body.get("pluginId") or "").strip()
            result = _workshop_pack_local_plugin(plugin_id)
            self._send_json(200, result)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            _append_app_log("error", "创意工坊", f"打包本地插件异常：{exc}")
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_workshop_test_gateway(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if not isinstance(body, dict):
                body = {}
            result = _workshop_test_gateway_payload(body)
            self._send_json(200 if result.get("ok") else 502, result)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            _append_app_log("error", "创意工坊", f"检测投稿网关异常：{exc}")
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_workshop_submit(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if length > WORKSHOP_MAX_SUBMIT_BYTES + 2 * 1024 * 1024:
                self._send_json(413, {"ok": False, "error": "投稿数据超过本地安全上限"})
                return
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if not isinstance(body, dict):
                body = {}
            result = _workshop_submit_payload(body)
            status_code = 200 if result.get("ok") else int(result.get("statusCode") or 502)
            self._send_json(status_code, result)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            _append_app_log("error", "创意工坊", f"提交作品投稿异常：{exc}")
            self._send_json(500, {"ok": False, "error": str(exc)})

    def _handle_workshop_uninstall_plugin(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
            if not isinstance(body, dict):
                body = {}
            plugin_id = str(body.get("pluginId") or "").strip()
            result = _workshop_uninstall_local_plugin(plugin_id)
            self._send_json(200, result)
        except ValueError as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            _append_app_log("error", "创意工坊", f"卸载本地插件异常：{exc}")
            self._send_json(500, {"ok": False, "error": str(exc)})


def _sanitize_workshop_repo(repo_raw: str) -> str:
    repo = str(repo_raw or "").strip().strip("/")
    if not repo:
        return WORKSHOP_DEFAULT_REPO
    # 允许用户粘贴完整 GitHub 仓库链接，自动提取 owner/repo
    m = re.match(r"^https?://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?(?:/.*)?$", repo, re.I)
    if m:
        repo = m.group(1)
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo) or ".." in repo:
        raise ValueError("仓库格式无效，请填写类似 owner/repo 的 GitHub 仓库名")
    return repo


def _sanitize_workshop_branch(branch_raw: str) -> str:
    branch = str(branch_raw or "").strip().strip("/") or WORKSHOP_DEFAULT_BRANCH
    if not re.fullmatch(r"[A-Za-z0-9_./-]{1,64}", branch) or ".." in branch:
        raise ValueError("分支名称包含非法字符")
    return branch


def _sanitize_workshop_rel_path(rel_raw: str) -> str:
    rel = str(rel_raw or "").strip().replace("\\", "/")
    if not rel or rel.startswith("/") or re.match(r"^[A-Za-z]:", rel):
        raise ValueError(f"非法资源路径：{rel_raw}")
    parts = [p for p in rel.split("/") if p]
    if not parts:
        raise ValueError("资源路径为空")
    for p in parts:
        if p in (".", "..") or any(ord(ch) < 32 for ch in p) or ":" in p:
            raise ValueError(f"资源路径禁止目录穿越：{rel_raw}")
    return "/".join(parts)


def _sanitize_workshop_id(raw_id: str, fallback: str = "item") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", str(raw_id or "").strip()).strip("_")
    if not cleaned:
        cleaned = fallback
    return cleaned[:64]


def _validate_workshop_http_url(url_raw: str) -> str:
    url = str(url_raw or "").strip()
    if not url:
        return ""
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("自定义索引地址必须是合法的 http:// 或 https:// 链接")
    return url


def _build_workshop_mirror_urls(
    repo: str,
    branch: str,
    rel_path: str,
    mirror_mode: str = "auto",
    custom_base_url: str = "",
) -> list[tuple[str, str]]:
    """按容灾策略构造 GitHub 公共仓库资源的多镜像直链列表。"""
    if custom_base_url:
        base = _validate_workshop_http_url(custom_base_url)
        if rel_path == "index.json" and base.lower().endswith(".json"):
            return [("自定义索引源", base)]
        parent = base.rsplit("/", 1)[0] + "/" if base.lower().endswith(".json") else (base.rstrip("/") + "/")
        safe_rel = _sanitize_workshop_rel_path(rel_path)
        encoded_rel = "/".join(urllib.parse.quote(seg) for seg in safe_rel.split("/"))
        return [("自定义索引源", urllib.parse.urljoin(parent, encoded_rel))]

    safe_rel = _sanitize_workshop_rel_path(rel_path)
    encoded_rel = "/".join(urllib.parse.quote(seg) for seg in safe_rel.split("/"))
    candidates = {
        "jsdelivr": ("jsDelivr CDN", f"https://cdn.jsdelivr.net/gh/{repo}@{branch}/{encoded_rel}"),
        "ghfast": ("GHFast 国内镜像", f"https://ghfast.top/https://raw.githubusercontent.com/{repo}/{branch}/{encoded_rel}"),
        "raw": ("GitHub Raw", f"https://raw.githubusercontent.com/{repo}/{branch}/{encoded_rel}"),
    }
    mode = str(mirror_mode or "auto").strip().lower()
    if mode in candidates:
        order = [mode] + [k for k in ("jsdelivr", "ghfast", "raw") if k != mode]
    else:
        order = ["jsdelivr", "ghfast", "raw"]
    return [candidates[k] for k in order]


def _workshop_fetch_bytes(
    urls: list[tuple[str, str]],
    max_bytes: int = WORKSHOP_MAX_ASSET_BYTES,
    timeout: int = 14,
) -> tuple[bytes | None, str, str, list[str]]:
    errors: list[str] = []
    for mirror_name, url in urls:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": f"NekoStage-Workshop/{__version__} (+https://github.com/MaKaBaKaReGou)",
                "Accept": "*/*",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status = getattr(resp, "status", 200)
                if status < 200 or status >= 300:
                    errors.append(f"{mirror_name}: HTTP {status}")
                    continue
                chunks: list[bytes] = []
                total = 0
                while True:
                    buf = resp.read(65536)
                    if not buf:
                        break
                    total += len(buf)
                    if total > max_bytes:
                        raise ValueError(f"文件体积超过安全上限 ({max_bytes // (1024 * 1024)} MB)")
                    chunks.append(buf)
                return b"".join(chunks), mirror_name, url, errors
        except urllib.error.HTTPError as exc:
            errors.append(f"{mirror_name}: HTTP {exc.code}")
        except urllib.error.URLError as exc:
            reason = getattr(exc, "reason", exc)
            errors.append(f"{mirror_name}: {reason}")
        except Exception as exc:
            errors.append(f"{mirror_name}: {exc}")
    return None, "", "", errors


def _workshop_resolve_preview_url(
    preview_raw: str,
    *,
    is_local: bool,
    repo: str,
    branch: str,
    mirror_mode: str,
    custom_index_url: str,
    hit_mirror_key: str = "",
) -> str:
    raw = str(preview_raw or "").strip()
    if not raw:
        return ""
    if raw.lower().startswith(("http://", "https://")):
        return raw
    try:
        safe_rel = _sanitize_workshop_rel_path(raw)
    except ValueError:
        return ""
    if is_local:
        return f"/api/workshop/local-asset?path={urllib.parse.quote(safe_rel)}"
    urls = _build_workshop_mirror_urls(
        repo,
        branch,
        safe_rel,
        mirror_mode=hit_mirror_key or mirror_mode,
        custom_base_url=custom_index_url,
    )
    return urls[0][1] if urls else ""


def _workshop_normalize_index(
    raw_obj: object,
    *,
    is_local: bool,
    repo: str,
    branch: str,
    mirror_mode: str,
    custom_index_url: str,
    mirror_used: str,
) -> dict:
    if isinstance(raw_obj, list):
        source_meta = {}
        raw_items = raw_obj
    elif isinstance(raw_obj, dict):
        source_meta = {
            "name": str(raw_obj.get("name") or "NekoStage 创意工坊"),
            "description": str(raw_obj.get("description") or ""),
            "updatedAt": str(raw_obj.get("updatedAt") or raw_obj.get("updated_at") or ""),
            "maintainer": str(raw_obj.get("maintainer") or "ともこ (MaKaBaKaReGou)"),
            "qqGroup": str(raw_obj.get("qqGroup") or "790619623"),
            "submitUrl": str(raw_obj.get("submitUrl") or f"https://github.com/{repo}/issues/new/choose"),
            "submitApiUrl": str(raw_obj.get("submitApiUrl") or raw_obj.get("submit_api_url") or "").strip(),
        }
        raw_items = raw_obj.get("items") if isinstance(raw_obj.get("items"), list) else []
    else:
        raise ValueError("索引 JSON 顶层结构必须是对象或数组")

    hit_key = "auto"
    low_used = mirror_used.lower()
    if "jsdelivr" in low_used:
        hit_key = "jsdelivr"
    elif "ghfast" in low_used:
        hit_key = "ghfast"
    elif "raw" in low_used:
        hit_key = "raw"

    items: list[dict] = []
    for idx, entry in enumerate(raw_items):
        if not isinstance(entry, dict):
            continue
        item_type = str(entry.get("type") or "").strip().lower()
        if item_type not in WORKSHOP_ALLOWED_TYPES:
            continue
        item_id = _sanitize_workshop_id(str(entry.get("id") or f"{item_type}_{idx + 1}"), fallback=f"{item_type}_{idx + 1}")
        title = str(entry.get("title") or entry.get("name") or item_id).strip()[:80]
        author = str(entry.get("author") or "社区作者").strip()[:48]
        version = str(entry.get("version") or "1.0.0").strip()[:24]
        desc = str(entry.get("description") or entry.get("desc") or "").strip()[:320]
        tags_raw = entry.get("tags")
        tags = [str(t).strip()[:24] for t in tags_raw if str(t).strip()][:8] if isinstance(tags_raw, list) else []
        file_rel = str(entry.get("file") or "").strip()
        files_map: dict[str, str] = {}
        raw_files = entry.get("files")
        if isinstance(raw_files, dict):
            for k, v in raw_files.items():
                ks = str(k).strip()
                vs = str(v).strip()
                if ks and vs:
                    files_map[ks] = vs
        elif isinstance(raw_files, list):
            for v in raw_files:
                vs = str(v).strip()
                if vs:
                    files_map[Path(vs).name] = vs
        if not file_rel and not files_map:
            continue
        preview_url = _workshop_resolve_preview_url(
            str(entry.get("preview") or ""),
            is_local=is_local,
            repo=repo,
            branch=branch,
            mirror_mode=mirror_mode,
            custom_index_url=custom_index_url,
            hit_mirror_key=hit_key,
        )
        items.append({
            "id": item_id,
            "type": item_type,
            "title": title,
            "author": author,
            "version": version,
            "description": desc,
            "tags": tags,
            "preview": preview_url,
            "file": file_rel,
            "files": files_map,
            "fx": str(entry.get("fx") or "auto").strip(),
            "hasEditKey": bool(entry.get("editHash")),
            "updatedAt": str(entry.get("updatedAt") or entry.get("updated_at") or "").strip()[:32],
            "homepage": str(entry.get("homepage") or "").strip()[:240],
        })

    return {
        "ok": True,
        "isLocalTemplate": is_local,
        "mirrorUsed": mirror_used,
        "repo": repo,
        "branch": branch,
        "customIndexUrl": custom_index_url,
        "sourceMeta": source_meta,
        "items": items,
        "hasLocalTemplate": WORKSHOP_TEMPLATE_DIR.is_dir(),
    }


def _workshop_fetch_index_payload(body: dict) -> dict:
    mirror_mode = str(body.get("mirrorMode") or "auto").strip().lower()
    custom_url = _validate_workshop_http_url(str(body.get("customIndexUrl") or ""))
    repo = _sanitize_workshop_repo(str(body.get("repo") or WORKSHOP_DEFAULT_REPO))
    branch = _sanitize_workshop_branch(str(body.get("branch") or WORKSHOP_DEFAULT_BRANCH))

    if mirror_mode == "local":
        idx_path = (WORKSHOP_TEMPLATE_DIR / "index.json").resolve()
        if not idx_path.is_file():
            return {
                "ok": False,
                "error": "本地内置工坊模板 index.json 不存在",
                "hasLocalTemplate": False,
                "repo": repo,
                "branch": branch,
            }
        raw_obj = json.loads(idx_path.read_text(encoding="utf-8"))
        _append_app_log("info", "创意工坊", "已加载本地内置工坊模板索引", str(idx_path))
        return _workshop_normalize_index(
            raw_obj,
            is_local=True,
            repo=repo,
            branch=branch,
            mirror_mode="local",
            custom_index_url="",
            mirror_used="本地模板预览 (workshop_repo_template)",
        )

    urls = _build_workshop_mirror_urls(repo, branch, "index.json", mirror_mode=mirror_mode, custom_base_url=custom_url)
    data, mirror_used, hit_url, errors = _workshop_fetch_bytes(urls, max_bytes=WORKSHOP_MAX_INDEX_BYTES, timeout=14)
    if data is None:
        detail = " | ".join(errors)
        _append_app_log("warn", "创意工坊", f"社区索引拉取失败（{repo}@{branch}）", detail)
        return {
            "ok": False,
            "error": "无法从远程源获取 index.json（仓库可能尚未创建/推送，或网络受限）",
            "errors": errors,
            "repo": repo,
            "branch": branch,
            "customIndexUrl": custom_url,
            "hasLocalTemplate": WORKSHOP_TEMPLATE_DIR.is_dir(),
        }

    try:
        raw_obj = json.loads(data.decode("utf-8-sig"))
    except Exception as exc:
        raise ValueError(f"远程 index.json 解析失败：{exc}")

    _append_app_log("info", "创意工坊", f"社区索引拉取成功（{mirror_used}）", hit_url)
    return _workshop_normalize_index(
        raw_obj,
        is_local=False,
        repo=repo,
        branch=branch,
        mirror_mode=mirror_mode,
        custom_index_url=custom_url,
        mirror_used=mirror_used,
    )


def _workshop_read_asset_bytes(
    rel_or_url: str,
    *,
    is_local: bool,
    repo: str,
    branch: str,
    mirror_mode: str,
    custom_index_url: str,
) -> tuple[bytes, str, str]:
    raw = str(rel_or_url or "").strip()
    if not raw:
        raise ValueError("资源文件路径为空")

    if is_local:
        safe_rel = _sanitize_workshop_rel_path(raw)
        root = WORKSHOP_TEMPLATE_DIR.resolve()
        target = (root / safe_rel).resolve()
        target.relative_to(root)
        if not target.is_file():
            raise ValueError(f"本地模板中找不到文件：{safe_rel}")
        data = target.read_bytes()
        if len(data) > WORKSHOP_MAX_ASSET_BYTES:
            raise ValueError("本地模板文件超过大小限制")
        return data, "本地模板预览", target.name

    if raw.lower().startswith(("http://", "https://")):
        url = _validate_workshop_http_url(raw)
        urls = [("直连地址", url)]
        filename = Path(urllib.parse.urlparse(url).path).name or "workshop_asset"
    else:
        safe_rel = _sanitize_workshop_rel_path(raw)
        urls = _build_workshop_mirror_urls(
            repo,
            branch,
            safe_rel,
            mirror_mode=mirror_mode,
            custom_base_url=custom_index_url,
        )
        filename = Path(safe_rel).name or "workshop_asset"

    data, mirror_used, _, errors = _workshop_fetch_bytes(urls, max_bytes=WORKSHOP_MAX_ASSET_BYTES, timeout=22)
    if data is None:
        raise RuntimeError("下载资源失败：" + " | ".join(errors))
    return data, mirror_used, filename


def _workshop_download_asset_payload(body: dict) -> dict:
    item = body.get("item")
    if not isinstance(item, dict):
        raise ValueError("缺少 item 参数")
    item_type = str(item.get("type") or "").strip().lower()
    if item_type not in WORKSHOP_ALLOWED_TYPES:
        raise ValueError(f"不支持的资源分类：{item_type}")

    mirror_mode = str(body.get("mirrorMode") or "auto").strip().lower()
    is_local = mirror_mode == "local" or bool(body.get("isLocalTemplate"))
    custom_url = "" if is_local else _validate_workshop_http_url(str(body.get("customIndexUrl") or ""))
    repo = _sanitize_workshop_repo(str(body.get("repo") or WORKSHOP_DEFAULT_REPO))
    branch = _sanitize_workshop_branch(str(body.get("branch") or WORKSHOP_DEFAULT_BRANCH))
    safe_id = _sanitize_workshop_id(str(item.get("id") or ""), fallback=f"{item_type}_{int(time.time())}")

    if item_type == "plugin":
        PLUGINS_DATA_DIR.mkdir(parents=True, exist_ok=True)
        files_map = item.get("files") if isinstance(item.get("files"), dict) else {}
        single_file = str(item.get("file") or "").strip()
        download_plan: dict[str, str] = {}
        if files_map:
            for k, v in files_map.items():
                fname = Path(str(k)).name
                if not fname or fname != str(k).strip() or ".." in fname or "/" in str(k) or "\\" in str(k):
                    raise ValueError(f"插件文件名不合法：{k}")
                if Path(fname).suffix.lower() not in WORKSHOP_PLUGIN_ALLOWED_EXTS:
                    raise ValueError(f"插件不允许写入该后缀文件：{fname}")
                download_plan[fname] = str(v).strip()
        elif single_file:
            download_plan["index.js"] = single_file
        else:
            raise ValueError("插件条目缺少可下载脚本文件")

        if not any(name.lower().endswith(".js") for name in download_plan):
            raise ValueError("插件包内至少需要包含一个 .js 入口脚本")

        target_dir = (PLUGINS_DATA_DIR / safe_id).resolve()
        target_dir.relative_to(PLUGINS_DATA_DIR.resolve())
        target_dir.mkdir(parents=True, exist_ok=True)

        written: list[str] = []
        last_mirror = "本地模板预览" if is_local else ""
        for fname, rel_src in download_plan.items():
            raw_bytes, used_mirror, _ = _workshop_read_asset_bytes(
                rel_src,
                is_local=is_local,
                repo=repo,
                branch=branch,
                mirror_mode=mirror_mode,
                custom_index_url=custom_url,
            )
            last_mirror = used_mirror
            dst = (target_dir / fname).resolve()
            dst.relative_to(target_dir)
            dst.write_bytes(raw_bytes)
            written.append(fname)

        manifest_path = (target_dir / "plugin.json").resolve()
        if not manifest_path.is_file():
            entry_js = next((n for n in written if n.lower().endswith(".js")), "index.js")
            manifest = {
                "id": safe_id,
                "name": str(item.get("title") or safe_id),
                "version": str(item.get("version") or "1.0.0"),
                "author": str(item.get("author") or "社区作者"),
                "description": str(item.get("description") or ""),
                "entry": entry_js,
            }
            manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            written.append("plugin.json")

        _append_app_log("info", "创意工坊", f"已安装社区插件「{item.get('title') or safe_id}」", f"{target_dir} ({last_mirror})")
        return {
            "ok": True,
            "type": "plugin",
            "pluginId": safe_id,
            "installedDir": str(target_dir),
            "filesWritten": written,
            "mirrorUsed": last_mirror,
        }

    file_ref = str(item.get("file") or "").strip()
    if not file_ref:
        files_map = item.get("files") if isinstance(item.get("files"), dict) else {}
        if files_map:
            file_ref = next(iter(files_map.values()))
    if not file_ref:
        raise ValueError("该条目缺少 file 字段")

    raw_bytes, mirror_used, filename = _workshop_read_asset_bytes(
        file_ref,
        is_local=is_local,
        repo=repo,
        branch=branch,
        mirror_mode=mirror_mode,
        custom_index_url=custom_url,
    )
    mime, _ = mimetypes.guess_type(filename)
    if not mime:
        ext = Path(filename).suffix.lower()
        mime = {
            ".json": "application/json",
            ".txt": "text/plain",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".webp": "image/webp",
            ".svg": "image/svg+xml",
        }.get(ext, "application/octet-stream")

    _append_app_log("info", "创意工坊", f"已下载工坊资源「{item.get('title') or filename}」", f"{item_type} · {len(raw_bytes)} bytes · {mirror_used}")
    return {
        "ok": True,
        "type": item_type,
        "filename": filename,
        "mimeType": mime,
        "sizeBytes": len(raw_bytes),
        "dataBase64": base64.b64encode(raw_bytes).decode("ascii"),
        "mirrorUsed": mirror_used,
    }


def _normalize_workshop_gateway_urls(raw_url: str) -> tuple[str, str]:
    base = _validate_workshop_http_url(raw_url)
    if not base:
        raise ValueError("尚未配置投稿网关地址，请在「网关设置」中填写 Cloudflare Worker 地址")
    parsed = urllib.parse.urlparse(base)
    clean_path = parsed.path.rstrip("/")
    if clean_path.endswith("/api/submit"):
        submit_url = urllib.parse.urlunparse(parsed._replace(path=clean_path, query="", fragment=""))
        health_path = clean_path[: -len("/api/submit")] + "/health"
        health_url = urllib.parse.urlunparse(parsed._replace(path=health_path or "/health", query="", fragment=""))
    elif clean_path.endswith("/health"):
        health_url = urllib.parse.urlunparse(parsed._replace(path=clean_path, query="", fragment=""))
        submit_path = clean_path[: -len("/health")] + "/api/submit"
        submit_url = urllib.parse.urlunparse(parsed._replace(path=submit_path, query="", fragment=""))
    else:
        submit_path = (clean_path + "/api/submit") if clean_path else "/api/submit"
        health_path = (clean_path + "/health") if clean_path else "/health"
        submit_url = urllib.parse.urlunparse(parsed._replace(path=submit_path, query="", fragment=""))
        health_url = urllib.parse.urlunparse(parsed._replace(path=health_path, query="", fragment=""))
    return submit_url, health_url


def _workshop_pack_local_plugin(plugin_id: str) -> dict:
    raw_id = str(plugin_id or "").strip()
    if not raw_id or "/" in raw_id or "\\" in raw_id or ".." in raw_id:
        raise ValueError("插件 ID 非法")
    PLUGINS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    plugins_root = PLUGINS_DATA_DIR.resolve()
    target_dir = (plugins_root / raw_id).resolve()
    try:
        target_dir.relative_to(plugins_root)
    except ValueError:
        raise ValueError("插件路径越界，已拒绝读取")
    if target_dir == plugins_root or not target_dir.is_dir():
        raise ValueError(f"找不到已安装的本地插件目录：{raw_id}")

    files_out: list[dict] = []
    meta: dict = {}
    total_bytes = 0
    max_total = 2 * 1024 * 1024

    for entry in sorted(target_dir.iterdir(), key=lambda p: p.name.lower()):
        if not entry.is_file():
            continue
        if entry.suffix.lower() not in WORKSHOP_PLUGIN_ALLOWED_EXTS:
            continue
        raw_bytes = entry.read_bytes()
        total_bytes += len(raw_bytes)
        if total_bytes > max_total:
            raise ValueError("插件文件总大小超过 2 MB 上限")
        if len(files_out) >= 10:
            raise ValueError("单个插件最多允许打包 10 个文件")
        if entry.name.lower() == "plugin.json":
            try:
                parsed = json.loads(raw_bytes.decode("utf-8-sig"))
                if isinstance(parsed, dict):
                    meta = {
                        "id": str(parsed.get("id") or raw_id).strip(),
                        "name": str(parsed.get("name") or raw_id).strip(),
                        "version": str(parsed.get("version") or "1.0.0").strip(),
                        "author": str(parsed.get("author") or "").strip(),
                        "description": str(parsed.get("description") or "").strip(),
                    }
            except Exception as exc:
                raise ValueError(f"plugin.json 解析失败：{exc}")
        files_out.append({
            "filename": entry.name,
            "sizeBytes": len(raw_bytes),
            "contentBase64": base64.b64encode(raw_bytes).decode("ascii"),
        })

    if not any(f["filename"].lower().endswith(".js") for f in files_out):
        raise ValueError("该插件目录内未找到 .js 入口脚本")

    return {
        "ok": True,
        "pluginId": raw_id,
        "meta": meta,
        "totalBytes": total_bytes,
        "files": files_out,
    }


def _workshop_uninstall_local_plugin(plugin_id: str) -> dict:
    raw_id = str(plugin_id or "").strip()
    if not raw_id or "/" in raw_id or "\\" in raw_id or ".." in raw_id:
        raise ValueError("插件 ID 非法")
    safe_id = _sanitize_workshop_id(raw_id, fallback="")
    if not safe_id:
        raise ValueError("插件 ID 非法")
    PLUGINS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    plugins_root = PLUGINS_DATA_DIR.resolve()
    target_dir = (plugins_root / safe_id).resolve()
    try:
        target_dir.relative_to(plugins_root)
    except ValueError:
        raise ValueError("插件路径越界，已拒绝删除")
    if target_dir == plugins_root:
        raise ValueError("禁止删除插件根目录")
    if target_dir.is_dir():
        shutil.rmtree(target_dir)
        _append_app_log("info", "创意工坊", f"已删除社区插件目录：{safe_id}", str(target_dir))
        return {"ok": True, "removed": True, "pluginId": safe_id}

    single_name = raw_id if raw_id.lower().endswith(".js") else f"{safe_id}.js"
    single_file = (plugins_root / single_name).resolve()
    try:
        single_file.relative_to(plugins_root)
    except ValueError:
        raise ValueError("插件路径越界，已拒绝删除")
    if single_file.is_file() and single_file.suffix.lower() == ".js":
        single_file.unlink()
        _append_app_log("info", "创意工坊", f"已删除单文件插件：{single_file.name}", str(single_file))
        return {"ok": True, "removed": True, "pluginId": safe_id}

    return {"ok": True, "removed": False, "pluginId": safe_id}


def _workshop_test_gateway_payload(body: dict) -> dict:
    raw_url = str(body.get("gatewayUrl") or "").strip()
    _, health_url = _normalize_workshop_gateway_urls(raw_url)
    req = urllib.request.Request(
        health_url,
        headers={
            "Accept": "application/json",
            "User-Agent": f"NekoStage-Workshop/{__version__} (+https://github.com/MaKaBaKaReGou)",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            raw_text = resp.read(65536).decode("utf-8", errors="replace")
            info = json.loads(raw_text) if raw_text.strip() else {}
            ok = bool(info.get("ok", True)) if isinstance(info, dict) else True
            return {
                "ok": ok,
                "status": getattr(resp, "status", 200),
                "healthUrl": health_url,
                "info": info,
            }
    except urllib.error.HTTPError as exc:
        err_text = exc.read(16384).decode("utf-8", errors="replace")
        return {"ok": False, "status": exc.code, "healthUrl": health_url, "error": f"HTTP {exc.code}: {err_text[:200]}"}
    except Exception as exc:
        return {"ok": False, "healthUrl": health_url, "error": str(exc)}


def _workshop_submit_payload(body: dict) -> dict:
    raw_url = str(body.get("gatewayUrl") or "").strip()
    submit_url, _ = _normalize_workshop_gateway_urls(raw_url)
    submission = body.get("submission")
    if not isinstance(submission, dict):
        raise ValueError("缺少 submission 投稿数据")
    encoded = json.dumps(submission, ensure_ascii=False).encode("utf-8")
    if len(encoded) > WORKSHOP_MAX_SUBMIT_BYTES:
        raise ValueError(f"投稿数据包超过大小限制（{WORKSHOP_MAX_SUBMIT_BYTES // (1024 * 1024)} MB）")

    req = urllib.request.Request(
        submit_url,
        data=encoded,
        headers={
            "Content-Type": "application/json; charset=utf-8",
            "Accept": "application/json",
            "User-Agent": f"NekoStage-Workshop/{__version__} (+https://github.com/MaKaBaKaReGou)",
            "X-NekoStage-Client": f"NekoStage/{__version__}",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            raw_text = resp.read(131072).decode("utf-8", errors="replace")
            data = json.loads(raw_text) if raw_text.strip() else {}
            if not isinstance(data, dict):
                data = {"ok": True}
            if data.get("ok"):
                _append_app_log(
                    "info",
                    "创意工坊",
                    f"已提交投稿「{submission.get('title') or ''}」",
                    f"PR #{data.get('prNumber', '?')} · {data.get('prUrl', '')}",
                )
            return data
    except urllib.error.HTTPError as exc:
        raw_text = exc.read(65536).decode("utf-8", errors="replace")
        err_msg = f"投稿网关返回 HTTP {exc.code}"
        try:
            err_obj = json.loads(raw_text)
            if isinstance(err_obj, dict) and err_obj.get("error"):
                err_msg = str(err_obj["error"])
        except Exception:
            if raw_text.strip():
                err_msg = f"{err_msg}: {raw_text.strip()[:200]}"
        _append_app_log("warn", "创意工坊", f"投稿提交被拒绝（HTTP {exc.code}）", err_msg)
        return {"ok": False, "statusCode": exc.code, "error": err_msg}
    except urllib.error.URLError as exc:
        reason = getattr(exc, "reason", exc)
        _append_app_log("warn", "创意工坊", "连接投稿网关失败", str(reason))
        return {"ok": False, "statusCode": 502, "error": f"无法连接投稿网关：{reason}"}
    except Exception as exc:
        return {"ok": False, "statusCode": 502, "error": f"投稿请求失败：{exc}"}


# ==================== 应用内版本检测与一键热更新系统 ====================
_UPDATE_LOCK = threading.RLock()
_UPDATE_STATE: dict = {
    "status": "idle",  # idle | downloading | extracting | ready | applying | error
    "progress": 0,
    "downloadedBytes": 0,
    "totalBytes": 0,
    "speedBps": 0,
    "mirrorName": "",
    "targetVersion": "",
    "assetName": "",
    "message": "",
    "error": "",
    "stagingDir": "",
    "stagingMode": "",  # frozen_onedir | frozen_onefile | source
    "cancelRequested": False,
    "lastCheck": None,
}


def _detect_runtime_mode() -> str:
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        # PyInstaller --onedir 会在 exe 同级带 _internal 目录或非临时目录 APP_DIR
        if (exe_dir / "_internal").is_dir() or APP_DIR == exe_dir:
            return "frozen_onedir"
        return "frozen_onefile"
    return "source"


def _parse_semver(ver: str) -> tuple[int, ...]:
    cleaned = str(ver or "").strip().lstrip("vV")
    cleaned = cleaned.split("-", 1)[0].split("+", 1)[0]
    nums = [int(x) for x in re.findall(r"\d+", cleaned)[:4]]
    while len(nums) < 3:
        nums.append(0)
    return tuple(nums)


def _is_newer_version(latest: str, current: str = __version__) -> bool:
    if not latest:
        return False
    return _parse_semver(latest) > _parse_semver(current)


def _build_github_download_mirrors(raw_url: str, mirror_mode: str = "auto") -> list[tuple[str, str]]:
    url = str(raw_url or "").strip()
    if not url:
        return []
    mode = str(mirror_mode or "auto").strip().lower()
    is_github = url.startswith("https://github.com/") or url.startswith("https://raw.githubusercontent.com/")
    if not is_github:
        return [("直连源", url)]
    mirrors = [
        ("GHFast 国内镜像", f"https://ghfast.top/{url}"),
        ("GHProxy 国内镜像", f"https://gh-proxy.com/{url}"),
        ("GitHub 直连", url),
    ]
    if mode == "direct":
        return [mirrors[2], mirrors[0], mirrors[1]]
    if mode == "ghfast":
        return [mirrors[0], mirrors[1], mirrors[2]]
    return mirrors


def _parse_release_notes_lines(raw_notes) -> list[str]:
    if isinstance(raw_notes, list):
        return [str(x).strip() for x in raw_notes if str(x).strip()][:12]
    text = str(raw_notes or "").strip()
    if not text:
        return []
    lines: list[str] = []
    for ln in text.splitlines():
        s = re.sub(r"^\s*[-*•#>]+\s*", "", ln).strip()
        if s and not s.startswith("```"):
            lines.append(s[:220])
        if len(lines) >= 12:
            break
    return lines


def _check_app_update_payload(body: dict | None = None) -> dict:
    body = body or {}
    repo = str(body.get("repo") or UPDATE_DEFAULT_REPO).strip().strip("/")
    branch = str(body.get("branch") or UPDATE_DEFAULT_BRANCH).strip() or UPDATE_DEFAULT_BRANCH
    mirror_mode = str(body.get("mirrorMode") or "auto").strip().lower()
    if not re.match(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", repo):
        repo = UPDATE_DEFAULT_REPO

    runtime_mode = _detect_runtime_mode()
    version_urls: list[tuple[str, str, str]] = [
        ("jsDelivr CDN", f"https://cdn.jsdelivr.net/gh/{repo}@{branch}/version.json", "manifest"),
        ("GHFast 国内镜像", f"https://ghfast.top/https://raw.githubusercontent.com/{repo}/{branch}/version.json", "manifest"),
        ("GitHub Releases API", f"https://api.github.com/repos/{repo}/releases/latest", "release_api"),
        ("GitHub Raw", f"https://raw.githubusercontent.com/{repo}/{branch}/version.json", "manifest"),
    ]
    if mirror_mode == "direct":
        version_urls = [version_urls[2], version_urls[3], version_urls[0], version_urls[1]]
    elif mirror_mode == "ghfast":
        version_urls = [version_urls[1], version_urls[0], version_urls[2], version_urls[3]]

    errors: list[str] = []
    best_data: dict | None = None
    used_mirror = ""

    for name, url, kind in version_urls:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": f"NekoStage-Updater/{__version__} (+https://github.com/MaKaBaKaReGou)",
                "Accept": "application/vnd.github+json" if kind == "release_api" else "application/json",
                "Cache-Control": "no-cache",
            },
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                if getattr(resp, "status", 200) != 200:
                    errors.append(f"{name}: HTTP {getattr(resp, 'status', 0)}")
                    continue
                raw = resp.read(2 * 1024 * 1024)
                parsed = json.loads(raw.decode("utf-8-sig"))
                if not isinstance(parsed, dict):
                    errors.append(f"{name}: 返回格式无效")
                    continue
                if kind == "release_api":
                    tag = str(parsed.get("tag_name") or "").strip()
                    ver = tag.lstrip("vV")
                    if not ver:
                        errors.append(f"{name}: 缺少 tag_name")
                        continue
                    assets = parsed.get("assets") if isinstance(parsed.get("assets"), list) else []
                    chosen = None
                    for a in assets:
                        if not isinstance(a, dict):
                            continue
                        aname = str(a.get("name") or "").lower()
                        if aname.endswith(".zip") and ("win" in aname or "nekostage" in aname):
                            chosen = a
                            break
                    if chosen is None:
                        for a in assets:
                            if isinstance(a, dict) and str(a.get("name") or "").lower().endswith((".zip", ".exe")):
                                chosen = a
                                break
                    best_data = {
                        "version": ver,
                        "tag": tag or f"v{ver}",
                        "publishedAt": str(parsed.get("published_at") or "")[:10],
                        "releaseUrl": str(parsed.get("html_url") or f"https://github.com/{repo}/releases"),
                        "assetName": str((chosen or {}).get("name") or f"NekoStage-v{ver}-win64.zip"),
                        "assetSize": int((chosen or {}).get("size") or 0),
                        "downloadUrl": str((chosen or {}).get("browser_download_url") or ""),
                        "sourceZipUrl": str(parsed.get("zipball_url") or f"https://github.com/{repo}/archive/refs/tags/{tag or 'v' + ver}.zip"),
                        "notes": _parse_release_notes_lines(parsed.get("body") or parsed.get("name")),
                    }
                else:
                    ver = str(parsed.get("version") or parsed.get("tag") or "").strip().lstrip("vV")
                    if not ver:
                        errors.append(f"{name}: version 字段为空")
                        continue
                    tag = str(parsed.get("tag") or f"v{ver}").strip()
                    best_data = {
                        "version": ver,
                        "tag": tag,
                        "publishedAt": str(parsed.get("publishedAt") or "")[:10],
                        "releaseUrl": str(parsed.get("releaseUrl") or f"https://github.com/{repo}/releases/tag/{tag}"),
                        "assetName": str(parsed.get("zipAssetName") or parsed.get("assetName") or f"NekoStage-{tag}-win64.zip"),
                        "assetSize": int(parsed.get("assetSize") or 0),
                        "downloadUrl": str(parsed.get("downloadUrl") or ""),
                        "sourceZipUrl": str(parsed.get("sourceZipUrl") or f"https://github.com/{repo}/archive/refs/tags/{tag}.zip"),
                        "notes": _parse_release_notes_lines(parsed.get("notes")),
                    }
                used_mirror = name
                break
        except urllib.error.HTTPError as exc:
            errors.append(f"{name}: HTTP {exc.code}")
        except urllib.error.URLError as exc:
            errors.append(f"{name}: {getattr(exc, 'reason', exc)}")
        except Exception as exc:
            errors.append(f"{name}: {exc}")

    if best_data is None:
        err_text = "；".join(errors) if errors else "所有更新源均不可达"
        _append_app_log("warn", "版本更新", "检查在线版本失败", err_text)
        return {
            "ok": False,
            "currentVersion": __version__,
            "runtimeMode": runtime_mode,
            "repo": repo,
            "releaseUrl": f"https://github.com/{repo}/releases",
            "error": err_text,
        }

    latest_ver = best_data["version"]
    has_update = _is_newer_version(latest_ver, __version__)
    res = {
        "ok": True,
        "currentVersion": __version__,
        "latestVersion": latest_ver,
        "tag": best_data["tag"],
        "hasUpdate": has_update,
        "publishedAt": best_data["publishedAt"],
        "releaseUrl": best_data["releaseUrl"],
        "assetName": best_data["assetName"],
        "assetSize": best_data["assetSize"],
        "downloadUrl": best_data["downloadUrl"],
        "sourceZipUrl": best_data["sourceZipUrl"],
        "notes": best_data["notes"],
        "mirrorName": used_mirror,
        "runtimeMode": runtime_mode,
        "repo": repo,
        "checkedAt": time.strftime("%H:%M:%S"),
        "message": (
            f"发现新版本 v{latest_ver}（当前 v{__version__}）"
            if has_update
            else f"当前已是最新版本 v{__version__}"
        ),
    }
    with _UPDATE_LOCK:
        _UPDATE_STATE["lastCheck"] = res
    _append_app_log("info", "版本更新", res["message"], f"线路：{used_mirror}")
    return res


def _get_update_status_payload() -> dict:
    with _UPDATE_LOCK:
        snap = dict(_UPDATE_STATE)
    snap["ok"] = True
    snap["currentVersion"] = __version__
    snap["runtimeMode"] = _detect_runtime_mode()
    snap["repo"] = UPDATE_DEFAULT_REPO
    return snap


def _cancel_update_download() -> dict:
    with _UPDATE_LOCK:
        if _UPDATE_STATE.get("status") in ("downloading", "extracting"):
            _UPDATE_STATE["cancelRequested"] = True
            _UPDATE_STATE["message"] = "正在取消下载…"
    return {"ok": True}


def _check_dir_writable(folder: Path) -> bool:
    try:
        folder.mkdir(parents=True, exist_ok=True)
        probe = folder / f".neko_write_test_{os.getpid()}.tmp"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink(missing_ok=True)
        return True
    except Exception:
        return False


def _update_download_worker(
    target_version: str,
    raw_url: str,
    mirror_mode: str,
    asset_name: str,
    runtime_mode: str,
) -> None:
    try:
        UPDATE_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        safe_ver = re.sub(r"[^0-9A-Za-z._-]+", "_", target_version or "latest")
        pkg_is_exe = str(asset_name or raw_url).lower().endswith(".exe")
        pkg_path = UPDATE_CACHE_DIR / (f"NekoStage_{safe_ver}.exe" if pkg_is_exe else f"NekoStage_{safe_ver}.zip")
        staging_dir = UPDATE_CACHE_DIR / f"staging_{safe_ver}"
        if staging_dir.exists():
            shutil.rmtree(staging_dir, ignore_errors=True)
        pkg_path.unlink(missing_ok=True)

        candidates = _build_github_download_mirrors(raw_url, mirror_mode)
        if not candidates:
            raise ValueError("更新包下载地址为空")

        errors: list[str] = []
        downloaded_ok = False
        used_mirror = ""

        for m_name, url in candidates:
            with _UPDATE_LOCK:
                if _UPDATE_STATE.get("cancelRequested"):
                    raise InterruptedError("用户已取消更新下载")
                _UPDATE_STATE["mirrorName"] = m_name
                _UPDATE_STATE["message"] = f"正在通过 {m_name} 连接更新包…"
                _UPDATE_STATE["downloadedBytes"] = 0
                _UPDATE_STATE["totalBytes"] = 0
                _UPDATE_STATE["progress"] = 0
                _UPDATE_STATE["speedBps"] = 0

            req = urllib.request.Request(
                url,
                headers={
                    "User-Agent": f"NekoStage-Updater/{__version__} (+https://github.com/MaKaBaKaReGou)",
                    "Accept": "*/*",
                },
                method="GET",
            )
            try:
                with urllib.request.urlopen(req, timeout=25) as resp:
                    status = getattr(resp, "status", 200)
                    if status < 200 or status >= 300:
                        errors.append(f"{m_name}: HTTP {status}")
                        continue
                    try:
                        total_bytes = int(resp.headers.get("Content-Length") or 0)
                    except Exception:
                        total_bytes = 0
                    if total_bytes > UPDATE_MAX_PACKAGE_BYTES:
                        raise ValueError("更新包超过安全体积上限 (512 MB)")
                    with _UPDATE_LOCK:
                        _UPDATE_STATE["totalBytes"] = total_bytes
                        _UPDATE_STATE["message"] = f"正在通过 {m_name} 下载 v{target_version}…"

                    got = 0
                    t0 = time.monotonic()
                    last_tick = t0
                    with pkg_path.open("wb") as fp:
                        while True:
                            with _UPDATE_LOCK:
                                if _UPDATE_STATE.get("cancelRequested"):
                                    raise InterruptedError("用户已取消更新下载")
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            fp.write(chunk)
                            got += len(chunk)
                            if got > UPDATE_MAX_PACKAGE_BYTES:
                                raise ValueError("更新包下载体积超限 (512 MB)")
                            now = time.monotonic()
                            if now - last_tick >= 0.12:
                                elapsed = max(0.05, now - t0)
                                speed = int(got / elapsed)
                                pct = int(min(99, (got * 100) / total_bytes)) if total_bytes > 0 else 0
                                with _UPDATE_LOCK:
                                    _UPDATE_STATE["downloadedBytes"] = got
                                    _UPDATE_STATE["speedBps"] = speed
                                    _UPDATE_STATE["progress"] = pct
                                last_tick = now

                    if got < 16 * 1024:
                        errors.append(f"{m_name}: 文件过小 ({got} bytes)，可能命中错误页")
                        pkg_path.unlink(missing_ok=True)
                        continue
                    with _UPDATE_LOCK:
                        _UPDATE_STATE["downloadedBytes"] = got
                        _UPDATE_STATE["totalBytes"] = max(total_bytes, got)
                        _UPDATE_STATE["progress"] = 100
                    downloaded_ok = True
                    used_mirror = m_name
                    break
            except InterruptedError:
                pkg_path.unlink(missing_ok=True)
                raise
            except urllib.error.HTTPError as exc:
                errors.append(f"{m_name}: HTTP {exc.code}")
                pkg_path.unlink(missing_ok=True)
            except urllib.error.URLError as exc:
                errors.append(f"{m_name}: {getattr(exc, 'reason', exc)}")
                pkg_path.unlink(missing_ok=True)
            except Exception as exc:
                errors.append(f"{m_name}: {exc}")
                pkg_path.unlink(missing_ok=True)

        if not downloaded_ok:
            raise RuntimeError("所有下载线路均失败：" + "；".join(errors))

        with _UPDATE_LOCK:
            _UPDATE_STATE["status"] = "extracting"
            _UPDATE_STATE["message"] = "下载完成，正在校验并解压更新包…"

        staging_dir.mkdir(parents=True, exist_ok=True)
        final_root = staging_dir

        if pkg_is_exe:
            target_exe = staging_dir / Path(sys.executable).name
            shutil.move(str(pkg_path), str(target_exe))
            final_mode = "frozen_onefile"
        else:
            if not zipfile.is_zipfile(pkg_path):
                raise ValueError("下载的文件不是有效的 ZIP 压缩包（可能镜像返回了网页）")
            with zipfile.ZipFile(pkg_path, "r") as zf:
                bad_file = zf.testzip()
                if bad_file is not None:
                    raise ValueError(f"压缩包校验损坏：{bad_file}")
                for info in zf.infolist():
                    fixed_name = _fix_zip_member_name(info).replace("\\", "/").lstrip("/")
                    if not fixed_name or ".." in Path(fixed_name).parts:
                        continue
                    dst = (staging_dir / fixed_name).resolve()
                    dst.relative_to(staging_dir.resolve())
                    if info.is_dir() or fixed_name.endswith("/"):
                        dst.mkdir(parents=True, exist_ok=True)
                    else:
                        dst.parent.mkdir(parents=True, exist_ok=True)
                        with zf.open(info, "r") as src_fp, dst.open("wb") as out_fp:
                            shutil.copyfileobj(src_fp, out_fp)
            pkg_path.unlink(missing_ok=True)

            # 自动剥离压缩包内多余的单一顶层目录（如 NekoStage-1.0.1/ 或 NekoStage/）
            top_entries = [p for p in staging_dir.iterdir() if p.name != "__MACOSX"]
            if len(top_entries) == 1 and top_entries[0].is_dir():
                final_root = top_entries[0]

            if runtime_mode.startswith("frozen"):
                exe_hits = list(final_root.glob("*.exe"))
                if not exe_hits:
                    raise ValueError("更新包内未找到 NekoStage.exe，请前往 Release 页面核对发行包")
                final_mode = "frozen_onefile" if (runtime_mode == "frozen_onefile" and not (final_root / "_internal").is_dir()) else "frozen_onedir"
            else:
                if not ((final_root / "desktop.py").is_file() and (final_root / "index.html").is_file()):
                    raise ValueError("源码更新包内缺少 desktop.py 或 index.html")
                final_mode = "source"

        with _UPDATE_LOCK:
            _UPDATE_STATE["status"] = "ready"
            _UPDATE_STATE["progress"] = 100
            _UPDATE_STATE["stagingDir"] = str(final_root.resolve())
            _UPDATE_STATE["stagingMode"] = final_mode
            _UPDATE_STATE["error"] = ""
            _UPDATE_STATE["message"] = f"v{target_version} 已校验就绪（线路：{used_mirror}），点击即可重启安装"
        _append_app_log("info", "版本更新", f"v{target_version} 更新包下载并校验就绪", f"线路：{used_mirror} · 模式：{final_mode}")
    except InterruptedError as exc:
        with _UPDATE_LOCK:
            _UPDATE_STATE["status"] = "idle"
            _UPDATE_STATE["progress"] = 0
            _UPDATE_STATE["cancelRequested"] = False
            _UPDATE_STATE["error"] = ""
            _UPDATE_STATE["message"] = str(exc)
    except Exception as exc:
        _append_app_log("error", "版本更新", f"下载或校验更新失败：{exc}")
        with _UPDATE_LOCK:
            _UPDATE_STATE["status"] = "error"
            _UPDATE_STATE["error"] = str(exc)
            _UPDATE_STATE["message"] = f"更新失败：{exc}"


def _start_update_download_payload(body: dict) -> dict:
    runtime_mode = _detect_runtime_mode()
    target_dir = USER_DIR if runtime_mode.startswith("frozen") else APP_DIR
    if not _check_dir_writable(target_dir):
        return {
            "ok": False,
            "error": f"当前程序目录无写入权限（{target_dir}），请将软件移至非系统保护目录或手动下载覆盖。",
        }

    target_version = str(body.get("version") or "").strip().lstrip("vV")
    mirror_mode = str(body.get("mirrorMode") or "auto").strip().lower()
    asset_name = str(body.get("assetName") or "").strip()
    if runtime_mode.startswith("frozen"):
        raw_url = str(body.get("downloadUrl") or "").strip()
    else:
        raw_url = str(body.get("sourceZipUrl") or body.get("downloadUrl") or "").strip()

    if not raw_url:
        return {"ok": False, "error": "缺少可用的更新包下载地址，请稍后重试或前往 GitHub Release 手动下载"}

    with _UPDATE_LOCK:
        if _UPDATE_STATE.get("status") in ("downloading", "extracting", "applying"):
            return {"ok": False, "error": "已有更新任务正在进行中"}
        _UPDATE_STATE.update({
            "status": "downloading",
            "progress": 0,
            "downloadedBytes": 0,
            "totalBytes": 0,
            "speedBps": 0,
            "mirrorName": "",
            "targetVersion": target_version or "latest",
            "assetName": asset_name,
            "message": "正在准备下载任务…",
            "error": "",
            "stagingDir": "",
            "stagingMode": "",
            "cancelRequested": False,
        })

    t = threading.Thread(
        target=_update_download_worker,
        args=(target_version or "latest", raw_url, mirror_mode, asset_name, runtime_mode),
        daemon=True,
    )
    t.start()
    return {"ok": True, "message": "已开始后台下载更新包"}


def _apply_staged_update_payload() -> dict:
    with _UPDATE_LOCK:
        if _UPDATE_STATE.get("status") != "ready":
            return {"ok": False, "error": "更新包尚未就绪，请先完成下载"}
        staging_dir = Path(str(_UPDATE_STATE.get("stagingDir") or ""))
        staging_mode = str(_UPDATE_STATE.get("stagingMode") or _detect_runtime_mode())
        target_version = str(_UPDATE_STATE.get("targetVersion") or "")
        if not staging_dir.is_dir():
            return {"ok": False, "error": "暂存更新目录已丢失，请重新下载"}
        _UPDATE_STATE["status"] = "applying"
        _UPDATE_STATE["message"] = f"正在退出并安装 v{target_version}，稍后将自动重启…"

    pid = os.getpid()
    target_dir = USER_DIR.resolve() if staging_mode.startswith("frozen") else APP_DIR.resolve()
    cache_dir = UPDATE_CACHE_DIR.resolve()
    script_path = Path(tempfile.gettempdir()) / f"nekostage_apply_update_{pid}.cmd"

    if staging_mode == "frozen_onefile":
        exe_candidates = list(staging_dir.glob("*.exe"))
        if not exe_candidates:
            return {"ok": False, "error": "暂存目录内未找到新版 exe"}
        src_exe = exe_candidates[0].resolve()
        dst_exe = Path(sys.executable).resolve()
        relaunch_cmd = f'start "" "{dst_exe}"'
        copy_block = f'''
copy /Y "{src_exe}" "{dst_exe}.new" >nul
if errorlevel 1 goto :fail
move /Y "{dst_exe}.new" "{dst_exe}" >nul
if errorlevel 1 goto :fail
'''
    else:
        if staging_mode == "frozen_onedir":
            dst_exe = Path(sys.executable).resolve()
            relaunch_cmd = f'start "" "{dst_exe}"'
        else:
            py_exe = Path(sys.executable).resolve()
            pyw = py_exe.with_name("pythonw.exe")
            launcher = pyw if pyw.is_file() else py_exe
            relaunch_cmd = f'start "" "{launcher}" "{(target_dir / "desktop.py").resolve()}"'
        # robocopy 严格排除 data/、.webview_cache/、.venv/、.git/、startup.log，确保用户存档与配置 100% 完整保留
        copy_block = f'''
robocopy "{staging_dir}" "{target_dir}" /E /R:5 /W:1 /NP /NFL /NDL /NJH /NJS /XD data .webview_cache .venv .git __pycache__ dist build /XF startup.log
if %ERRORLEVEL% GEQ 8 goto :fail
'''

    cmd_content = f'''@echo off
chcp 65001 >nul
setlocal
set "PID={pid}"
set /a COUNT=0
:wait_loop
tasklist /FI "PID eq %PID%" 2>nul | find /I "%PID%" >nul
if not errorlevel 1 (
  set /a COUNT+=1
  if %COUNT% GEQ 40 goto :do_copy
  timeout /t 1 /nobreak >nul
  goto :wait_loop
)
:do_copy
timeout /t 1 /nobreak >nul
{copy_block}
rmdir /S /Q "{cache_dir}" 2>nul
{relaunch_cmd}
del "%~f0" 2>nul
exit /b 0
:fail
echo [NekoStage Updater] 自动覆盖失败，请关闭占用文件后重试或手动解压更新。
pause
exit /b 1
'''
    script_path.write_text(cmd_content, encoding="utf-8")

    creation_flags = 0x00000008 | 0x08000000  # DETACHED_PROCESS | CREATE_NO_WINDOW
    subprocess.Popen(
        ["cmd.exe", "/c", str(script_path)],
        creationflags=creation_flags,
        close_fds=True,
    )
    _append_app_log("info", "版本更新", f"已拉起热更新脚本，即将重启并升级至 v{target_version}")

    def _delayed_quit() -> None:
        time.sleep(0.45)
        try:
            if _ACTIVE_DESKTOP_API is not None:
                _ACTIVE_DESKTOP_API.quit_app()
        except Exception:
            pass
        time.sleep(0.8)
        os._exit(0)

    threading.Thread(target=_delayed_quit, daemon=True).start()
    return {"ok": True, "message": f"正在退出并升级至 v{target_version}，软件将在几秒后自动重启"}


def _resolve_shared_diary_dir(folder_str: str = "") -> Path:
    _ensure_data_dirs()
    raw = (folder_str or "").strip()
    if raw:
        p = Path(raw).expanduser()
        try:
            p.mkdir(parents=True, exist_ok=True)
            return p.resolve()
        except Exception:
            pass
    SHARED_DIARY_DEFAULT_DIR.mkdir(parents=True, exist_ok=True)
    return SHARED_DIARY_DEFAULT_DIR.resolve()


def _parse_diary_frontmatter(text: str) -> tuple[dict, str]:
    meta: dict = {}
    body = text
    if text.startswith("---"):
        m = re.match(r"^---\s*\r?\n(.*?)\r?\n---\s*\r?\n?(.*)$", text, re.S)
        if m:
            fm_block, body = m.group(1), m.group(2)
            for line in fm_block.splitlines():
                if ":" not in line:
                    continue
                k, v = line.split(":", 1)
                key = k.strip().lower()
                val = v.strip().strip('"').strip("'")
                if key == "tags":
                    inner = val.strip("[]")
                    meta["tags"] = [x.strip().strip('"').strip("'") for x in inner.split(",") if x.strip()]
                elif key in ("date", "source", "summary", "title", "character", "author"):
                    meta[key] = val
    return meta, body.strip()


def _scan_shared_diary_entries(folder: Path, limit: int = 24, include_self: bool = True) -> list[dict]:
    if not folder.is_dir():
        return []
    candidates: list[tuple[float, Path]] = []
    allowed_exts = {".md", ".txt", ".markdown"}
    try:
        for item in folder.iterdir():
            if item.name.startswith("."):
                continue
            if item.is_file() and item.suffix.lower() in allowed_exts:
                if item.name.lower() == "readme.txt":
                    continue
                try:
                    st = item.stat()
                    if 0 < st.st_size <= 512 * 1024:
                        candidates.append((st.st_mtime, item))
                except Exception:
                    continue
            elif item.is_dir() and not item.name.startswith("."):
                try:
                    for sub in item.iterdir():
                        if sub.is_file() and sub.suffix.lower() in allowed_exts and not sub.name.startswith("."):
                            st = sub.stat()
                            if 0 < st.st_size <= 512 * 1024:
                                candidates.append((st.st_mtime, sub))
                except Exception:
                    continue
    except Exception:
        return []

    candidates.sort(key=lambda x: x[0], reverse=True)
    results: list[dict] = []
    for mtime, fp in candidates:
        if len(results) >= limit:
            break
        try:
            raw = fp.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        meta, body = _parse_diary_frontmatter(raw)
        rel = fp.relative_to(folder).as_posix()
        src_val = str(meta.get("source") or "").strip().lower()
        is_self = src_val == "nekostage" or rel.lower().startswith("from_nekostage/")
        if is_self and not include_self:
            continue
        first_heading = ""
        for bl in body.splitlines():
            s = bl.strip()
            if s.startswith("#"):
                first_heading = s.lstrip("#").strip()
                break
        date_val = str(meta.get("date") or "").strip()
        if not date_val:
            dm = re.search(r"(\d{4})[-_]?(\d{2})[-_]?(\d{2})", fp.stem)
            if dm:
                date_val = f"{dm.group(1)}-{dm.group(2)}-{dm.group(3)}"
            else:
                date_val = time.strftime("%Y-%m-%d", time.localtime(mtime))
        title = str(meta.get("title") or first_heading or fp.stem).strip()[:80]
        summary = str(meta.get("summary") or "").strip()
        if not summary:
            plain = re.sub(r"[#>*`\[\]]+", "", body).strip()
            summary = re.sub(r"\s+", " ", plain)[:140]
        results.append({
            "relPath": rel,
            "filename": fp.name,
            "title": title,
            "date": date_val,
            "origin": "nekostage" if is_self else "external",
            "source": meta.get("source") or ("NekoStage" if is_self else "外部 AI / 本地笔记"),
            "tags": meta.get("tags") if isinstance(meta.get("tags"), list) else [],
            "summary": summary,
            "content": body[:4000],
            "updatedAt": time.strftime("%Y-%m-%d %H:%M", time.localtime(mtime)),
            "mtime": int(mtime * 1000),
        })
    return results


# ==================== 本地 OpenAI 兼容反代 / 角色桥接服务 ====================
_PROXY_LOCK = threading.RLock()
_PROXY_SERVER: ThreadingHTTPServer | None = None
_PROXY_THREAD: threading.Thread | None = None
_PROXY_LOGS: list[dict] = []
_PROXY_SYNC_QUEUE: list[dict] = []
_PROXY_CONFIG: dict = {
    "enabled": False,
    "port": 18790,
    "allowLan": False,
    "apiKey": "",
    "mode": "bridge",  # bridge: 角色灵魂桥接 | relay: 纯净上游透传
    "syncToMemory": True,
    "upstreamMode": "demo",
    "upstreamBaseUrl": "",
    "upstreamApiKey": "",
    "upstreamModel": "gpt-4o-mini",
    "reasoningEffort": "default",
    "activeCharName": "猫猫",
    "systemPrompt": "",
    "running": False,
    "actualPort": 0,
    "actualHost": "127.0.0.1",
    "lastError": "",
}


def _append_proxy_log(method: str, path: str, status: int, mode: str, elapsed_ms: int, note: str = "") -> None:
    with _PROXY_LOCK:
        _PROXY_LOGS.insert(0, {
            "time": time.strftime("%H:%M:%S"),
            "method": method,
            "path": path,
            "status": status,
            "mode": mode,
            "elapsedMs": elapsed_ms,
            "note": note[:120],
        })
        if len(_PROXY_LOGS) > 24:
            del _PROXY_LOGS[24:]


def _get_proxy_status_payload() -> dict:
    with _PROXY_LOCK:
        running = bool(_PROXY_SERVER is not None and _PROXY_CONFIG.get("running"))
        port = int(_PROXY_CONFIG.get("actualPort") or _PROXY_CONFIG.get("port") or 18790)
        host = str(_PROXY_CONFIG.get("actualHost") or "127.0.0.1")
        return {
            "ok": True,
            "enabled": bool(_PROXY_CONFIG.get("enabled")),
            "running": running,
            "port": int(_PROXY_CONFIG.get("port") or 18790),
            "actualPort": port if running else 0,
            "host": host,
            "allowLan": bool(_PROXY_CONFIG.get("allowLan")),
            "mode": str(_PROXY_CONFIG.get("mode") or "bridge"),
            "syncToMemory": bool(_PROXY_CONFIG.get("syncToMemory", True)),
            "hasApiKey": bool(str(_PROXY_CONFIG.get("apiKey") or "").strip()),
            "baseUrl": f"http://127.0.0.1:{port}/v1" if running else "",
            "activeCharName": str(_PROXY_CONFIG.get("activeCharName") or "猫猫"),
            "upstreamModel": str(_PROXY_CONFIG.get("upstreamModel") or "gpt-4o-mini"),
            "lastError": str(_PROXY_CONFIG.get("lastError") or ""),
            "pendingSyncCount": len(_PROXY_SYNC_QUEUE),
            "logs": list(_PROXY_LOGS[:12]),
        }


class OpenAIProxyHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        return

    def _send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type, x-api-key")

    def _send_json(self, status: int, obj: dict) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _check_auth(self) -> bool:
        with _PROXY_LOCK:
            expected = str(_PROXY_CONFIG.get("apiKey") or "").strip()
        if not expected:
            return True
        auth = str(self.headers.get("Authorization") or "").strip()
        xkey = str(self.headers.get("x-api-key") or "").strip()
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else auth
        return token == expected or xkey == expected

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self._send_cors_headers()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def do_GET(self) -> None:
        t0 = time.time()
        raw_path = self.path.split("?", 1)[0].rstrip("/") or "/"
        if raw_path in ("/", "/health"):
            self._send_json(200, {"ok": True, "service": "NekoStage Local OpenAI Proxy", "status": "running"})
            return
        if not self._check_auth():
            self._send_json(401, {"error": {"message": "Invalid API Key", "type": "authentication_error"}})
            _append_proxy_log("GET", raw_path, 401, "auth", int((time.time() - t0) * 1000), "密钥不匹配")
            return
        if raw_path in ("/v1/models", "/models"):
            with _PROXY_LOCK:
                upstream_model = str(_PROXY_CONFIG.get("upstreamModel") or "gpt-4o-mini").strip() or "gpt-4o-mini"
                char_name = str(_PROXY_CONFIG.get("activeCharName") or "猫猫").strip()
            now_ts = int(time.time())
            model_ids = ["nekostage-character", "nekostage-relay"]
            if upstream_model not in model_ids:
                model_ids.append(upstream_model)
            data = [
                {
                    "id": mid,
                    "object": "model",
                    "created": now_ts,
                    "owned_by": f"nekostage ({char_name})" if mid == "nekostage-character" else "nekostage-proxy",
                }
                for mid in model_ids
            ]
            self._send_json(200, {"object": "list", "data": data})
            _append_proxy_log("GET", raw_path, 200, "models", int((time.time() - t0) * 1000), f"返回 {len(data)} 个模型")
            return
        self._send_json(404, {"error": {"message": f"Unsupported endpoint: {raw_path}", "type": "invalid_request_error"}})

    def do_POST(self) -> None:
        t0 = time.time()
        raw_path = self.path.split("?", 1)[0].rstrip("/")
        if not self._check_auth():
            self._send_json(401, {"error": {"message": "Invalid API Key", "type": "authentication_error"}})
            _append_proxy_log("POST", raw_path, 401, "auth", int((time.time() - t0) * 1000), "密钥不匹配")
            return
        if raw_path not in ("/v1/chat/completions", "/chat/completions"):
            self._send_json(404, {"error": {"message": f"Unsupported endpoint: {raw_path}", "type": "invalid_request_error"}})
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
            req_body = json.loads(self.rfile.read(length).decode("utf-8")) if length > 0 else {}
        except Exception as exc:
            self._send_json(400, {"error": {"message": f"Invalid JSON body: {exc}", "type": "invalid_request_error"}})
            return

        with _PROXY_LOCK:
            cfg = dict(_PROXY_CONFIG)

        req_model = str(req_body.get("model") or "").strip()
        want_stream = bool(req_body.get("stream", False))
        messages = req_body.get("messages") if isinstance(req_body.get("messages"), list) else []
        use_bridge = (req_model == "nekostage-character") or (req_model != "nekostage-relay" and cfg.get("mode") == "bridge")
        mode_tag = "bridge" if use_bridge else "relay"

        forward_messages = list(messages)
        if use_bridge and str(cfg.get("systemPrompt") or "").strip():
            bridge_sys = {"role": "system", "content": str(cfg.get("systemPrompt"))}
            forward_messages = [bridge_sys, *forward_messages]

        upstream_url = str(cfg.get("upstreamBaseUrl") or "").strip().rstrip("/")
        upstream_key = str(cfg.get("upstreamApiKey") or "").strip()
        upstream_model = str(cfg.get("upstreamModel") or "gpt-4o-mini").strip()
        target_model = upstream_model if (not req_model or req_model in ("nekostage-character", "nekostage-relay")) else req_model

        last_user_text = ""
        for m in reversed(messages):
            if isinstance(m, dict) and m.get("role") == "user":
                c = m.get("content")
                if isinstance(c, str):
                    last_user_text = c.strip()
                    break

        # 若未配置上游 API（或处于演示模式），返回清晰的本地演示 OpenAI 响应便于测试联通
        if not upstream_url or not upstream_key or cfg.get("upstreamMode") == "demo":
            char_name = str(cfg.get("activeCharName") or "猫猫")
            demo_reply = (
                f"（来自 NekoStage 本地接口的连通演示 · 当前角色「{char_name}」）\n"
                f"我已经收到你的消息了：{last_user_text[:120] or '（空消息）'}。\n"
                f"在 NekoStage「AI 大模型」页填入真实 API 并切到 OpenAI 兼容模式后，这里就会直接由真实大模型接管回复。"
            )
            now_ts = int(time.time())
            cid = f"chatcmpl-neko-{now_ts}"
            if want_stream:
                self.send_response(200)
                self._send_cors_headers()
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                chunk = {
                    "id": cid,
                    "object": "chat.completion.chunk",
                    "created": now_ts,
                    "model": req_model or "nekostage-character",
                    "choices": [{"index": 0, "delta": {"role": "assistant", "content": demo_reply}, "finish_reason": None}],
                }
                done_chunk = {
                    "id": cid,
                    "object": "chat.completion.chunk",
                    "created": now_ts,
                    "model": req_model or "nekostage-character",
                    "choices": [{"index": 0, "delta": {}, "finish_reason": "stop"}],
                }
                self.wfile.write(f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode("utf-8"))
                self.wfile.write(f"data: {json.dumps(done_chunk, ensure_ascii=False)}\n\n".encode("utf-8"))
                self.wfile.write(b"data: [DONE]\n\n")
                self.wfile.flush()
            else:
                self._send_json(200, {
                    "id": cid,
                    "object": "chat.completion",
                    "created": now_ts,
                    "model": req_model or "nekostage-character",
                    "choices": [{
                        "index": 0,
                        "message": {"role": "assistant", "content": demo_reply},
                        "finish_reason": "stop",
                    }],
                    "usage": {"prompt_tokens": 0, "completion_tokens": len(demo_reply), "total_tokens": len(demo_reply)},
                })
            if use_bridge and cfg.get("syncToMemory") and last_user_text:
                with _PROXY_LOCK:
                    _PROXY_SYNC_QUEUE.append({
                        "userText": last_user_text[:1000],
                        "assistantText": demo_reply[:1500],
                        "charName": char_name,
                        "ts": int(time.time() * 1000),
                    })
            _append_proxy_log("POST", raw_path, 200, f"{mode_tag}/demo", int((time.time() - t0) * 1000), f"model={target_model}")
            return

        # 真实上游转发（完整保留 temperature / max_tokens / top_p 等标准参数）
        forward_payload = dict(req_body)
        forward_payload["model"] = target_model
        forward_payload["messages"] = forward_messages
        forward_payload["stream"] = want_stream

        try:
            raw_bytes = json.dumps(forward_payload, ensure_ascii=False).encode("utf-8")
            up_req = urllib.request.Request(
                f"{upstream_url}/chat/completions",
                data=raw_bytes,
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {upstream_key}",
                },
                method="POST",
            )
            with urllib.request.urlopen(up_req, timeout=120) as up_resp:
                if want_stream:
                    self.send_response(200)
                    self._send_cors_headers()
                    self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                    self.send_header("Cache-Control", "no-cache")
                    self.end_headers()
                    collected_chunks: list[str] = []
                    for line in up_resp:
                        self.wfile.write(line)
                        self.wfile.flush()
                        if use_bridge and cfg.get("syncToMemory"):
                            try:
                                sline = line.decode("utf-8", errors="ignore").strip()
                                if sline.startswith("data:") and sline != "data: [DONE]":
                                    obj = json.loads(sline[5:].strip())
                                    delta = (((obj.get("choices") or [{}])[0]).get("delta") or {}).get("content")
                                    if isinstance(delta, str):
                                        collected_chunks.append(delta)
                            except Exception:
                                pass
                    reply_text = "".join(collected_chunks).strip()
                else:
                    resp_raw = up_resp.read()
                    self.send_response(200)
                    self._send_cors_headers()
                    self.send_header("Content-Type", "application/json; charset=utf-8")
                    self.send_header("Content-Length", str(len(resp_raw)))
                    self.end_headers()
                    self.wfile.write(resp_raw)
                    reply_text = ""
                    if use_bridge and cfg.get("syncToMemory"):
                        try:
                            obj = json.loads(resp_raw.decode("utf-8", errors="replace"))
                            reply_text = str((((obj.get("choices") or [{}])[0]).get("message") or {}).get("content") or "").strip()
                        except Exception:
                            pass

            if use_bridge and cfg.get("syncToMemory") and last_user_text and reply_text:
                with _PROXY_LOCK:
                    _PROXY_SYNC_QUEUE.append({
                        "userText": last_user_text[:1000],
                        "assistantText": reply_text[:2000],
                        "charName": str(cfg.get("activeCharName") or "猫猫"),
                        "ts": int(time.time() * 1000),
                    })
                    if len(_PROXY_SYNC_QUEUE) > 40:
                        del _PROXY_SYNC_QUEUE[:-40]
            _append_proxy_log("POST", raw_path, 200, mode_tag, int((time.time() - t0) * 1000), f"→ {target_model}")
        except urllib.error.HTTPError as err:
            err_body = err.read().decode("utf-8", errors="replace")
            try:
                err_obj = json.loads(err_body)
            except Exception:
                err_obj = {"error": {"message": err_body or str(err), "type": "upstream_error"}}
            self._send_json(err.code, err_obj)
            _append_proxy_log("POST", raw_path, err.code, mode_tag, int((time.time() - t0) * 1000), f"上游 HTTP {err.code}")
        except Exception as exc:
            self._send_json(502, {"error": {"message": f"Upstream relay error: {exc}", "type": "proxy_error"}})
            _append_proxy_log("POST", raw_path, 502, mode_tag, int((time.time() - t0) * 1000), str(exc)[:80])


def _stop_proxy_server() -> None:
    global _PROXY_SERVER, _PROXY_THREAD
    with _PROXY_LOCK:
        srv = _PROXY_SERVER
        _PROXY_SERVER = None
        _PROXY_THREAD = None
        _PROXY_CONFIG["running"] = False
        _PROXY_CONFIG["actualPort"] = 0
    if srv is not None:
        try:
            srv.shutdown()
            srv.server_close()
        except Exception:
            pass


# ==================== QQ Bot (OneBot v11) 接入服务 ====================
_QQBOT_LOCK = threading.RLock()
_QQBOT_SERVER: ThreadingHTTPServer | None = None
_QQBOT_THREAD: threading.Thread | None = None
_QQBOT_INBOX: list[dict] = []
_QQBOT_LOGS: list[dict] = []
_QQBOT_CONFIG: dict = {
    "enabled": False,
    "listenPort": 18765,
    "onebotUrl": "http://127.0.0.1:3000",
    "accessToken": "",
    "webhookSecret": "",
    "allowPrivate": True,
    "allowGroup": True,
    "groupRequireAt": True,
    "allowedUsers": "",
    "allowedGroups": "",
    "syncToStage": True,
    "running": False,
    "actualPort": 0,
    "receivedCount": 0,
    "sentCount": 0,
    "lastError": "",
}


def _append_qqbot_log(kind: str, note: str, ok: bool = True) -> None:
    with _QQBOT_LOCK:
        _QQBOT_LOGS.insert(0, {
            "time": time.strftime("%H:%M:%S"),
            "kind": kind,
            "ok": bool(ok),
            "note": str(note or "")[:140],
        })
        if len(_QQBOT_LOGS) > 24:
            del _QQBOT_LOGS[24:]


def _parse_id_csv(raw: str) -> set[str]:
    return {p.strip() for p in re.split(r"[,，;\s]+", str(raw or "")) if p.strip()}


def _onebot_api_call(base_url: str, endpoint: str, payload: dict, token: str = "", timeout: int = 10) -> dict:
    url = base_url.rstrip("/") + "/" + endpoint.lstrip("/")
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        url,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")
        return json.loads(raw) if raw.strip() else {"status": "ok"}


def _extract_onebot_text_and_at(evt: dict) -> tuple[str, bool]:
    self_id = str(evt.get("self_id") or "").strip()
    msg = evt.get("message")
    raw_msg = str(evt.get("raw_message") or "")
    mentioned_self = False
    parts: list[str] = []
    if isinstance(msg, list):
        for seg in msg:
            if not isinstance(seg, dict):
                continue
            stype = str(seg.get("type") or "")
            sdata = seg.get("data") if isinstance(seg.get("data"), dict) else {}
            if stype == "text":
                parts.append(str(sdata.get("text") or ""))
            elif stype == "at":
                qq = str(sdata.get("qq") or "").strip()
                if self_id and qq == self_id:
                    mentioned_self = True
                elif qq == "all":
                    mentioned_self = True
            elif stype == "image":
                parts.append("[图片]")
            elif stype == "face":
                parts.append("[表情]")
        text = "".join(parts).strip()
    else:
        src = str(msg) if isinstance(msg, str) else raw_msg
        if self_id and f"[CQ:at,qq={self_id}" in src:
            mentioned_self = True
        text = re.sub(r"\[CQ:at,[^\]]+\]", "", src)
        text = re.sub(r"\[CQ:image,[^\]]+\]", "[图片]", text)
        text = re.sub(r"\[CQ:[^\]]+\]", "", text).strip()
    return text, mentioned_self


def _ingest_onebot_event(evt: dict, headers) -> tuple[bool, str]:
    if not isinstance(evt, dict):
        return False, "not_dict"
    with _QQBOT_LOCK:
        cfg = dict(_QQBOT_CONFIG)
    secret = str(cfg.get("webhookSecret") or "").strip()
    if secret:
        auth = str(headers.get("Authorization") or "").strip()
        token = auth[7:].strip() if auth.lower().startswith("bearer ") else auth
        x_tok = str(headers.get("X-Self-Token") or headers.get("X-Webhook-Secret") or "").strip()
        if token != secret and x_tok != secret:
            _append_qqbot_log("AUTH", "Webhook 密钥不匹配，已拦截上报事件", False)
            return False, "unauthorized"

    post_type = str(evt.get("post_type") or "")
    if post_type != "message":
        return False, f"ignored_{post_type or 'unknown'}"

    msg_type = str(evt.get("message_type") or "private").strip().lower()
    user_id = str(evt.get("user_id") or "").strip()
    self_id = str(evt.get("self_id") or "").strip()
    group_id = str(evt.get("group_id") or "").strip()
    if user_id and self_id and user_id == self_id:
        return False, "self_message"

    if msg_type == "private":
        if not cfg.get("allowPrivate", True):
            return False, "private_disabled"
        allow_u = _parse_id_csv(cfg.get("allowedUsers", ""))
        if allow_u and user_id not in allow_u:
            return False, "user_not_in_whitelist"
    elif msg_type == "group":
        if not cfg.get("allowGroup", True):
            return False, "group_disabled"
        allow_g = _parse_id_csv(cfg.get("allowedGroups", ""))
        if allow_g and group_id not in allow_g:
            return False, "group_not_in_whitelist"
    else:
        return False, "unsupported_type"

    text, mentioned = _extract_onebot_text_and_at(evt)
    if msg_type == "group" and cfg.get("groupRequireAt", True) and not mentioned:
        return False, "group_missing_at"
    if not text:
        return False, "empty_text"

    sender = evt.get("sender") if isinstance(evt.get("sender"), dict) else {}
    sender_name = str(sender.get("card") or sender.get("nickname") or user_id or "QQ用户").strip()
    item = {
        "id": f"qq-{int(time.time() * 1000)}-{random.randint(100, 999)}",
        "ts": int(time.time() * 1000),
        "messageType": msg_type,
        "userId": user_id,
        "groupId": group_id,
        "selfId": self_id,
        "senderName": sender_name,
        "text": text[:1500],
    }
    with _QQBOT_LOCK:
        _QQBOT_INBOX.append(item)
        if len(_QQBOT_INBOX) > 50:
            del _QQBOT_INBOX[:-50]
        _QQBOT_CONFIG["receivedCount"] = int(_QQBOT_CONFIG.get("receivedCount") or 0) + 1
    scope = f"群{group_id}/{sender_name}" if msg_type == "group" else f"私聊/{sender_name}"
    _append_qqbot_log("RECV", f"← {scope}: {text[:42]}", True)
    return True, "queued"


def _get_qqbot_status_payload() -> dict:
    with _QQBOT_LOCK:
        running = bool(_QQBOT_SERVER is not None and _QQBOT_CONFIG.get("running"))
        port = int(_QQBOT_CONFIG.get("actualPort") or _QQBOT_CONFIG.get("listenPort") or 18765)
        return {
            "ok": True,
            "enabled": bool(_QQBOT_CONFIG.get("enabled")),
            "running": running,
            "listenPort": int(_QQBOT_CONFIG.get("listenPort") or 18765),
            "actualPort": port if running else 0,
            "webhookUrl": f"http://127.0.0.1:{port}/onebot",
            "onebotUrl": str(_QQBOT_CONFIG.get("onebotUrl") or "http://127.0.0.1:3000"),
            "hasAccessToken": bool(str(_QQBOT_CONFIG.get("accessToken") or "").strip()),
            "allowPrivate": bool(_QQBOT_CONFIG.get("allowPrivate", True)),
            "allowGroup": bool(_QQBOT_CONFIG.get("allowGroup", True)),
            "groupRequireAt": bool(_QQBOT_CONFIG.get("groupRequireAt", True)),
            "allowedUsers": str(_QQBOT_CONFIG.get("allowedUsers") or ""),
            "allowedGroups": str(_QQBOT_CONFIG.get("allowedGroups") or ""),
            "syncToStage": bool(_QQBOT_CONFIG.get("syncToStage", True)),
            "receivedCount": int(_QQBOT_CONFIG.get("receivedCount") or 0),
            "sentCount": int(_QQBOT_CONFIG.get("sentCount") or 0),
            "pendingCount": len(_QQBOT_INBOX),
            "lastError": str(_QQBOT_CONFIG.get("lastError") or ""),
            "logs": list(_QQBOT_LOGS[:12]),
        }


class QQBotWebhookHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt: str, *args) -> None:
        return

    def _send_json(self, status: int, obj: dict) -> None:
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        self._send_json(200, {"ok": True, "service": "NekoStage OneBot v11 Webhook Receiver"})

    def do_POST(self) -> None:
        try:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            evt = json.loads(raw.decode("utf-8"))
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})
            return
        accepted, reason = _ingest_onebot_event(evt, self.headers)
        self._send_json(200, {"ok": True, "accepted": accepted, "reason": reason})


def _stop_qqbot_server() -> None:
    global _QQBOT_SERVER, _QQBOT_THREAD
    with _QQBOT_LOCK:
        srv = _QQBOT_SERVER
        _QQBOT_SERVER = None
        _QQBOT_THREAD = None
        _QQBOT_CONFIG["running"] = False
        _QQBOT_CONFIG["actualPort"] = 0
    if srv is not None:
        try:
            srv.shutdown()
            srv.server_close()
        except Exception:
            pass


def _apply_qqbot_config(cfg_in: dict) -> dict:
    global _QQBOT_SERVER, _QQBOT_THREAD
    with _QQBOT_LOCK:
        prev_running = bool(_QQBOT_SERVER is not None and _QQBOT_CONFIG.get("running"))
        prev_port = int(_QQBOT_CONFIG.get("actualPort") or 0)
        if "enabled" in cfg_in:
            _QQBOT_CONFIG["enabled"] = bool(cfg_in["enabled"])
        if "listenPort" in cfg_in:
            try:
                p = int(cfg_in["listenPort"])
                if 1024 <= p <= 65535:
                    _QQBOT_CONFIG["listenPort"] = p
            except Exception:
                pass
        for k in ("onebotUrl", "accessToken", "webhookSecret", "allowedUsers", "allowedGroups"):
            if k in cfg_in:
                _QQBOT_CONFIG[k] = str(cfg_in.get(k) or "").strip()
        for k in ("allowPrivate", "allowGroup", "groupRequireAt", "syncToStage"):
            if k in cfg_in:
                _QQBOT_CONFIG[k] = bool(cfg_in[k])
        want_enabled = bool(_QQBOT_CONFIG.get("enabled"))
        want_port = int(_QQBOT_CONFIG.get("listenPort") or 18765)

    if not want_enabled:
        _stop_qqbot_server()
        with _QQBOT_LOCK:
            _QQBOT_CONFIG["lastError"] = ""
        return _get_qqbot_status_payload()

    if prev_running and prev_port == want_port:
        return _get_qqbot_status_payload()

    _stop_qqbot_server()
    try:
        srv = ThreadingHTTPServer(("127.0.0.1", want_port), QQBotWebhookHandler)
        t = threading.Thread(target=srv.serve_forever, daemon=True, name="NekoStageQQBot")
        t.start()
        with _QQBOT_LOCK:
            _QQBOT_SERVER = srv
            _QQBOT_THREAD = t
            _QQBOT_CONFIG["running"] = True
            _QQBOT_CONFIG["actualPort"] = want_port
            _QQBOT_CONFIG["lastError"] = ""
        _append_qqbot_log("START", f"OneBot 上报接收端已监听 127.0.0.1:{want_port}/onebot", True)
    except Exception as exc:
        with _QQBOT_LOCK:
            _QQBOT_CONFIG["running"] = False
            _QQBOT_CONFIG["actualPort"] = 0
            _QQBOT_CONFIG["lastError"] = str(exc)
        _append_qqbot_log("ERROR", f"端口 {want_port} 启动失败：{exc}", False)
    return _get_qqbot_status_payload()


# ==================== QQ Bot 原生 QQ 直连（LuckyLillia 原生内核 / Lagrange 备选 / 免托管探测） ====================
_QQBOT_MANAGED_LOCK = threading.RLock()
_QQBOT_MANAGED_PROC: subprocess.Popen | None = None
_QQBOT_MANAGED_LOGS: list[str] = []
_QQBOT_MANAGED_STATE: dict = {
    "engine": "luckylillia",  # 'luckylillia' (原生 QQ 内核推荐) | 'lagrange' (轻量免装)
    "installing": False,
    "installProgress": 0,
    "installMessage": "",
    "installError": "",
    "lastError": "",
    "signServerUrl": "https://sign.lagrangecore.org/api/sign/30366",
    "nativeQqPath": "",
    "webuiPort": 3080,
    "loginUserId": "",
    "loginNickname": "",
    "lastProbeTs": 0.0,
    "startedAt": 0.0,
}

_LUCKYLILLIA_DIR = QQBOT_DATA_DIR / "luckylillia"
_LUCKYLILLIA_FALLBACK_URLS = [
    "https://ghfast.top/https://github.com/LLOneBot/LuckyLilliaBot/releases/download/v9.2.3/LuckyLillia-CLI-win-x64.zip",
    "https://github.com/LLOneBot/LuckyLilliaBot/releases/download/v9.2.3/LuckyLillia-CLI-win-x64.zip",
]

_LAGRANGE_FALLBACK_URLS = [
    "https://ghfast.top/https://github.com/LagrangeDev/Lagrange.Core/releases/download/nightly/Lagrange.OneBot_win-x64_net9.0_SelfContained.zip",
    "https://ghfast.top/https://github.com/LagrangeDev/Lagrange.Core/releases/download/nightly/Lagrange.OneBot_win-x64_net9.0_SelfContained.tar.gz",
    "https://ghfast.top/https://github.com/LagrangeDev/Lagrange.Core/releases/download/nightly/Lagrange.OneBot_win-x64_net8.0_SelfContained.tar.gz",
    "https://github.com/LagrangeDev/Lagrange.Core/releases/download/nightly/Lagrange.OneBot_win-x64_net9.0_SelfContained.zip",
    "https://github.com/LagrangeDev/Lagrange.Core/releases/download/nightly/Lagrange.OneBot_win-x64_net9.0_SelfContained.tar.gz",
    "https://github.com/LagrangeDev/Lagrange.Core/releases/download/nightly/Lagrange.OneBot_win-x64_net8.0_SelfContained.tar.gz",
]


def _detect_local_ntqq_path() -> str:
    """探测本机已安装的 64 位官方原生 QQ (NTQQ) 客户端路径。"""
    candidates: list[Path] = []
    try:
        import winreg  # type: ignore

        reg_checks = [
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Tencent\QQNT", "Install"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Tencent\QQNT", "Install"),
            (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Tencent\QQNT", "Install"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\QQ", "UninstallString"),
            (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\QQ", "UninstallString"),
        ]
        for root_key, subkey, val_name in reg_checks:
            try:
                with winreg.OpenKey(root_key, subkey) as k:
                    raw_val, _ = winreg.QueryValueEx(k, val_name)
                    s = str(raw_val or "").strip().strip('"')
                    if not s:
                        continue
                    p = Path(s)
                    if p.is_file() and p.name.lower() == "qq.exe":
                        candidates.append(p)
                    elif p.is_file():
                        candidates.append(p.parent / "QQ.exe")
                    elif p.is_dir():
                        candidates.append(p / "QQ.exe")
            except Exception:
                continue
    except Exception:
        pass

    for fixed in (
        r"C:\Program Files\Tencent\QQNT\QQ.exe",
        r"C:\Program Files (x86)\Tencent\QQNT\QQ.exe",
        r"D:\Program Files\Tencent\QQNT\QQ.exe",
        r"D:\Tencent\QQNT\QQ.exe",
        r"D:\QQNT\QQ.exe",
        r"D:\QQ.exe",
        r"E:\Tencent\QQNT\QQ.exe",
    ):
        candidates.append(Path(fixed))

    seen: set[str] = set()
    for cand in candidates:
        try:
            key = str(cand).lower()
            if key in seen:
                continue
            seen.add(key)
            if cand.is_file() and (cand.parent / "versions").is_dir():
                return str(cand.resolve())
        except Exception:
            continue
    for cand in candidates:
        try:
            if cand.is_file():
                return str(cand.resolve())
        except Exception:
            continue
    return ""


def _tcp_port_open(host: str, port: int, timeout: float = 0.35) -> bool:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except Exception:
        return False


def _discover_local_onebot_endpoints(extra_ports: list[int] | None = None) -> dict:
    """免托管自动探测本机已运行的 LuckyLillia / NapCatQQ / LLOneBot / Lagrange OneBot v11 端口。"""
    from concurrent.futures import ThreadPoolExecutor

    with _QQBOT_LOCK:
        cur_url = str(_QQBOT_CONFIG.get("onebotUrl") or "http://127.0.0.1:3000").strip()
        token = str(_QQBOT_CONFIG.get("accessToken") or "").strip()

    ports: list[int] = []
    try:
        parsed = urllib.parse.urlparse(cur_url)
        if parsed.port:
            ports.append(int(parsed.port))
    except Exception:
        pass
    for p in (extra_ports or []) + [3000, 3001, 5700, 8080, 6700]:
        if isinstance(p, int) and 1024 <= p <= 65535 and p not in ports:
            ports.append(p)

    def _probe_port(port: int) -> dict | None:
        if not _tcp_port_open("127.0.0.1", port, timeout=0.35):
            return None
        base = f"http://127.0.0.1:{port}"
        try:
            res = _onebot_api_call(base, "/get_login_info", {}, token=token, timeout=1.0)
            data = res.get("data") if isinstance(res.get("data"), dict) else {}
            uid = str(data.get("user_id") or "").strip()
            nick = str(data.get("nickname") or "").strip()
            if uid and uid != "0":
                return {
                    "url": base,
                    "port": port,
                    "userId": uid,
                    "nickname": nick or uid,
                    "status": "online",
                }
        except Exception:
            pass
        return None

    found: list[dict] = []
    with ThreadPoolExecutor(max_workers=min(6, max(1, len(ports)))) as ex:
        for item in ex.map(_probe_port, ports):
            if item is not None:
                found.append(item)

    native_qq = _detect_local_ntqq_path()
    webui_port = int(_QQBOT_MANAGED_STATE.get("webuiPort") or 3080)
    webui_running = _tcp_port_open("127.0.0.1", webui_port, timeout=0.3)
    return {
        "ok": True,
        "endpoints": found,
        "nativeQqPath": native_qq,
        "webuiRunning": webui_running,
        "webuiUrl": f"http://127.0.0.1:{webui_port}",
    }


def _find_luckylillia_launcher() -> Path | None:
    _LUCKYLILLIA_DIR.mkdir(parents=True, exist_ok=True)
    bin_dir = _LUCKYLILLIA_DIR / "bin"
    if bin_dir.is_dir():
        for p in sorted(bin_dir.glob("*.exe")):
            if p.is_file():
                return p
    cmd = _LUCKYLILLIA_DIR / "LuckyLillia.cmd"
    if cmd.is_file():
        return cmd
    direct_exe = _LUCKYLILLIA_DIR / "LuckyLillia.exe"
    if direct_exe.is_file():
        return direct_exe
    for p in _LUCKYLILLIA_DIR.rglob("LuckyLillia.cmd"):
        if p.is_file():
            return p
    return None


def _write_luckylillia_config(
    work_dir: Path,
    onebot_port: int = 3000,
    listen_port: int = 18765,
    webui_port: int = 3080,
    access_token: str = "",
    webhook_secret: str = "",
) -> Path:
    data_dir = work_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    cfg = {
        "webui": {
            "enable": True,
            "host": "127.0.0.1",
            "port": int(webui_port),
        },
        "ob11": {
            "enable": True,
            "connect": [
                {
                    "type": "http",
                    "enable": True,
                    "host": "127.0.0.1",
                    "port": int(onebot_port),
                    "token": access_token,
                    "reportSelfMessage": False,
                    "reportOfflineMessage": False,
                    "messageFormat": "array",
                    "debug": False,
                },
                {
                    "type": "http-post",
                    "enable": True,
                    "url": f"http://127.0.0.1:{int(listen_port)}/onebot",
                    "enableHeart": True,
                    "heartInterval": 15000,
                    "token": webhook_secret,
                    "reportSelfMessage": False,
                    "reportOfflineMessage": False,
                    "messageFormat": "array",
                    "debug": False,
                },
            ],
        },
        "log": True,
        "logLevel": "info",
    }
    def_path = data_dir / "default_config.json"
    def_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    main_cfg_path = data_dir / "config.json"
    if not main_cfg_path.is_file():
        main_cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return def_path


def _resolve_luckylillia_download_urls(custom_url: str = "") -> list[str]:
    urls: list[str] = []
    if custom_url:
        urls.append(custom_url)
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/LLOneBot/LuckyLilliaBot/releases/latest",
            headers={"User-Agent": "NekoStage-QQBot-Installer/1.1", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            rel = json.loads(resp.read().decode("utf-8", errors="replace"))
        assets = rel.get("assets") if isinstance(rel.get("assets"), list) else []
        for a in assets:
            name = str(a.get("name") or "")
            dl = str(a.get("browser_download_url") or "")
            if name == "LuckyLillia-CLI-win-x64.zip" and dl:
                urls.append(f"https://ghfast.top/{dl}")
                urls.append(dl)
    except Exception:
        pass
    for u in _LUCKYLILLIA_FALLBACK_URLS:
        if u not in urls:
            urls.append(u)
    return urls


def _append_managed_qq_log(line: str) -> None:
    cleaned = re.sub(r"\x1b\[[0-9;]*[A-Za-z]", "", str(line or "")).strip()
    if not cleaned:
        return
    if any(ch in cleaned for ch in ("█", "▀", "▄")) and len(cleaned) > 16:
        return
    with _QQBOT_MANAGED_LOCK:
        _QQBOT_MANAGED_LOGS.append(cleaned[:200])
        if len(_QQBOT_MANAGED_LOGS) > 40:
            del _QQBOT_MANAGED_LOGS[:-40]


def _find_lagrange_exe() -> Path | None:
    QQBOT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    direct = QQBOT_DATA_DIR / "Lagrange.OneBot.exe"
    if direct.is_file():
        return direct
    for p in QQBOT_DATA_DIR.rglob("Lagrange.OneBot.exe"):
        if p.is_file():
            return p
    return None


def _find_qqbot_qr_file() -> Path | None:
    exe = _find_lagrange_exe()
    search_dirs = []
    if exe is not None:
        search_dirs.append(exe.parent)
    if QQBOT_DATA_DIR not in search_dirs:
        search_dirs.append(QQBOT_DATA_DIR)
    for d in search_dirs:
        for name in ("qr-0.png", "qrcode.png"):
            cand = d / name
            if cand.is_file() and cand.stat().st_size > 200:
                return cand
        try:
            for cand in sorted(d.glob("qr-*.png"), key=lambda x: x.stat().st_mtime, reverse=True):
                if cand.is_file() and cand.stat().st_size > 200:
                    return cand
        except Exception:
            pass
    return None


def _is_qqbot_managed_running() -> bool:
    with _QQBOT_MANAGED_LOCK:
        return _QQBOT_MANAGED_PROC is not None and _QQBOT_MANAGED_PROC.poll() is None


def _write_lagrange_appsettings(
    work_dir: Path,
    onebot_port: int = 3000,
    listen_port: int = 18765,
    access_token: str = "",
    webhook_secret: str = "",
    sign_server_url: str = "",
) -> Path:
    cfg_path = work_dir / "appsettings.json"
    existing: dict = {}
    if cfg_path.is_file():
        try:
            loaded = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            if isinstance(loaded, dict):
                existing = loaded
        except Exception:
            existing = {}

    sign_url = (
        sign_server_url.strip()
        or str(existing.get("SignServerUrl") or "").strip()
        or str(_QQBOT_MANAGED_STATE.get("signServerUrl") or "https://sign.lagrangecore.org/api/sign/30366")
    )
    account = existing.get("Account") if isinstance(existing.get("Account"), dict) else {}
    account.setdefault("Uin", 0)
    account.setdefault("Password", "")
    account.setdefault("Protocol", "Linux")
    account["AutoReconnect"] = True
    account["GetOptimumServer"] = True

    message_cfg = existing.get("Message") if isinstance(existing.get("Message"), dict) else {}
    message_cfg["IgnoreSelf"] = True
    message_cfg["StringPost"] = False

    qrcode_cfg = existing.get("QrCode") if isinstance(existing.get("QrCode"), dict) else {}
    qrcode_cfg["ConsoleCompatibilityMode"] = False

    new_cfg = dict(existing)
    new_cfg.setdefault("Logging", {
        "LogLevel": {
            "Default": "Information",
            "Microsoft": "Warning",
            "Microsoft.Hosting.Lifetime": "Information",
        }
    })
    new_cfg["SignServerUrl"] = sign_url
    new_cfg.setdefault("SignProxyUrl", "")
    new_cfg.setdefault("MusicSignServerUrl", "")
    new_cfg["Account"] = account
    new_cfg["Message"] = message_cfg
    new_cfg["QrCode"] = qrcode_cfg
    new_cfg["Implementations"] = [
        {
            "Type": "HttpServer",
            "Host": "127.0.0.1",
            "Port": int(onebot_port),
            "AccessToken": access_token,
        },
        {
            "Type": "HttpPost",
            "Host": "127.0.0.1",
            "Port": int(listen_port),
            "Suffix": "/onebot",
            "HeartBeatInterval": 5000,
            "AccessToken": webhook_secret,
        },
    ]
    cfg_path.write_text(json.dumps(new_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg_path


def _resolve_lagrange_download_urls(custom_url: str = "") -> list[str]:
    urls: list[str] = []
    if custom_url:
        urls.append(custom_url)
    try:
        req = urllib.request.Request(
            "https://api.github.com/repos/LagrangeDev/Lagrange.Core/releases/tags/nightly",
            headers={"User-Agent": "NekoStage-QQBot-Installer/1.0", "Accept": "application/vnd.github+json"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            rel = json.loads(resp.read().decode("utf-8", errors="replace"))
        assets = rel.get("assets") if isinstance(rel.get("assets"), list) else []
        matched = []
        for a in assets:
            name = str(a.get("name") or "")
            dl = str(a.get("browser_download_url") or "")
            if "Lagrange.OneBot" in name and "win-x64" in name and "SelfContained" in name and dl:
                priority = 0 if name.lower().endswith(".zip") else 1
                matched.append((priority, dl))
        matched.sort(key=lambda x: x[0])
        for _, dl in matched:
            urls.append(f"https://ghfast.top/{dl}")
            urls.append(dl)
    except Exception:
        pass
    for u in _LAGRANGE_FALLBACK_URLS:
        if u not in urls:
            urls.append(u)
    return urls


def _extract_lagrange_archive(archive_path: Path, dest_dir: Path) -> Path:
    low = archive_path.name.lower()
    if low.endswith(".zip"):
        with zipfile.ZipFile(archive_path, "r") as zf:
            zf.extractall(dest_dir)
    elif low.endswith(".tar.gz") or low.endswith(".tgz"):
        with tarfile.open(archive_path, "r:gz") as tf:
            tf.extractall(dest_dir)
    else:
        raise RuntimeError(f"不支持的压缩格式：{archive_path.name}")
    exe = _find_lagrange_exe()
    if exe is None:
        raise RuntimeError("解压完成但未找到 Lagrange.OneBot.exe")
    return exe


def _qqbot_install_worker(custom_url: str = "", engine: str = "luckylillia") -> None:
    eng = "lagrange" if str(engine or "").strip().lower() == "lagrange" else "luckylillia"
    eng_label = "Lagrange.OneBot" if eng == "lagrange" else "LuckyLillia 原生 QQ 内核端"
    try:
        QQBOT_DATA_DIR.mkdir(parents=True, exist_ok=True)
        with _QQBOT_MANAGED_LOCK:
            _QQBOT_MANAGED_STATE["engine"] = eng
            _QQBOT_MANAGED_STATE["installMessage"] = f"正在查询 {eng_label} 最新版下载地址…"
            _QQBOT_MANAGED_STATE["installProgress"] = 5
            _QQBOT_MANAGED_STATE["installError"] = ""

        urls = _resolve_lagrange_download_urls(custom_url=custom_url) if eng == "lagrange" else _resolve_luckylillia_download_urls(custom_url=custom_url)
        last_err = ""
        downloaded_file: Path | None = None

        for idx, url in enumerate(urls):
            try:
                is_mirror = "ghfast.top" in url
                label = "镜像源" if is_mirror else "GitHub 官方源"
                with _QQBOT_MANAGED_LOCK:
                    _QQBOT_MANAGED_STATE["installMessage"] = f"正在从{label}下载 {eng_label} ({idx + 1}/{len(urls)})…"
                    _QQBOT_MANAGED_STATE["installProgress"] = 10
                req = urllib.request.Request(url, headers={"User-Agent": "NekoStage-QQBot-Installer/1.1"})
                with urllib.request.urlopen(req, timeout=25) as resp:
                    total = int(resp.headers.get("Content-Length") or 0)
                    ext = ".tar.gz" if ".tar.gz" in url.lower() else ".zip"
                    tmp_path = QQBOT_DATA_DIR / f"_{eng}_download{ext}"
                    got = 0
                    with tmp_path.open("wb") as fp:
                        while True:
                            chunk = resp.read(131072)
                            if not chunk:
                                break
                            fp.write(chunk)
                            got += len(chunk)
                            if total > 0:
                                pct = min(88, 10 + int((got / total) * 78))
                            else:
                                pct = min(85, 10 + int(got / (1024 * 1024) * 8))
                            with _QQBOT_MANAGED_LOCK:
                                _QQBOT_MANAGED_STATE["installProgress"] = pct
                                mb = got / (1024 * 1024)
                                _QQBOT_MANAGED_STATE["installMessage"] = f"正在下载 {eng_label}（{mb:.1f} MB）…"
                    if got < 1024 * 300:
                        raise RuntimeError("下载文件体积异常偏小，切换下一个源")
                    downloaded_file = tmp_path
                    break
            except Exception as exc:
                last_err = str(exc)
                continue

        if downloaded_file is None:
            raise RuntimeError(f"自动下载失败（可点击「打开目录」手动放置协议端）：{last_err}")

        with _QQBOT_MANAGED_LOCK:
            _QQBOT_MANAGED_STATE["installProgress"] = 92
            _QQBOT_MANAGED_STATE["installMessage"] = f"下载完成，正在解压 {eng_label}…"

        if eng == "lagrange":
            exe = _extract_lagrange_archive(downloaded_file, QQBOT_DATA_DIR)
        else:
            _LUCKYLILLIA_DIR.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(downloaded_file, "r") as zf:
                zf.extractall(_LUCKYLILLIA_DIR)
            exe = _find_luckylillia_launcher()
            if exe is None:
                raise RuntimeError("解压完成但未找到 LuckyLillia 启动器")

        try:
            downloaded_file.unlink(missing_ok=True)
        except Exception:
            pass
        with _QQBOT_MANAGED_LOCK:
            _QQBOT_MANAGED_STATE["installProgress"] = 100
            _QQBOT_MANAGED_STATE["installMessage"] = f"已就绪：{exe.name}"
            _QQBOT_MANAGED_STATE["installError"] = ""
        _append_qqbot_log("INSTALL", f"已自动安装 {eng_label}", True)
    except Exception as exc:
        with _QQBOT_MANAGED_LOCK:
            _QQBOT_MANAGED_STATE["installError"] = str(exc)
            _QQBOT_MANAGED_STATE["installMessage"] = f"安装失败：{exc}"
        _append_qqbot_log("INSTALL", f"{eng_label} 安装失败：{exc}", False)
    finally:
        with _QQBOT_MANAGED_LOCK:
            _QQBOT_MANAGED_STATE["installing"] = False


def _start_qqbot_managed_install(custom_url: str = "", engine: str = "") -> dict:
    with _QQBOT_MANAGED_LOCK:
        if _QQBOT_MANAGED_STATE.get("installing"):
            return _get_qqbot_managed_status()
        eng = "lagrange" if str(engine or _QQBOT_MANAGED_STATE.get("engine") or "").strip().lower() == "lagrange" else "luckylillia"
        _QQBOT_MANAGED_STATE["engine"] = eng
        _QQBOT_MANAGED_STATE["installing"] = True
        _QQBOT_MANAGED_STATE["installProgress"] = 2
        _QQBOT_MANAGED_STATE["installMessage"] = f"准备下载 {'Lagrange.OneBot' if eng == 'lagrange' else 'LuckyLillia 原生 QQ 内核端 (约 4 MB)'}…"
        _QQBOT_MANAGED_STATE["installError"] = ""
    t = threading.Thread(target=_qqbot_install_worker, args=(custom_url, eng), daemon=True, name="NekoStageQQInstall")
    t.start()
    return _get_qqbot_managed_status()


def _qqbot_proc_log_reader(proc: subprocess.Popen) -> None:
    try:
        if proc.stdout is None:
            return
        for raw_line in proc.stdout:
            if not raw_line:
                break
            try:
                text = raw_line.decode("utf-8", errors="replace")
            except Exception:
                text = str(raw_line)
            _append_managed_qq_log(text)
    except Exception:
        pass


def _stop_qqbot_managed() -> None:
    global _QQBOT_MANAGED_PROC
    with _QQBOT_MANAGED_LOCK:
        proc = _QQBOT_MANAGED_PROC
        _QQBOT_MANAGED_PROC = None
        _QQBOT_MANAGED_STATE["loginUserId"] = ""
        _QQBOT_MANAGED_STATE["loginNickname"] = ""
        _QQBOT_MANAGED_STATE["lastProbeTs"] = 0.0
    if proc is not None:
        try:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=4)
                except Exception:
                    proc.kill()
        except Exception:
            pass


def _start_qqbot_managed_process(
    force_relogin: bool = False,
    sign_server_url: str = "",
    onebot_port=None,
    listen_port=None,
    engine: str = "",
    native_qq_path: str = "",
) -> dict:
    global _QQBOT_MANAGED_PROC
    with _QQBOT_MANAGED_LOCK:
        eng = "lagrange" if str(engine or _QQBOT_MANAGED_STATE.get("engine") or "").strip().lower() == "lagrange" else "luckylillia"
        _QQBOT_MANAGED_STATE["engine"] = eng

    with _QQBOT_LOCK:
        cur_listen = int(listen_port or _QQBOT_CONFIG.get("listenPort") or 18765)
        cur_onebot_url = str(_QQBOT_CONFIG.get("onebotUrl") or "http://127.0.0.1:3000").strip()
        access_token = str(_QQBOT_CONFIG.get("accessToken") or "").strip()
        webhook_secret = str(_QQBOT_CONFIG.get("webhookSecret") or "").strip()

    parsed_ob = urllib.parse.urlparse(cur_onebot_url)
    ob_port = int(onebot_port or parsed_ob.port or 3000)
    if not (1024 <= ob_port <= 65535):
        ob_port = 3000
    if not (1024 <= cur_listen <= 65535):
        cur_listen = 18765

    _apply_qqbot_config({
        "enabled": True,
        "listenPort": cur_listen,
        "onebotUrl": f"http://127.0.0.1:{ob_port}",
    })

    _stop_qqbot_managed()
    creation_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    if eng == "luckylillia":
        launcher = _find_luckylillia_launcher()
        if launcher is None:
            return {
                "ok": False,
                "error": "尚未下载 LuckyLillia 原生 QQ 接入端，请先点击「一键下载并启动原生 QQ」",
                **_get_qqbot_managed_status(),
            }
        work_dir = _LUCKYLILLIA_DIR
        qq_exe = native_qq_path.strip() or _detect_local_ntqq_path()
        webui_port = int(_QQBOT_MANAGED_STATE.get("webuiPort") or 3080)
        _write_luckylillia_config(
            work_dir=work_dir,
            onebot_port=ob_port,
            listen_port=cur_listen,
            webui_port=webui_port,
            access_token=access_token,
            webhook_secret=webhook_secret,
        )
        env = dict(os.environ)
        env["LLBOT_WEBUI_HOST"] = "127.0.0.1"
        env["LLBOT_WEBUI_PORT"] = str(webui_port)
        env["NTQQ_SIGN_CDN"] = "china"
        if qq_exe and Path(qq_exe).is_file():
            env["NTQQ_MODE"] = "native"
            env["QQ_PATH"] = str(Path(qq_exe).resolve())
        else:
            env["NTQQ_MODE"] = "direct"

        with _QQBOT_MANAGED_LOCK:
            _QQBOT_MANAGED_LOGS.clear()
            _QQBOT_MANAGED_STATE["lastError"] = ""
            _QQBOT_MANAGED_STATE["loginUserId"] = ""
            _QQBOT_MANAGED_STATE["loginNickname"] = ""
            _QQBOT_MANAGED_STATE["nativeQqPath"] = qq_exe
            _QQBOT_MANAGED_STATE["startedAt"] = time.time()

        cmd = [str(launcher), "--plugin", "@luckylillia-dev/plugin-nt-protocol", "--plugin", "@luckylillia-dev/plugin-onebot11"]
        if launcher.suffix.lower() in (".cmd", ".bat"):
            cmd = ["cmd.exe", "/c", *cmd]
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=str(work_dir),
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                creationflags=creation_flags,
            )
            with _QQBOT_MANAGED_LOCK:
                _QQBOT_MANAGED_PROC = proc
            t = threading.Thread(target=_qqbot_proc_log_reader, args=(proc,), daemon=True, name="NekoStageQQLog")
            t.start()
            mode_tag = "原生 QQ 内核" if env.get("NTQQ_MODE") == "native" else "直连模式"
            _append_qqbot_log("MANAGED", f"已启动 LuckyLillia ({mode_tag} · WebUI :{webui_port} · OneBot :{ob_port})", True)
            return {"ok": True, **_get_qqbot_managed_status()}
        except Exception as exc:
            with _QQBOT_MANAGED_LOCK:
                _QQBOT_MANAGED_STATE["lastError"] = str(exc)
            _append_qqbot_log("MANAGED", f"启动 LuckyLillia 失败：{exc}", False)
            return {"ok": False, "error": str(exc), **_get_qqbot_managed_status()}

    exe = _find_lagrange_exe()
    if exe is None:
        return {
            "ok": False,
            "error": "尚未安装轻量免装 QQ 协议端（Lagrange.OneBot.exe），请先点击「一键下载并扫码登录」",
            **_get_qqbot_managed_status(),
        }

    work_dir = exe.parent
    if sign_server_url:
        with _QQBOT_MANAGED_LOCK:
            _QQBOT_MANAGED_STATE["signServerUrl"] = sign_server_url

    for qr_old in list(work_dir.glob("qr-*.png")) + [work_dir / "qrcode.png"]:
        try:
            qr_old.unlink(missing_ok=True)
        except Exception:
            pass
    if force_relogin:
        for cred in ("keystore.json",):
            try:
                (work_dir / cred).unlink(missing_ok=True)
            except Exception:
                pass

    _write_lagrange_appsettings(
        work_dir=work_dir,
        onebot_port=ob_port,
        listen_port=cur_listen,
        access_token=access_token,
        webhook_secret=webhook_secret,
        sign_server_url=sign_server_url,
    )

    with _QQBOT_MANAGED_LOCK:
        _QQBOT_MANAGED_LOGS.clear()
        _QQBOT_MANAGED_STATE["lastError"] = ""
        _QQBOT_MANAGED_STATE["loginUserId"] = ""
        _QQBOT_MANAGED_STATE["loginNickname"] = ""
        _QQBOT_MANAGED_STATE["startedAt"] = time.time()

    try:
        proc = subprocess.Popen(
            [str(exe)],
            cwd=str(work_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            creationflags=creation_flags,
        )
        with _QQBOT_MANAGED_LOCK:
            _QQBOT_MANAGED_PROC = proc
        t = threading.Thread(target=_qqbot_proc_log_reader, args=(proc,), daemon=True, name="NekoStageQQLog")
        t.start()
        _append_qqbot_log("MANAGED", f"已启动内置扫码登录器 (HTTP :{ob_port} → Webhook :{cur_listen})", True)
        return {"ok": True, **_get_qqbot_managed_status()}
    except Exception as exc:
        with _QQBOT_MANAGED_LOCK:
            _QQBOT_MANAGED_STATE["lastError"] = str(exc)
        _append_qqbot_log("MANAGED", f"启动内置协议端失败：{exc}", False)
        return {"ok": False, "error": str(exc), **_get_qqbot_managed_status()}


def _logout_qqbot_managed() -> dict:
    _stop_qqbot_managed()
    exe = _find_lagrange_exe()
    dirs = [exe.parent] if exe else [QQBOT_DATA_DIR]
    for d in dirs:
        for fn in ("keystore.json", "qr-0.png", "qrcode.png"):
            try:
                (d / fn).unlink(missing_ok=True)
            except Exception:
                pass
    _append_qqbot_log("MANAGED", "已清除 QQ 登录凭证，下次启动将重新扫码", True)
    return _get_qqbot_managed_status()


def _probe_managed_qq_login_if_needed() -> None:
    if not _is_qqbot_managed_running():
        return
    now = time.time()
    with _QQBOT_MANAGED_LOCK:
        if now - float(_QQBOT_MANAGED_STATE.get("lastProbeTs") or 0.0) < 2.2:
            return
        _QQBOT_MANAGED_STATE["lastProbeTs"] = now
    with _QQBOT_LOCK:
        onebot_url = str(_QQBOT_CONFIG.get("onebotUrl") or "http://127.0.0.1:3000").strip().rstrip("/")
        token = str(_QQBOT_CONFIG.get("accessToken") or "").strip()
    try:
        res = _onebot_api_call(onebot_url, "/get_login_info", {}, token=token, timeout=2)
        data = res.get("data") if isinstance(res.get("data"), dict) else {}
        uid = str(data.get("user_id") or "").strip()
        nick = str(data.get("nickname") or "").strip()
        if uid and uid != "0":
            with _QQBOT_MANAGED_LOCK:
                prev_uid = _QQBOT_MANAGED_STATE.get("loginUserId")
                _QQBOT_MANAGED_STATE["loginUserId"] = uid
                _QQBOT_MANAGED_STATE["loginNickname"] = nick or uid
            if prev_uid != uid:
                _append_qqbot_log("LOGIN", f"QQ 扫码登录成功：{nick or 'Bot'} ({uid})", True)
    except Exception:
        pass


def _get_qqbot_managed_status() -> dict:
    ll_exe = _find_luckylillia_launcher()
    lg_exe = _find_lagrange_exe()
    native_qq = _detect_local_ntqq_path()
    running = _is_qqbot_managed_running()
    if running:
        _probe_managed_qq_login_if_needed()
    qr_file = _find_qqbot_qr_file()
    with _QQBOT_MANAGED_LOCK:
        st = dict(_QQBOT_MANAGED_STATE)
        proc = _QQBOT_MANAGED_PROC
        logs = list(_QQBOT_MANAGED_LOGS[-12:])
    eng = "lagrange" if str(st.get("engine") or "").lower() == "lagrange" else "luckylillia"
    exe = lg_exe if eng == "lagrange" else ll_exe
    installed = exe is not None
    has_keystore = bool(lg_exe and (lg_exe.parent / "keystore.json").is_file()) if eng == "lagrange" else bool(_LUCKYLILLIA_DIR.is_dir() and any((_LUCKYLILLIA_DIR / "data").glob("config_*.json")))
    webui_port = int(st.get("webuiPort") or 3080)
    webui_url = f"http://127.0.0.1:{webui_port}"
    qr_mtime = int(qr_file.stat().st_mtime * 1000) if (qr_file and qr_file.is_file()) else 0
    qr_fresh = bool(eng == "lagrange" and qr_file and running and not st.get("loginUserId") and qr_mtime >= int(st.get("startedAt", 0) * 1000) - 2000)

    if st.get("installing"):
        phase = "installing"
    elif not installed:
        phase = "not_installed"
    elif running and st.get("loginUserId"):
        phase = "online"
    elif running and eng == "luckylillia":
        phase = "waiting_webui"
    elif running and qr_fresh:
        phase = "waiting_qr"
    elif running:
        phase = "starting"
    elif proc is not None and proc.poll() is not None:
        phase = "exited"
    else:
        phase = "stopped"

    return {
        "ok": True,
        "engine": eng,
        "installed": installed,
        "luckylilliaInstalled": ll_exe is not None,
        "lagrangeInstalled": lg_exe is not None,
        "nativeQqPath": str(st.get("nativeQqPath") or native_qq),
        "nativeQqDetected": native_qq,
        "webuiPort": webui_port,
        "webuiUrl": webui_url,
        "exePath": str(exe.resolve()) if exe else "",
        "dataDir": str(QQBOT_DATA_DIR.resolve()),
        "installing": bool(st.get("installing")),
        "installProgress": int(st.get("installProgress") or 0),
        "installMessage": str(st.get("installMessage") or ""),
        "installError": str(st.get("installError") or ""),
        "running": running,
        "pid": int(proc.pid) if (running and proc is not None) else 0,
        "phase": phase,
        "qrAvailable": qr_fresh,
        "qrMtime": qr_mtime,
        "loginUserId": str(st.get("loginUserId") or ""),
        "loginNickname": str(st.get("loginNickname") or ""),
        "hasKeystore": has_keystore,
        "signServerUrl": str(st.get("signServerUrl") or "https://sign.lagrangecore.org/api/sign/30366"),
        "lastError": str(st.get("lastError") or ""),
        "recentLogs": logs,
    }


# ==================== 本地插件扩展系统（Block 5A） ====================
def _parse_single_js_plugin_meta(file_path: Path) -> dict:
    meta = {
        "id": _safe_l2d_slug(file_path.stem, "plugin"),
        "name": file_path.stem,
        "version": "1.0.0",
        "author": "本地脚本",
        "description": "单文件扩展脚本",
    }
    try:
        head = file_path.read_text(encoding="utf-8", errors="ignore")[:1800]
        for key in ("id", "name", "version", "author", "description"):
            m = re.search(rf"@{key}\s+(.+)", head)
            if m:
                val = m.group(1).strip()
                if val:
                    meta[key] = val
    except Exception:
        pass
    return meta


def _list_local_plugins_payload() -> dict:
    PLUGINS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    plugins: list[dict] = []
    seen_ids: set[str] = set()
    for entry in sorted(PLUGINS_DATA_DIR.iterdir(), key=lambda p: p.name.lower()):
        if entry.name.startswith(".") or entry.name.startswith("_"):
            continue
        if entry.is_dir():
            manifest_file = entry / "plugin.json"
            entry_rel = "index.js"
            meta = {
                "id": _safe_l2d_slug(entry.name, "plugin"),
                "name": entry.name,
                "version": "1.0.0",
                "author": "未知作者",
                "description": "",
            }
            if manifest_file.is_file():
                try:
                    raw = json.loads(manifest_file.read_text(encoding="utf-8"))
                    if isinstance(raw, dict):
                        for k in ("id", "name", "version", "author", "description"):
                            if str(raw.get(k) or "").strip():
                                meta[k] = str(raw[k]).strip()
                        if str(raw.get("entry") or "").strip():
                            entry_rel = str(raw["entry"]).strip().lstrip("/")
                except Exception:
                    pass
            js_file = (entry / entry_rel).resolve()
            try:
                js_file.relative_to(entry.resolve())
            except ValueError:
                continue
            if not js_file.is_file():
                continue
            pid = meta["id"]
            if pid in seen_ids:
                pid = f"{pid}_{entry.name}"
            seen_ids.add(pid)
            plugins.append({
                "id": pid,
                "name": meta["name"],
                "version": meta["version"],
                "author": meta["author"],
                "description": meta["description"] or f"位于 data/plugins/{entry.name}/",
                "kind": "folder",
                "folder": entry.name,
                "entryUrl": f"/data/plugins/{urllib.parse.quote(entry.name)}/{urllib.parse.quote(entry_rel)}",
            })
        elif entry.is_file() and entry.suffix.lower() == ".js":
            meta = _parse_single_js_plugin_meta(entry)
            pid = meta["id"]
            if pid in seen_ids:
                pid = f"{pid}_js"
            seen_ids.add(pid)
            plugins.append({
                "id": pid,
                "name": meta["name"],
                "version": meta["version"],
                "author": meta["author"],
                "description": meta["description"],
                "kind": "file",
                "folder": entry.name,
                "entryUrl": f"/data/plugins/{urllib.parse.quote(entry.name)}",
            })
    return {"ok": True, "dir": str(PLUGINS_DATA_DIR.resolve()), "plugins": plugins}


def _create_sample_plugin() -> dict:
    PLUGINS_DATA_DIR.mkdir(parents=True, exist_ok=True)
    sample_dir = PLUGINS_DATA_DIR / "hello-nekostage"
    sample_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "id": "hello-nekostage",
        "name": "示例插件 · 舞台问候与统计",
        "version": "1.0.0",
        "author": "NekoStage Official",
        "description": "演示如何在 NekoStage 中注册快捷按钮、读取舞台快照与监听对话钩子（可照此模板编写自己的插件）。",
        "entry": "index.js",
    }
    (sample_dir / "plugin.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    sample_js = """// NekoStage 官方插件开发示例
// 所有本地插件均可通过 window.NekoStagePluginAPI 挂载钩子与快捷按钮
(function () {
  const api = window.NekoStagePluginAPI;
  if (!api) return;

  api.registerPlugin({
    id: 'hello-nekostage',
    name: '示例插件 · 舞台问候与统计',
    onInit() {
      // 在舞台菜单「扩展插件」区域注册一个快捷按钮
      api.registerQuickButton({
        pluginId: 'hello-nekostage',
        id: 'hello-stats',
        label: '✨ 舞台状态速览',
        onClick() {
          const snap = api.getStateSnapshot();
          api.showToast(
            `当前角色「${snap.charName}」· 好感度 ${snap.bondScore} · 已记录 ${snap.messageCount} 条剧情`
          );
        },
      });
    },
    // 可选钩子：在组装系统提示词后追加自定义设定段落
    onBeforePrompt(ctx) {
      // 返回字符串则会追加到系统提示词末尾；返回空串表示不修改
      return '';
    },
    // 可选钩子：玩家发送消息时触发
    onMessageSend(ctx) {
      // ctx: { text, charName }
    },
    // 可选钩子：AI 回复完成后触发
    onAfterReply(ctx) {
      // ctx: { text, emotion, charName, bondScore }
    },
  });
})();
"""
    (sample_dir / "index.js").write_text(sample_js, encoding="utf-8")
    return manifest


def _apply_proxy_config(cfg_in: dict) -> dict:
    global _PROXY_SERVER, _PROXY_THREAD
    with _PROXY_LOCK:
        prev_running = bool(_PROXY_SERVER is not None and _PROXY_CONFIG.get("running"))
        prev_port = int(_PROXY_CONFIG.get("actualPort") or 0)
        prev_host = str(_PROXY_CONFIG.get("actualHost") or "127.0.0.1")

        if "enabled" in cfg_in:
            _PROXY_CONFIG["enabled"] = bool(cfg_in["enabled"])
        if "port" in cfg_in:
            try:
                p = int(cfg_in["port"])
                if 1024 <= p <= 65535:
                    _PROXY_CONFIG["port"] = p
            except Exception:
                pass
        if "allowLan" in cfg_in:
            _PROXY_CONFIG["allowLan"] = bool(cfg_in["allowLan"])
        if "apiKey" in cfg_in:
            _PROXY_CONFIG["apiKey"] = str(cfg_in.get("apiKey") or "").strip()
        if "mode" in cfg_in and cfg_in["mode"] in ("bridge", "relay"):
            _PROXY_CONFIG["mode"] = str(cfg_in["mode"])
        if "syncToMemory" in cfg_in:
            _PROXY_CONFIG["syncToMemory"] = bool(cfg_in["syncToMemory"])
        for k in ("upstreamMode", "upstreamBaseUrl", "upstreamApiKey", "upstreamModel", "reasoningEffort", "activeCharName", "systemPrompt"):
            if k in cfg_in:
                _PROXY_CONFIG[k] = str(cfg_in.get(k) or "")

        want_enabled = bool(_PROXY_CONFIG.get("enabled"))
        want_port = int(_PROXY_CONFIG.get("port") or 18790)
        want_host = "0.0.0.0" if _PROXY_CONFIG.get("allowLan") else "127.0.0.1"
        need_restart = (not prev_running) or (prev_port != want_port) or (prev_host != want_host)

    if not want_enabled:
        _stop_proxy_server()
        with _PROXY_LOCK:
            _PROXY_CONFIG["lastError"] = ""
        return _get_proxy_status_payload()

    if need_restart:
        _stop_proxy_server()
        chosen_port = want_port
        auto_adjusted = False
        srv = None
        last_exc: Exception | None = None
        candidates = [want_port, *range(max(1024, want_port + 1), min(65535, want_port + 35))]
        for p in candidates:
            try:
                srv = ThreadingHTTPServer((want_host, p), OpenAIProxyHandler)
                chosen_port = int(srv.server_address[1])
                auto_adjusted = chosen_port != want_port
                break
            except OSError as exc:
                last_exc = exc
                continue
        if srv is not None:
            srv.daemon_threads = True
            th = threading.Thread(target=srv.serve_forever, daemon=True)
            th.start()
            with _PROXY_LOCK:
                _PROXY_SERVER = srv
                _PROXY_THREAD = th
                _PROXY_CONFIG["running"] = True
                _PROXY_CONFIG["port"] = chosen_port
                _PROXY_CONFIG["actualPort"] = chosen_port
                _PROXY_CONFIG["actualHost"] = want_host
                _PROXY_CONFIG["lastError"] = ""
            st = _get_proxy_status_payload()
            st["autoAdjusted"] = auto_adjusted
            return st
        else:
            with _PROXY_LOCK:
                _PROXY_CONFIG["running"] = False
                _PROXY_CONFIG["actualPort"] = 0
                _PROXY_CONFIG["lastError"] = f"端口 {want_port} 启动失败：{last_exc}"
            st = _get_proxy_status_payload()
            st["ok"] = False
            st["error"] = st["lastError"]
            return st

    return _get_proxy_status_payload()


def _find_free_local_port(preferred: int = 18790, host: str = "127.0.0.1") -> int:
    start_p = max(1024, min(65000, int(preferred or 18790)))
    # 若本身反代正跑在 preferred 上，直接视为当前可用端口
    with _PROXY_LOCK:
        if _PROXY_SERVER is not None and _PROXY_CONFIG.get("running") and int(_PROXY_CONFIG.get("actualPort") or 0) == start_p:
            return start_p
    for p in range(start_p, start_p + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind((host, p))
                return p
            except OSError:
                continue
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind((host, 0))
        return int(s.getsockname()[1])


# ==================== 双向外部 AI 实时联动信箱（Antigravity / 外部 Agent 双向桥接） ====================
_BRIDGE_LOCK = threading.RLock()
_BRIDGE_PENDING: dict[str, dict] = {}
_BRIDGE_EVENTS: dict[str, threading.Event] = {}
_BRIDGE_REPLIES: dict[str, dict] = {}
_BRIDGE_PUSH_QUEUE: list[dict] = []
_BRIDGE_NEW_INBOX_EVENT = threading.Event()
_BRIDGE_LISTENER_LAST_SEEN: float = 0.0
_LOCAL_APP_PORT: int = 0


def _peek_oldest_bridge_pending() -> dict | None:
    if not _BRIDGE_PENDING:
        return None
    oldest_key = min(_BRIDGE_PENDING.keys(), key=lambda k: _BRIDGE_PENDING[k].get("createdAt", 0))
    return dict(_BRIDGE_PENDING[oldest_key])


def _write_bridge_state_file() -> None:
    try:
        _ensure_data_dirs()
        payload = {
            "appPort": _LOCAL_APP_PORT,
            "baseUrl": f"http://127.0.0.1:{_LOCAL_APP_PORT}" if _LOCAL_APP_PORT else "",
            "updatedAt": int(time.time() * 1000),
            "pendingCount": len(_BRIDGE_PENDING),
        }
        BRIDGE_STATE_FILE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def _get_bridge_status_payload() -> dict:
    with _BRIDGE_LOCK:
        listener_online = (time.time() - _BRIDGE_LISTENER_LAST_SEEN) < 65.0
        pending_count = len(_BRIDGE_PENDING)
        push_count = len(_BRIDGE_PUSH_QUEUE)
    script_path = BRIDGE_SCRIPT_PATH if BRIDGE_SCRIPT_PATH.is_file() else (APP_DIR / "bridge_agent.py")
    return {
        "ok": True,
        "appPort": _LOCAL_APP_PORT,
        "appBaseUrl": f"http://127.0.0.1:{_LOCAL_APP_PORT}" if _LOCAL_APP_PORT else "",
        "bridgeScriptPath": str(script_path.resolve()),
        "defaultDiaryDir": str(SHARED_DIARY_DEFAULT_DIR.resolve()),
        "listenerOnline": listener_online,
        "pendingCount": pending_count,
        "pushQueueCount": push_count,
    }


def start_local_server() -> tuple[ThreadingHTTPServer, int]:
    global _LOCAL_APP_PORT
    # 优先绑定固定本地端口，避免重启换端口导致 WebView2 Origin 变化与本地缓存失配
    server = None
    for candidate_port in (*range(18765, 18785), 0):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate_port), AppRequestHandler)
            break
        except OSError:
            continue
    assert server is not None
    server.daemon_threads = True
    port = server.server_address[1]
    _LOCAL_APP_PORT = port
    _write_bridge_state_file()
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


class _MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]


def _get_monitor_metrics(hwnd: int | None = None) -> dict:
    user32 = ctypes.windll.user32
    mon = user32.MonitorFromWindow(hwnd, 2) if hwnd else user32.MonitorFromPoint(wintypes.POINT(0, 0), 1)
    mi = _MONITORINFO()
    mi.cbSize = ctypes.sizeof(_MONITORINFO)
    if mon and user32.GetMonitorInfoW(mon, ctypes.byref(mi)):
        r = mi.rcMonitor
        w = mi.rcWork
        mon_rect = (r.left, r.top, r.right - r.left, r.bottom - r.top)
        work_rect = (w.left, w.top, w.right - w.left, w.bottom - w.top)
    else:
        sw = user32.GetSystemMetrics(0) or 1920
        sh = user32.GetSystemMetrics(1) or 1080
        mon_rect = (0, 0, sw, sh)
        work_rect = (0, 0, sw, max(600, sh - 48))

    dpi = 96
    try:
        if hwnd and hasattr(user32, "GetDpiForWindow"):
            val = int(user32.GetDpiForWindow(hwnd) or 0)
            if val >= 96:
                dpi = val
        elif hasattr(user32, "GetDpiForSystem"):
            val = int(user32.GetDpiForSystem() or 0)
            if val >= 96:
                dpi = val
    except Exception:
        pass

    return {
        "monitor": mon_rect,
        "work": work_rect,
        "dpi": dpi,
        "scale": round(dpi / 96.0, 2),
    }


def _get_monitor_rect(hwnd: int) -> tuple[int, int, int, int] | None:
    return _get_monitor_metrics(hwnd)["monitor"]


def _calc_adaptive_window_size(metrics: dict) -> tuple[int, int, int, int]:
    wx, wy, ww, wh = metrics["work"]
    scale = max(1.0, float(metrics.get("scale") or 1.0))
    # 清爽克制的居中中窗：目标逻辑 1160x680（2.5K 150% 屏物理约 1740x1020；1080p 100% 屏约 1280x740）
    # 同时严格限制在工作区 68% 宽 / 76% 高以内，保证像正经小窗停在屏幕正中央
    desired_w = int(round(1180 * scale))
    desired_h = int(round(desired_w * 9 / 16))
    max_w = int(ww * 0.68)
    max_h = int(wh * 0.76)
    target_w = min(desired_w, max_w)
    target_h = int(round(target_w * 9 / 16))
    if target_h > max_h:
        target_h = max_h
        target_w = int(round(target_h * 16 / 9))
    target_w = max(1080, min(ww - 64, target_w))
    target_h = max(640, min(wh - 64, target_h))
    x = wx + max(0, (ww - target_w) // 2)
    y = wy + max(0, (wh - target_h) // 2)
    return (x, y, target_w, target_h)


def _enable_dpi_awareness() -> None:
    try:
        # Per-Monitor V2 DPI Awareness，确保 2.5K/4K 屏坐标与尺寸精确无虚化
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
    except Exception:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            pass


def _load_window_pref() -> dict:
    default = {"resKey": "auto", "width": 0, "height": 0, "fullscreen": False}
    with _STORAGE_LOCK:
        if not WINDOW_PREF_FILE.is_file():
            return dict(default)
        try:
            raw = json.loads(WINDOW_PREF_FILE.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                return dict(default)
            res_key = str(raw.get("resKey") or "auto").strip() or "auto"
            w = int(raw.get("width") or 0)
            h = int(raw.get("height") or 0)
            fs = bool(raw.get("fullscreen", False))
            if w < 900 or h < 600:
                w, h = 0, 0
                if res_key != "auto":
                    res_key = "auto"
            return {"resKey": res_key, "width": w, "height": h, "fullscreen": fs}
        except Exception:
            return dict(default)


def _save_window_pref(pref: dict) -> dict:
    clean = {
        "resKey": str(pref.get("resKey") or "auto").strip() or "auto",
        "width": int(pref.get("width") or 0),
        "height": int(pref.get("height") or 0),
        "fullscreen": bool(pref.get("fullscreen", False)),
    }
    with _STORAGE_LOCK:
        _ensure_data_dirs()
        tmp_path = WINDOW_PREF_FILE.with_suffix(".json.tmp")
        try:
            tmp_path.write_text(json.dumps(clean, ensure_ascii=False, indent=2), encoding="utf-8")
            os.replace(tmp_path, WINDOW_PREF_FILE)
        except Exception:
            pass
    return clean


class DesktopApi:
    def __init__(self, port: int = 0) -> None:
        self._port = port
        self._window = None
        self._pet_window = None
        self._is_fullscreen = False
        self._saved_rect: tuple[int, int, int, int] | None = None
        self._saved_border_style = None
        self._window_pref: dict = _load_window_pref()

    def bind(self, window) -> None:
        self._window = window

    def save_current_window_pref(self) -> None:
        try:
            pref = dict(self._window_pref or _load_window_pref())
            pref["fullscreen"] = bool(self._is_fullscreen)
            if not self._is_fullscreen and self._window is not None:
                hwnd = self._get_hwnd(self._window)
                if hwnd:
                    is_iconic = bool(ctypes.windll.user32.IsIconic(hwnd))
                    if not is_iconic:
                        rect = wintypes.RECT()
                        if ctypes.windll.user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                            w = int(rect.right - rect.left)
                            h = int(rect.bottom - rect.top)
                            if w >= 900 and h >= 600:
                                prev_w = int(pref.get("width") or 0)
                                prev_h = int(pref.get("height") or 0)
                                if prev_w <= 0 or prev_h <= 0:
                                    pref["width"] = w
                                    pref["height"] = h
                                elif abs(w - prev_w) > 16 or abs(h - prev_h) > 16:
                                    pref["width"] = w
                                    pref["height"] = h
                                    pref["resKey"] = "custom"
            self._window_pref = _save_window_pref(pref)
        except Exception:
            pass

    def quit_app(self) -> None:
        self.save_current_window_pref()
        try:
            if self._pet_window is not None:
                self._pet_window.destroy()
                self._pet_window = None
        except Exception:
            pass
        if self._window is not None:
            self._window.destroy()

    def _get_hwnd(self, win) -> int | None:
        native = getattr(win, "native", None) if win is not None else None
        if native is None:
            return None
        try:
            return int(native.Handle.ToInt64())
        except Exception:
            return None

    def _begin_ui(self, win, fn) -> bool:
        """在 WinForms STA UI 线程上非阻塞执行回调，彻底杜绝 pywebview API 线程死锁。"""
        native = getattr(win, "native", None) if win is not None else None
        if native is None:
            return False
        try:
            from System import Action  # type: ignore

            if native.InvokeRequired:
                native.BeginInvoke(Action(fn))
            else:
                fn()
            return True
        except Exception:
            try:
                fn()
                return True
            except Exception:
                return False

    def _set_hwnd_topmost(self, win, enable: bool) -> bool:
        """在 WinForms UI 线程内同步设置 Form.TopMost 与 Win32 SetWindowPos，避免跨线程死锁与状态失步。"""
        hwnd = self._get_hwnd(win)
        if not hwnd:
            return False
        flag = bool(enable)
        insert_after = -1 if flag else -2  # HWND_TOPMOST / HWND_NOTOPMOST
        flags = 0x0002 | 0x0001 | 0x0010 | 0x4000  # SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_ASYNCWINDOWPOS

        def _do() -> None:
            try:
                native = getattr(win, "native", None)
                if native is not None:
                    native.TopMost = flag
                ctypes.windll.user32.SetWindowPos(hwnd, insert_after, 0, 0, 0, 0, flags)
            except Exception:
                pass

        return self._begin_ui(win, _do)

    def _bring_to_front_once(self, win) -> bool:
        """仅在启动时将窗口温和拉到前台一次，绝不开启永久置顶。"""
        hwnd = self._get_hwnd(win)

        def _do() -> None:
            try:
                native = getattr(win, "native", None)
                if native is not None:
                    native.TopMost = False
                    native.Activate()
                    native.BringToFront()
                if hwnd:
                    ctypes.windll.user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0002 | 0x0001 | 0x0010 | 0x4000)
                    ctypes.windll.user32.SetForegroundWindow(hwnd)
            except Exception:
                pass

        return self._begin_ui(win, _do)

    def open_pet_mode(self, hide_main: bool = True) -> dict:
        if not self._port:
            return {"ok": False, "message": "本地服务未就绪"}
        try:
            if self._pet_window is not None:
                pet_ref = self._pet_window
                if getattr(pet_ref, "native", None) is not None:
                    def _reshow_pet() -> None:
                        try:
                            native = getattr(pet_ref, "native", None)
                            if native is not None:
                                native.Show()
                                native.Activate()
                        except Exception:
                            pass

                    self._begin_ui(pet_ref, _reshow_pet)
                    self._set_hwnd_topmost(pet_ref, True)
                else:
                    self._pet_window = None

            if self._pet_window is None:
                metrics = _get_monitor_metrics(self._get_hwnd(self._window))
                wx, wy, ww, wh = metrics["work"]
                scale = max(1.0, float(metrics.get("scale") or 1.0))
                pet_w, pet_h = 440, 584
                phys_w = int(round(pet_w * scale))
                phys_h = int(round(pet_h * scale))
                pos_x = max(wx, wx + ww - phys_w - int(round(28 * scale)))
                pos_y = max(wy, wy + wh - phys_h - int(round(18 * scale)))

                pet_win = webview.create_window(
                    title="NekoStage Pet",
                    url=f"http://127.0.0.1:{self._port}/pet.html",
                    width=pet_w,
                    height=pet_h,
                    x=int(round(pos_x / scale)),
                    y=int(round(pos_y / scale)),
                    frameless=True,
                    easy_drag=False,
                    transparent=True,
                    background_color="#000000",
                    on_top=True,
                    resizable=False,
                    shadow=False,
                    js_api=self,
                )
                self._pet_window = pet_win

                def _apply_pet_transparency() -> None:
                    native = getattr(pet_win, "native", None)
                    if native is None:
                        return

                    def _do_native() -> None:
                        try:
                            import System.Drawing as Drawing  # type: ignore

                            hwnd = int(native.Handle.ToInt64())
                            native.BackColor = Drawing.Color.Black
                            wv = getattr(native, "webview", None)
                            if wv is not None:
                                wv.DefaultBackgroundColor = Drawing.Color.Transparent

                            dwmapi = ctypes.windll.dwmapi
                            backdrop = ctypes.c_int(1)  # DWMSBT_NONE
                            dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
                            corner = ctypes.c_int(1)  # DWMWCP_DONOTROUND
                            dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
                            border = ctypes.c_uint(0xFFFFFFFE)  # DWMWA_COLOR_NONE
                            dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), ctypes.sizeof(border))

                            class _MARGINS(ctypes.Structure):
                                _fields_ = [
                                    ("cxLeftWidth", ctypes.c_int),
                                    ("cxRightWidth", ctypes.c_int),
                                    ("cyTopHeight", ctypes.c_int),
                                    ("cyBottomHeight", ctypes.c_int),
                                ]

                            margins = _MARGINS(-1, -1, -1, -1)
                            dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))

                            ctypes.windll.user32.SetWindowPos(
                                hwnd, -1, pos_x, pos_y, phys_w, phys_h, 0x0040 | 0x0010 | 0x0020 | 0x4000
                            )
                        except Exception:
                            pass

                    self._begin_ui(pet_win, _do_native)

                def _on_pet_shown() -> None:
                    _apply_pet_transparency()

                def _on_pet_loaded() -> None:
                    _apply_pet_transparency()
                    _enable_webview_media_permissions(pet_win)

                def _on_pet_closed() -> None:
                    self._pet_window = None
                    if self._window is not None:
                        def _show_main() -> None:
                            try:
                                native = getattr(self._window, "native", None)
                                if native is not None:
                                    native.Show()
                                    native.Activate()
                            except Exception:
                                pass

                        self._begin_ui(self._window, _show_main)

                pet_win.events.shown += _on_pet_shown
                pet_win.events.loaded += _on_pet_loaded
                pet_win.events.closed += _on_pet_closed

            if hide_main and self._window is not None:
                main_ref = self._window

                def _hide_main() -> None:
                    try:
                        native = getattr(main_ref, "native", None)
                        if native is not None:
                            native.Hide()
                    except Exception:
                        pass

                threading.Timer(0.06, lambda: self._begin_ui(main_ref, _hide_main)).start()
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "message": f"启动桌宠失败：{exc}"}

    def return_to_main(self) -> dict:
        try:
            if self._window is not None:
                main_ref = self._window

                def _show_main() -> None:
                    try:
                        native = getattr(main_ref, "native", None)
                        if native is not None:
                            native.Show()
                            native.Activate()
                    except Exception:
                        pass

                self._begin_ui(main_ref, _show_main)
            if self._pet_window is not None:
                win = self._pet_window
                self._pet_window = None

                def _close_pet() -> None:
                    try:
                        native = getattr(win, "native", None)
                        if native is not None:
                            native.Close()
                        else:
                            win.destroy()
                    except Exception:
                        pass

                threading.Timer(0.06, lambda: self._begin_ui(win, _close_pet)).start()
            return {"ok": True}
        except Exception as exc:
            return {"ok": False, "message": str(exc)}

    def close_pet_only(self) -> dict:
        return self.return_to_main()

    def drag_pet_window(self) -> dict:
        if self._pet_window is None:
            return {"ok": False}
        hwnd = self._get_hwnd(self._pet_window)
        if not hwnd:
            return {"ok": False}

        def _do_drag() -> None:
            try:
                user32 = ctypes.windll.user32
                user32.ReleaseCapture()
                user32.SendMessageW(hwnd, 0x00A1, 2, 0)  # WM_NCLBUTTONDOWN, HTCAPTION
            except Exception:
                pass

        self._begin_ui(self._pet_window, _do_drag)
        return {"ok": True}

    def set_pet_topmost(self, enable: bool) -> dict:
        if self._pet_window is None:
            return {"ok": False}
        flag = bool(enable)
        ok = self._set_hwnd_topmost(self._pet_window, flag)
        return {"ok": ok, "onTop": flag}

    def set_pet_region(self, payload: dict) -> dict:
        """按前端上报的可见 UI 形状列表实时裁剪 Win32 窗口区域：区域内 100% 响应鼠标，区域外真透明且穿透到桌面。"""
        if self._pet_window is None or not isinstance(payload, dict):
            return {"ok": False}
        shapes = payload.get("shapes")
        if not isinstance(shapes, list) or not shapes:
            return {"ok": False}
        hwnd = self._get_hwnd(self._pet_window)
        if not hwnd:
            return {"ok": False}
        native = getattr(self._pet_window, "native", None)
        css_w = float(payload.get("cssW") or 0)
        css_h = float(payload.get("cssH") or 0)

        def _do_region() -> None:
            try:
                user32 = ctypes.windll.user32
                gdi32 = ctypes.windll.gdi32
                gdi32.CreateRectRgn.restype = ctypes.c_void_p
                gdi32.CreateEllipticRgn.restype = ctypes.c_void_p
                gdi32.CreateRoundRectRgn.restype = ctypes.c_void_p
                gdi32.CombineRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
                gdi32.DeleteObject.argtypes = [ctypes.c_void_p]
                user32.SetWindowRgn.argtypes = [ctypes.c_void_p, ctypes.c_void_p, wintypes.BOOL]

                rect = wintypes.RECT()
                if not user32.GetClientRect(hwnd, ctypes.byref(rect)):
                    return
                phys_w = max(1, rect.right - rect.left)
                phys_h = max(1, rect.bottom - rect.top)
                sx = (phys_w / css_w) if css_w > 1 else 1.0
                sy = (phys_h / css_h) if css_h > 1 else 1.0

                combined = None
                for sh in shapes:
                    if not isinstance(sh, dict):
                        continue
                    x1 = max(0, min(phys_w, int(round(float(sh.get("x", 0)) * sx))))
                    y1 = max(0, min(phys_h, int(round(float(sh.get("y", 0)) * sy))))
                    x2 = max(0, min(phys_w, int(round((float(sh.get("x", 0)) + float(sh.get("w", 0))) * sx))))
                    y2 = max(0, min(phys_h, int(round((float(sh.get("y", 0)) + float(sh.get("h", 0))) * sy))))
                    if x2 <= x1 or y2 <= y1:
                        continue
                    kind = str(sh.get("type", "rect"))
                    if kind == "ellipse":
                        part = gdi32.CreateEllipticRgn(x1, y1, x2 + 1, y2 + 1)
                    elif kind == "roundrect":
                        rad = max(0, int(round(float(sh.get("r", 12)) * min(sx, sy) * 2)))
                        part = gdi32.CreateRoundRectRgn(x1, y1, x2 + 1, y2 + 1, rad, rad)
                    else:
                        part = gdi32.CreateRectRgn(x1, y1, x2, y2)
                    if not part:
                        continue
                    if combined is None:
                        combined = part
                    else:
                        gdi32.CombineRgn(combined, combined, part, 2)  # RGN_OR = 2
                        gdi32.DeleteObject(part)

                if combined is not None:
                    # 成功后操作系统接管 combined 句柄，不再手动释放；失败才释放
                    if not user32.SetWindowRgn(hwnd, combined, True):
                        gdi32.DeleteObject(combined)
            except Exception:
                pass

        try:
            from System import Action  # type: ignore

            if native is not None and native.InvokeRequired:
                native.BeginInvoke(Action(_do_region))
            else:
                _do_region()
            return {"ok": True}
        except Exception:
            _do_region()
            return {"ok": True}

    def get_window_state(self) -> dict:
        if self._window is None:
            return {"fullscreen": False, "width": 1280, "height": 760}
        return {
            "fullscreen": bool(self._is_fullscreen),
            "width": int(getattr(self._window, "width", 1280) or 1280),
            "height": int(getattr(self._window, "height", 760) or 760),
        }

    def get_display_info(self) -> dict:
        hwnd = None
        native = getattr(self._window, "native", None) if self._window is not None else None
        if native is not None:
            try:
                hwnd = int(native.Handle.ToInt64())
            except Exception:
                hwnd = None
        m = _get_monitor_metrics(hwnd)
        _, _, mw, mh = m["monitor"]
        _, _, ww, wh = m["work"]
        _, _, aw, ah = _calc_adaptive_window_size(m)
        pref = self._window_pref or _load_window_pref()
        return {
            "monitorWidth": mw,
            "monitorHeight": mh,
            "workWidth": ww,
            "workHeight": wh,
            "adaptiveWidth": aw,
            "adaptiveHeight": ah,
            "dpi": m["dpi"],
            "scale": m["scale"],
            "fullscreen": bool(self._is_fullscreen),
            "resKey": str(pref.get("resKey") or "auto"),
            "savedWidth": int(pref.get("width") or 0),
            "savedHeight": int(pref.get("height") or 0),
        }

    def _set_centered_rect(self, width: int, height: int, res_key: str = "", save_pref: bool = True) -> dict:
        if self._window is None:
            return {"ok": False}
        if self._is_fullscreen:
            self._apply_native_fullscreen(False, save_pref=False)
        native = getattr(self._window, "native", None)
        hwnd = None
        if native is not None:
            try:
                hwnd = int(native.Handle.ToInt64())
            except Exception:
                hwnd = None
        m = _get_monitor_metrics(hwnd)
        wx, wy, ww, wh = m["work"]
        w = max(960, min(ww, int(width)))
        h = max(600, min(wh, int(height)))
        x = wx + max(0, (ww - w) // 2)
        y = wy + max(0, (wh - h) // 2)

        if hwnd:
            try:
                ctypes.windll.user32.SetWindowPos(hwnd, 0, x, y, w, h, 0x0040 | 0x0200)
                self._saved_rect = (x, y, w, h)
                if save_pref:
                    self._window_pref = _save_window_pref({
                        "resKey": res_key or f"{int(width)}x{int(height)}",
                        "width": w,
                        "height": h,
                        "fullscreen": False,
                    })
                return {"ok": True, "width": w, "height": h, "fullscreen": False, "resKey": self._window_pref.get("resKey", "auto")}
            except Exception:
                pass
        self._window.resize(w, h)
        if save_pref:
            self._window_pref = _save_window_pref({
                "resKey": res_key or f"{int(width)}x{int(height)}",
                "width": w,
                "height": h,
                "fullscreen": False,
            })
        return {"ok": True, "width": w, "height": h, "fullscreen": False, "resKey": self._window_pref.get("resKey", "auto")}

    def fit_window_to_screen(self, save_pref: bool = True) -> dict:
        if self._window is None:
            return {"ok": False}
        native = getattr(self._window, "native", None)
        hwnd = None
        if native is not None:
            try:
                hwnd = int(native.Handle.ToInt64())
            except Exception:
                hwnd = None
        m = _get_monitor_metrics(hwnd)
        _, _, aw, ah = _calc_adaptive_window_size(m)
        return self._set_centered_rect(aw, ah, res_key="auto", save_pref=save_pref)

    def restore_window_pref(self) -> dict:
        pref = _load_window_pref()
        self._window_pref = pref
        res_key = str(pref.get("resKey") or "auto")
        saved_w = int(pref.get("width") or 0)
        saved_h = int(pref.get("height") or 0)
        want_fs = bool(pref.get("fullscreen", False))

        if res_key != "auto" and saved_w >= 900 and saved_h >= 600:
            res = self._set_centered_rect(saved_w, saved_h, res_key=res_key, save_pref=False)
        else:
            res = self.fit_window_to_screen(save_pref=False)

        if want_fs:
            self._apply_native_fullscreen(True, save_pref=False)
            res["fullscreen"] = True
        return res

    def _apply_native_fullscreen(self, enable: bool, save_pref: bool = True) -> bool:
        if self._window is None:
            return False
        native = getattr(self._window, "native", None)
        if native is None:
            if enable != self._is_fullscreen:
                self._window.toggle_fullscreen()
                self._is_fullscreen = enable
            return self._is_fullscreen

        done = threading.Event()

        def _do() -> None:
            try:
                import System.Windows.Forms as WinForms  # type: ignore

                hwnd = int(native.Handle.ToInt64())
                user32 = ctypes.windll.user32
                dwmapi = ctypes.windll.dwmapi
                SWP_FRAMECHANGED = 0x0020
                SWP_SHOWWINDOW = 0x0040
                SWP_NOOWNERZORDER = 0x0200

                if enable and not self._is_fullscreen:
                    rect = wintypes.RECT()
                    user32.GetWindowRect(hwnd, ctypes.byref(rect))
                    self._saved_rect = (
                        rect.left,
                        rect.top,
                        max(900, rect.right - rect.left),
                        max(600, rect.bottom - rect.top),
                    )
                    self._saved_border_style = native.FormBorderStyle
                    native.WindowState = WinForms.FormWindowState.Normal
                    native.FormBorderStyle = getattr(WinForms.FormBorderStyle, "None")
                    native.Padding = WinForms.Padding(0)

                    # 关闭 Win11 圆角与外边框描边
                    corner = ctypes.c_int(1)  # DWMWCP_DONOTROUND
                    dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
                    border = ctypes.c_uint(0xFFFFFFFE)  # DWMWA_COLOR_NONE
                    dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), ctypes.sizeof(border))

                    mon_rect = _get_monitor_rect(hwnd)
                    if mon_rect:
                        x, y, w, h = mon_rect
                        # 不用 Maximized，直接无边框精确贴齐物理屏幕矩形，彻底消除边缘白边
                        user32.SetWindowPos(
                            hwnd,
                            0,
                            x,
                            y,
                            w,
                            h,
                            SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOOWNERZORDER,
                        )
                    self._is_fullscreen = True
                elif not enable and self._is_fullscreen:
                    if self._saved_border_style is not None:
                        native.FormBorderStyle = self._saved_border_style
                    else:
                        native.FormBorderStyle = WinForms.FormBorderStyle.Sizable
                    native.WindowState = WinForms.FormWindowState.Normal

                    corner = ctypes.c_int(0)
                    dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))
                    border = ctypes.c_uint(0xFFFFFFFF)
                    dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border), ctypes.sizeof(border))

                    if self._saved_rect:
                        x, y, w, h = self._saved_rect
                        user32.SetWindowPos(
                            hwnd,
                            0,
                            x,
                            y,
                            w,
                            h,
                            SWP_FRAMECHANGED | SWP_SHOWWINDOW | SWP_NOOWNERZORDER,
                        )
                    self._is_fullscreen = False
            except Exception:
                # 回退默认实现
                if enable != self._is_fullscreen:
                    self._window.toggle_fullscreen()
                    self._is_fullscreen = enable
            finally:
                done.set()

        try:
            from System import Action  # type: ignore

            if native.InvokeRequired:
                native.Invoke(Action(_do))
            else:
                _do()
            done.wait(timeout=1.5)
        except Exception:
            if enable != self._is_fullscreen:
                self._window.toggle_fullscreen()
                self._is_fullscreen = enable
        if save_pref:
            pref = dict(self._window_pref or _load_window_pref())
            pref["fullscreen"] = bool(self._is_fullscreen)
            if self._saved_rect and (int(pref.get("width") or 0) < 900 or int(pref.get("height") or 0) < 600):
                pref["width"] = int(self._saved_rect[2])
                pref["height"] = int(self._saved_rect[3])
            self._window_pref = _save_window_pref(pref)
        return self._is_fullscreen

    def toggle_fullscreen(self) -> bool:
        return self._apply_native_fullscreen(not self._is_fullscreen, save_pref=True)

    def set_fullscreen(self, enable: bool) -> bool:
        return self._apply_native_fullscreen(bool(enable), save_pref=True)

    def set_window_size(self, width: int, height: int, res_key: str = "") -> dict:
        return self._set_centered_rect(width, height, res_key=res_key, save_pref=True)

    def pick_folder(self, initial_dir: str = "") -> dict:
        if not self._window:
            return {"ok": False, "path": ""}
        try:
            dialog_type = getattr(getattr(webview, "FileDialog", None), "FOLDER", None)
            if dialog_type is None:
                dialog_type = getattr(webview, "FOLDER_DIALOG", 20)
            kwargs = {}
            if initial_dir and Path(initial_dir).is_dir():
                kwargs["directory"] = str(Path(initial_dir))
            result = self._window.create_file_dialog(dialog_type, **kwargs)
            if result and len(result) > 0:
                return {"ok": True, "path": str(result[0])}
            return {"ok": False, "path": ""}
        except Exception as exc:
            return {"ok": False, "path": "", "error": str(exc)}

    def pick_file(self, title: str = "", file_types: list[str] | None = None, initial_dir: str = "") -> dict:
        if not self._window:
            return {"ok": False, "path": ""}
        try:
            dialog_type = getattr(getattr(webview, "FileDialog", None), "OPEN", None)
            if dialog_type is None:
                dialog_type = getattr(webview, "OPEN_DIALOG", 10)
            kwargs: dict = {}
            if initial_dir and Path(initial_dir).is_dir():
                kwargs["directory"] = str(Path(initial_dir))
            if file_types and isinstance(file_types, list):
                kwargs["file_types"] = tuple(str(x) for x in file_types)
            result = self._window.create_file_dialog(dialog_type, **kwargs)
            if result and len(result) > 0:
                return {"ok": True, "path": str(result[0])}
            return {"ok": False, "path": ""}
        except Exception as exc:
            return {"ok": False, "path": "", "error": str(exc)}

    def save_text_file(
        self,
        default_name: str = "export.json",
        content: str = "",
        file_types: list[str] | None = None,
        initial_dir: str = "",
    ) -> dict:
        """弹出 Windows 原生「另存为」窗口并将 UTF-8 文本写入磁盘。"""
        if not self._window:
            return {"ok": False, "path": "", "error": "窗口未就绪"}
        try:
            dialog_type = getattr(getattr(webview, "FileDialog", None), "SAVE", None)
            if dialog_type is None:
                dialog_type = getattr(webview, "SAVE_DIALOG", 30)
            safe_name = re.sub(r'[\\/:*?"<>|]+', "_", str(default_name or "export.json")).strip() or "export.json"
            kwargs: dict = {"save_filename": safe_name}
            if initial_dir and Path(initial_dir).is_dir():
                kwargs["directory"] = str(Path(initial_dir))
            if file_types and isinstance(file_types, list):
                kwargs["file_types"] = tuple(str(x) for x in file_types)
            else:
                kwargs["file_types"] = ("JSON 文件 (*.json)", "所有文件 (*.*)")
            result = self._window.create_file_dialog(dialog_type, **kwargs)
            if not result:
                return {"ok": False, "cancelled": True, "path": ""}
            target_raw = result[0] if isinstance(result, (list, tuple)) else result
            target = Path(str(target_raw))
            if not target.suffix and "." in safe_name:
                target = target.with_suffix("." + safe_name.rsplit(".", 1)[-1])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(content or ""), encoding="utf-8")
            return {"ok": True, "path": str(target)}
        except Exception as exc:
            return {"ok": False, "path": "", "error": str(exc)}

    def save_binary_file(
        self,
        default_name: str = "export.png",
        b64_content: str = "",
        file_types: list[str] | None = None,
        initial_dir: str = "",
    ) -> dict:
        """弹出 Windows 原生「另存为」窗口并将 Base64 二进制内容（如酒馆 V2 PNG 角色卡）写入磁盘。"""
        if not self._window:
            return {"ok": False, "path": "", "error": "窗口未就绪"}
        try:
            dialog_type = getattr(getattr(webview, "FileDialog", None), "SAVE", None)
            if dialog_type is None:
                dialog_type = getattr(webview, "SAVE_DIALOG", 30)
            safe_name = re.sub(r'[\\/:*?"<>|]+', "_", str(default_name or "export.png")).strip() or "export.png"
            kwargs: dict = {"save_filename": safe_name}
            if initial_dir and Path(initial_dir).is_dir():
                kwargs["directory"] = str(Path(initial_dir))
            if file_types and isinstance(file_types, list):
                kwargs["file_types"] = tuple(str(x) for x in file_types)
            else:
                kwargs["file_types"] = ("PNG 图片 (*.png)", "所有文件 (*.*)")
            result = self._window.create_file_dialog(dialog_type, **kwargs)
            if not result:
                return {"ok": False, "cancelled": True, "path": ""}
            target_raw = result[0] if isinstance(result, (list, tuple)) else result
            target = Path(str(target_raw))
            if not target.suffix and "." in safe_name:
                target = target.with_suffix("." + safe_name.rsplit(".", 1)[-1])
            raw_b64 = str(b64_content or "").strip()
            if raw_b64.startswith("data:") and "," in raw_b64:
                raw_b64 = raw_b64.split(",", 1)[1]
            data = base64.b64decode(raw_b64)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            return {"ok": True, "path": str(target), "size": len(data)}
        except Exception as exc:
            return {"ok": False, "path": "", "error": str(exc)}


def _enable_webview_media_permissions(window) -> None:
    """为本机 127.0.0.1 的 EdgeChromium WebView2 自动放行麦克风与摄像头权限。"""
    if window is None:
        return
    native = getattr(window, "native", None)
    if native is None:
        return

    def _hook() -> None:
        try:
            wv = getattr(native, "webview", None)
            if wv is None:
                return
            core = getattr(wv, "CoreWebView2", None)
            if core is None:
                return
            if getattr(wv, "_neko_media_perm_hooked", False):
                return

            def _on_perm(sender, args) -> None:
                try:
                    kind_name = str(getattr(args, "PermissionKind", "")).lower()
                    uri = str(getattr(args, "Uri", "")).lower()
                    is_local = ("127.0.0.1" in uri) or ("localhost" in uri) or not uri
                    if is_local and any(
                        k in kind_name for k in ("microphone", "camera", "clipboard", "notification")
                    ):
                        state_enum = type(args.State)
                        allow_val = getattr(state_enum, "Allow", 1)
                        args.State = allow_val
                except Exception:
                    pass

            core.PermissionRequested += _on_perm
            setattr(wv, "_neko_media_perm_hooked", True)
        except Exception:
            pass

    try:
        from System import Action  # type: ignore

        if native.InvokeRequired:
            native.Invoke(Action(_hook))
        else:
            _hook()
    except Exception:
        pass


def _apply_window_icon(window) -> None:
    icon_path = APP_DIR / "assets" / "icon.ico"
    if not icon_path.is_file() or window is None:
        return
    native = getattr(window, "native", None)
    if native is None:
        return

    def _set() -> None:
        try:
            import System.Drawing as Drawing  # type: ignore

            native.Icon = Drawing.Icon(str(icon_path))
        except Exception:
            pass

    try:
        from System import Action  # type: ignore

        if native.InvokeRequired:
            native.Invoke(Action(_set))
        else:
            _set()
    except Exception:
        pass


def main() -> None:
    # 允许 EdgeChromium WebView2 桌面端首次启动即直接自动播放开场钢琴与星盘动画
    extra_wv_args = os.environ.get("WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS", "").strip()
    if "--autoplay-policy=" not in extra_wv_args:
        os.environ["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"] = (
            f"{extra_wv_args} --autoplay-policy=no-user-gesture-required".strip()
        )
    _enable_dpi_awareness()
    _ensure_data_dirs()
    cache_dir = USER_DIR / ".webview_cache"
    cache_dir.mkdir(exist_ok=True)
    server, port = start_local_server()
    api = DesktopApi(port=port)
    global _ACTIVE_DESKTOP_API
    _ACTIVE_DESKTOP_API = api
    init_metrics = _get_monitor_metrics(None)
    init_x, init_y, init_w, init_h = _calc_adaptive_window_size(init_metrics)
    saved_pref = _load_window_pref()
    if saved_pref.get("resKey") != "auto" and int(saved_pref.get("width") or 0) >= 900 and int(saved_pref.get("height") or 0) >= 600:
        _, _, ww, wh = init_metrics["work"]
        init_w = max(960, min(ww, int(saved_pref["width"])))
        init_h = max(600, min(wh, int(saved_pref["height"])))
    scale = max(1.0, float(init_metrics.get("scale") or 1.0))
    # pywebview WinForms 内部会再乘一次 DPI scale，传入逻辑尺寸防止首帧放大偏到右下角
    logical_w = max(960, int(round(init_w / scale)))
    logical_h = max(600, int(round(init_h / scale)))
    try:
        LOG_PATH.write_text(
            f"Starting NekoStage on http://127.0.0.1:{port}/ (phys {init_w}x{init_h}, scale {scale}, pref={saved_pref})\n",
            encoding="utf-8",
        )
        window = webview.create_window(
            title="NekoStage",
            url=f"http://127.0.0.1:{port}/",
            width=logical_w,
            height=logical_h,
            min_size=(900, 600),
            background_color="#0e152b",
            on_top=False,
            js_api=api,
        )
        api.bind(window)

        def _on_shown() -> None:
            print("SHOWN", flush=True)
            _apply_window_icon(window)
            # 恢复上次退出前保存的分辨率或全屏模式（首次默认自适应居中）
            api.restore_window_pref()
            # 启动时仅温和激活到前台一次，绝不开启全程置顶
            api._bring_to_front_once(window)

        def _on_loaded() -> None:
            print("LOADED", flush=True)
            _enable_webview_media_permissions(window)

        window.events.shown += _on_shown
        window.events.closing += api.save_current_window_pref
        window.events.loaded += _on_loaded

        webview.start(
            gui="edgechromium",
            debug=False,
            private_mode=False,
            storage_path=str(cache_dir),
        )
    except Exception:
        import traceback
        LOG_PATH.write_text(traceback.format_exc(), encoding="utf-8")
        raise
    finally:
        _stop_proxy_server()
        _stop_qqbot_managed()
        _stop_qqbot_server()
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
