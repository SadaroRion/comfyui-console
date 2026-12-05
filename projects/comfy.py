"""ComfyUI HTTP 客户端 —— 只用标准库 urllib，零额外依赖。

原则：任何失败都要翻译成"人看得懂的一句话"，绝不静默吞错。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request


class ComfyError(RuntimeError):
    """可直接展示给用户的错误。"""


# ---------------------------------------------------------------- 底层请求
def _url(base: str, path: str) -> str:
    return base.rstrip("/") + path


def _get(base: str, path: str, timeout: float = 10.0):
    try:
        with urllib.request.urlopen(_url(base, path), timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise ComfyError(_explain_http(e.code, e.read().decode("utf-8", "replace"))) from e
    except urllib.error.URLError as e:
        raise ComfyError(f"连不上 ComfyUI（{base}），确认它已经启动：{e.reason}") from e
    except json.JSONDecodeError as e:
        raise ComfyError(f"ComfyUI 返回的不是 JSON：{e}") from e


def _post(base: str, path: str, payload: dict, timeout: float = 30.0):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        _url(base, path), data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise ComfyError(_explain_http(e.code, e.read().decode("utf-8", "replace"))) from e
    except urllib.error.URLError as e:
        raise ComfyError(f"连不上 ComfyUI（{base}），确认它已经启动：{e.reason}") from e


def _explain_http(code: int, body: str) -> str:
    """把 ComfyUI 的 error / node_errors 结构翻译成一句话。"""
    try:
        d = json.loads(body)
    except Exception:
        return f"ComfyUI 返回 HTTP {code}：{body[:300]}"

    parts: list[str] = []
    err = d.get("error")
    if isinstance(err, dict):
        parts.append(str(err.get("message") or err.get("type") or err))
    elif err:
        parts.append(str(err))

    for nid, info in (d.get("node_errors") or {}).items():
        cls = info.get("class_type", "?")
        for e in info.get("errors", []) or []:
            msg = e.get("message") or e.get("details") or str(e)
            parts.append(f"节点 {nid}（{cls}）：{msg}")

    return "ComfyUI 拒绝了这次提交：" + ("；".join(parts) if parts else body[:300])


# ---------------------------------------------------------------- 对外接口
def health(base: str, timeout: float = 4.0) -> dict:
    """探活。失败也返回结构化结果，供界面亮红灯。"""
    try:
        d = _get(base, "/system_stats", timeout=timeout)
    except ComfyError as e:
        return {"ok": False, "url": base, "error": str(e)}

    ver = (d.get("system") or {}).get("comfyui_version", "?")
    dev = (d.get("devices") or [{}])[0]
    return {
        "ok": True,
        "url": base,
        "version": ver,
        "gpu": dev.get("name", "?"),
        "vram_total": dev.get("vram_total", 0),
        "vram_free": dev.get("vram_free", 0),
    }


def object_info(base: str) -> dict:
    return _get(base, "/object_info", timeout=20.0)


def submit(base: str, workflow: dict, client_id: str = "dafeiyu-console") -> str:
    d = _post(base, "/prompt", {"prompt": workflow, "client_id": client_id})
    pid = d.get("prompt_id")
    if not pid:
        raise ComfyError(f"ComfyUI 没有返回任务号：{d}")
    return pid


def cancel(base: str, pid: str) -> None:
    """删除排队任务（正在执行的需 interrupt，另算）。"""
    _post(base, "/queue", {"delete": [pid]})


def interrupt(base: str) -> None:
    _post(base, "/interrupt", {})


def job_state(base: str, pid: str) -> dict:
    """返回 {state: queued|running|done|error, images?, error?}"""
    hist = _get(base, f"/history/{pid}")
    rec = hist.get(pid) if isinstance(hist, dict) else None

    if rec:
        status = rec.get("status") or {}
        if status.get("status_str") == "error":
            msg = ""
            for m in status.get("messages", []) or []:
                if m and m[0] == "execution_error":
                    info = m[1] or {}
                    msg = info.get("exception_message") or info.get("exception_type") or ""
            return {"state": "error", "error": msg or "ComfyUI 执行失败，但没给出原因"}

        images = []
        for out in (rec.get("outputs") or {}).values():
            for img in (list(out.get("images") or []) + list(out.get("gifs") or []) + list(out.get("videos") or [])):
                images.append(
                    {
                        "filename": img.get("filename"),
                        "subfolder": img.get("subfolder", ""),
                        "type": img.get("type", "output"),
                    }
                )
        if images:
            return {"state": "done", "images": images}
        return {"state": "running"}

    q = _get(base, "/queue")
    for item in (q.get("queue_running") or []):
        if len(item) > 1 and item[1] == pid:
            return {"state": "running"}
    for item in (q.get("queue_pending") or []):
        if len(item) > 1 and item[1] == pid:
            return {"state": "queued"}
    return {"state": "unknown"}


def fetch_image(base: str, filename: str, subfolder: str = "", kind: str = "output") -> bytes:
    qs = urllib.parse.urlencode(
        {"filename": filename, "subfolder": subfolder, "type": kind}
    )
    try:
        with urllib.request.urlopen(f"{base.rstrip('/')}/view?{qs}", timeout=30) as r:
            return r.read()
    except urllib.error.URLError as e:
        raise ComfyError(f"取图失败（{filename}）：{e}") from e
