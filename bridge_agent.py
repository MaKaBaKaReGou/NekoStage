#!/usr/bin/env python3
"""
NekoStage 双向外部 AI 实时联动守候脚本（零第三方依赖，仅用 Python 标准库）
Original Project By ともこ (GitHub: MaKaBaKaReGou | QQ: 3170586513 | Group: 790619623)

用法：
  1) 查看连接状态：
     python bridge_agent.py status
  2) 阻塞等待用户在 NekoStage 舞台发来一条新消息（收到后打印并退出，适合后台任务自动唤醒）：
     python bridge_agent.py wait
  3) 回复刚收到的那条 NekoStage 消息（立刻在舞台切立绘、打字机演出来并播语音）：
     python bridge_agent.py reply --text "[happy]（竖起耳朵）收到啦！"
     python bridge_agent.py reply --id req_xxx --file reply.txt
  4) 外部 AI 主动推送一段演出到 NekoStage 舞台（无需用户先在软件内发消息）：
     python bridge_agent.py push --text "[shy]（脸红）偷偷来舞台看看你～"
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
BRIDGE_STATE_FILE = SCRIPT_DIR / "data" / "bridge_state.json"


def _discover_base_url(explicit_url: str = "") -> str:
    if explicit_url.strip():
        return explicit_url.strip().rstrip("/")
    if BRIDGE_STATE_FILE.is_file():
        try:
            data = json.loads(BRIDGE_STATE_FILE.read_text(encoding="utf-8"))
            port = int(data.get("appPort") or 0)
            if port > 0:
                return f"http://127.0.0.1:{port}"
        except Exception:
            pass
    # 自动扫描 NekoStage 默认本地端口段 18765..18784
    for p in range(18765, 18785):
        url = f"http://127.0.0.1:{p}/api/bridge/status"
        try:
            with urllib.request.urlopen(url, timeout=0.6) as r:
                if r.status == 200:
                    return f"http://127.0.0.1:{p}"
        except Exception:
            continue
    return "http://127.0.0.1:18765"


def _req_json(base_url: str, path: str, payload: dict | None = None, timeout: float = 35.0) -> dict:
    url = f"{base_url}{path}"
    if payload is None:
        req = urllib.request.Request(url, method="GET")
    else:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", errors="replace"))


def cmd_status(base_url: str) -> int:
    try:
        res = _req_json(base_url, "/api/bridge/status", timeout=5)
        print(json.dumps(res, ensure_ascii=False, indent=2))
        return 0
    except Exception as exc:
        print(f"[NekoStage Bridge] 未检测到正在运行的 NekoStage（{base_url}）：{exc}", file=sys.stderr)
        return 1


def cmd_wait(base_url: str, max_seconds: int) -> int:
    deadline = time.time() + max_seconds if max_seconds > 0 else 0.0
    print(f"[NekoStage Bridge] 正在守候 {base_url} 的舞台消息…", file=sys.stderr, flush=True)
    while True:
        if deadline and time.time() >= deadline:
            print("[NekoStage Bridge] 等待超时，未收到新消息。", file=sys.stderr)
            return 2
        try:
            res = _req_json(base_url, "/api/bridge/wait-inbox", {"waitSec": 25}, timeout=32)
            item = res.get("item")
            if item:
                fp_file = Path(__file__).resolve().parent / "data" / "bridge_last_profile.txt"
                cur_fp = str(item.get("profileFingerprint") or "").strip()
                prev_fp = ""
                try:
                    if fp_file.exists():
                        prev_fp = fp_file.read_text(encoding="utf-8").strip()
                except Exception:
                    prev_fp = ""
                profile_changed = bool(cur_fp and cur_fp != prev_fp)
                if cur_fp:
                    try:
                        fp_file.parent.mkdir(parents=True, exist_ok=True)
                        fp_file.write_text(cur_fp, encoding="utf-8")
                    except Exception:
                        pass

                print("【NekoStage 舞台来信】")
                print(f"requestId: {item.get('id', '')}")
                print(f"角色: {item.get('charName', '猫猫')} | 玩家: {item.get('playerName', '你')} | 场景: {item.get('sceneName', '')}")
                if item.get("activeOutfit"):
                    print(f"当前装扮: {item.get('activeOutfit')}")
                if profile_changed:
                    print("\n【角色或舞台演出规则已更新，请立刻按以下最新完整规则执行】")
                    if item.get("fullSystemPrompt"):
                        print(item.get("fullSystemPrompt"))
                    else:
                        if item.get("charBio"):
                            print(f"简介: {item.get('charBio')}")
                        if item.get("charPrompt"):
                            print(f"最新人设:\n{item.get('charPrompt')}")
                        if item.get("outfitsHint"):
                            print(f"可用装扮: {item.get('outfitsHint')}")
                print(f"\n玩家消息: {item.get('userText', '')}")
                attachments = item.get("attachments") or []
                if attachments:
                    print("\n--- 玩家附带的多模态文件 ---")
                    for att in attachments:
                        kind = att.get("kind", "file")
                        name = att.get("name", "未命名")
                        saved = att.get("savedPath", "")
                        meta = att.get("meta", "")
                        print(f"- [{kind}] {name} {meta} | 本地路径: {saved}")
                        if att.get("textPreview"):
                            print(f"  节选: {str(att['textPreview'])[:400]}")
                recent = item.get("recentHistory") or []
                if recent:
                    print("\n--- 最近对话参考 ---")
                    for m in recent[-8:]:
                        sp = m.get("speaker") or m.get("role") or ""
                        print(f"{sp}: {m.get('content', '')}")
                if item.get("emotionHint"):
                    print(f"\n--- 可用情绪标签 ---\n{item['emotionHint']}")
                print(f"\n请使用以下命令把回复推回 NekoStage 舞台，发完后立刻再次后台运行 wait 守候下一句：")
                print(f'python "{Path(__file__).resolve()}" reply --id "{item.get("id", "")}" --text "你的角色回复"')
                return 0
        except urllib.error.URLError:
            time.sleep(2.0)
            base_url = _discover_base_url("")
        except KeyboardInterrupt:
            return 130
        except Exception:
            time.sleep(2.0)


def _read_text_arg(text: str | None, file_path: str | None) -> str:
    if file_path:
        return Path(file_path).read_text(encoding="utf-8").strip()
    if text is not None:
        return text.strip()
    if not sys.stdin.isatty():
        return sys.stdin.read().strip()
    return ""


def cmd_reply(base_url: str, req_id: str, text: str) -> int:
    if not text:
        print("错误：回复内容不能为空，请通过 --text / --file / stdin 提供。", file=sys.stderr)
        return 1
    res = _req_json(base_url, "/api/bridge/reply", {"requestId": req_id, "reply": text}, timeout=10)
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res.get("ok") else 1


def cmd_push(base_url: str, text: str, char_name: str) -> int:
    if not text:
        print("错误：推送内容不能为空，请通过 --text / --file / stdin 提供。", file=sys.stderr)
        return 1
    res = _req_json(base_url, "/api/bridge/push", {"reply": text, "charName": char_name}, timeout=10)
    print(json.dumps(res, ensure_ascii=False))
    return 0 if res.get("ok") else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="NekoStage 双向外部 AI 实时联动客户端")
    parser.add_argument("--url", default="", help="可选：手动指定 NekoStage 本地地址，默认自动识别")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("status", help="查看 NekoStage 连接与信箱状态")

    p_wait = sub.add_parser("wait", help="阻塞等待 NekoStage 舞台发来下一条消息")
    p_wait.add_argument("--timeout", type=int, default=0, help="最大等待秒数（0 表示持续守候）")

    p_reply = sub.add_parser("reply", help="回复一条 NekoStage 舞台消息")
    p_reply.add_argument("--id", default="", help="可选：指定 requestId，留空默认回复最早一条待办")
    p_reply.add_argument("--text", default=None, help="回复文本（支持 [happy] / （动作） / ||| 等全部 NekoStage 演出标记）")
    p_reply.add_argument("--file", default=None, help="从 UTF-8 文本文件读取回复内容")

    p_push = sub.add_parser("push", help="外部 AI 主动推送演出到 NekoStage 舞台")
    p_push.add_argument("--text", default=None, help="推送演出文本（支持情绪标签、动作括号与分段）")
    p_push.add_argument("--file", default=None, help="从 UTF-8 文本文件读取推送内容")
    p_push.add_argument("--char", default="", help="可选：指定发言角色名")

    args = parser.parse_args()
    base_url = _discover_base_url(args.url)
    if args.cmd == "status":
        return cmd_status(base_url)
    if args.cmd == "wait":
        return cmd_wait(base_url, args.timeout)
    if args.cmd == "reply":
        return cmd_reply(base_url, args.id, _read_text_arg(args.text, args.file))
    if args.cmd == "push":
        return cmd_push(base_url, _read_text_arg(args.text, args.file), args.char)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
