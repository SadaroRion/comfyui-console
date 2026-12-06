"""ComfyUI 控制台 —— 后端入口（FastAPI）。

启动：python -m uvicorn app:app --host 127.0.0.1 --port 8766
"""
from __future__ import annotations

import json
import os
import random
import re
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from fastapi import FastAPI, File, HTTPException, UploadFile  # noqa: E402
from fastapi.responses import FileResponse, JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel  # noqa: E402

import comfy  # noqa: E402
import promptkit  # noqa: E402

ROOT = HERE
STATIC = ROOT / "static"
WF_DIR = ROOT / "workflows"
OUT = ROOT.parent / "outputs"
PRESETS = ROOT / "presets.json"
# ==== 文件安全策略（2026-12-05 主人要求）====
# 本控制台对 ComfyUI 的模型文件是「只读名字」：模型清单靠 /object_info 拿字符串，
# 一个字节都不读、不复制、更不建硬链接。所以不存在「跨盘硬链接失败后蜕变成真拷贝、
# 把磁盘撑爆」那类问题（Tela Studio 曾出现）。
# 真正会落盘的只有两处，都是 write_bytes 的真实写入：
#   1. 出图/出视频从 ComfyUI output 读回，写进本项目 outputs（归档）
#   2. 上传参考图/首帧，写进 ComfyUI input
# 两处在写之前都会过 _disk_guard()：目标盘剩余空间不够就直接拒绝，不硬写。
# ==========================================
# ---- 本机配置：优先级 环境变量 > config.json > 默认值 ----
# config.json 放在项目根目录（不进 git），格式见 config.example.json
_CFG_PATH = ROOT.parent / "config.json"
_CFG = {}
if _CFG_PATH.exists():
    try:
        _CFG = json.loads(_CFG_PATH.read_text(encoding="utf-8"))
    except Exception:
        _CFG = {}

# ComfyUI 地址：默认本地 8188
COMFY_URL = (os.environ.get("COMFY_URL") or _CFG.get("comfy_url") or "http://127.0.0.1:8188").rstrip("/")
# 图生图的参考图/视频首帧要放进 ComfyUI 的 input 目录，它才认得这个文件名
COMFY_INPUT = Path(
    os.environ.get("COMFY_INPUT")
    or _CFG.get("comfy_input")
    or (ROOT.parent / "ComfyUI" / "input")
)

OUT.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="ComfyUI 控制台", version="1.0")

# 内存态：pid -> {params, started, files}
JOBS: dict[str, dict] = {}
_health_cache: dict = {"at": 0.0, "data": None}


# ------------------------------------------------------------------ 工具
def load_workflow(wid: str) -> tuple[dict, dict]:
    path = WF_DIR / f"{wid}.json"
    if not path.exists():
        raise HTTPException(404, f"没有这个 workflow：{wid}")
    raw = json.loads(path.read_text(encoding="utf-8"))
    meta = raw.get("meta", {})
    wf = raw.get("workflow", {})
    if not wf:
        raise HTTPException(500, f"{wid}.json 里没有 workflow 节点")
    return meta, wf


def set_path(obj: dict, dotted: str, value) -> None:
    """按 "inputs.text" 这样的点路径写值。"""
    keys = dotted.split(".")
    cur = obj
    for k in keys[:-1]:
        cur = cur.setdefault(k, {})
    cur[keys[-1]] = value


def workflow_list() -> list[dict]:
    items = []
    for p in sorted(WF_DIR.glob("*.json")):
        try:
            meta = json.loads(p.read_text(encoding="utf-8")).get("meta", {})
        except Exception:
            continue
        items.append(
            {
                "id": p.stem,
                "name": meta.get("name", p.stem),
                "desc": meta.get("desc", ""),
                "kind": meta.get("kind", "image"),
                "modes": {k: v.get("label", k) for k, v in (meta.get("modes") or {}).items()},
                "defaults": meta.get("defaults", {}),
                "size_presets": meta.get("size_presets", []),
                "model_slots": meta.get("model_slots", {}),
            }
        )
    return items


def safe_tag(text: str) -> str:
    text = re.sub(r"[^0-9A-Za-z_\u4e00-\u9fa5-]", "_", text or "")
    return re.sub(r"_+", "_", text).strip("_")[:24] or "aigirl"


def _disk_guard(target_dir, need_bytes: int) -> None:
    """写文件前先看目标盘还剩多少。不够就抛 507，绝不硬写把盘撑爆。"""
    try:
        free = shutil.disk_usage(str(target_dir)).free
    except Exception:
        return
    if free < need_bytes * 2:
        raise HTTPException(
            507,
            "目标盘空间不够：" + str(target_dir) + " 所在盘只剩 "
            + f"{free / 1e9:.1f}GB，这次要写 {need_bytes / 1e9:.2f}GB。先清点空间再试。",
        )


def archive(pid: str, images: list[dict], params: dict) -> list[dict]:
    """把 ComfyUI 的产出落到 outputs/，文件名带参数，便于回看复现。"""
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    saved = []
    for i, img in enumerate(images):
        try:
            raw = comfy.fetch_image(
                COMFY_URL, img["filename"], img.get("subfolder", ""), img.get("type", "output")
            )
        except comfy.ComfyError:
            continue
        name = (
            f"{stamp}_{safe_tag(params.get('workflow_id', 'anima'))}_"
            f"{safe_tag(params.get('tag', ''))}_"
            f"seed{params.get('seed', '?')}_"
            f"{params.get('width') or '?'}x{params.get('height') or '?'}_"
            f"s{params.get('steps', '?')}"
            + (f"_{i}" if i else "")
            + (Path(img.get("filename") or "").suffix or ".png")
        )
        _disk_guard(OUT, len(raw))
        (OUT / name).write_bytes(raw)
        saved.append({"name": name, "url": f"/api/out/{name}"})
    return saved


def read_presets() -> list[dict]:
    if not PRESETS.exists():
        return []
    try:
        return json.loads(PRESETS.read_text(encoding="utf-8"))
    except Exception:
        return []


def write_presets(items: list[dict]) -> None:
    PRESETS.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding="utf-8")


# ------------------------------------------------------------------ 模型
class GenIn(BaseModel):
    workflow_id: str = "anima"
    prompt: str = ""
    negative: str = ""
    width: int = 832
    height: int = 1216
    steps: int = 12
    cfg: float = 1.0
    sampler: str = "er_sde"
    scheduler: str = "simple"
    seed: int = -1
    lora_strength: float = 0.8
    lora_char: str = ""        # 人物 LoRA 文件名（空=用模板默认）
    lora_style: str = ""       # 画风 LoRA 文件名（空=用模板默认）
    lora_style_strength: float = 0.6
    tag: str = ""
    image: str = ""          # 图生图 / 视频首帧：ComfyUI input 目录里的文件名
    denoise: float = 1.0     # 图生图：0~1，越小越贴原图
    models: dict = {}        # 模型槽位：{"unet": "...", "vae": "..."}，按模板 meta.model_slots 注入
    seconds: float = 5.0     # 视频：时长（秒）
    mode: str = "pass1"      # 视频档位：pass1 / upscale / pass2


class PresetIn(BaseModel):
    name: str
    params: dict


# ------------------------------------------------------------------ 路由
class WordIn(BaseModel):
    text: str = ""
    seg: str = ""


class WordSaveIn(BaseModel):
    zh: str
    t: str
    seg: str
    extra: bool = False
    target_book: str = ""      # true = 写进本地专用词典（不进 git）


@app.get("/api/health")
def api_health():
    now = time.time()
    if _health_cache["data"] and now - _health_cache["at"] < 5:
        return _health_cache["data"]
    data = comfy.health(COMFY_URL)
    _health_cache.update({"at": now, "data": data})
    return data


@app.get("/api/workflows")
def api_workflows():
    return {"items": workflow_list()}


@app.get("/api/builder")
def api_builder():
    return promptkit.builder_payload()


_MODELS_CACHE = {"t": 0.0, "data": {}}


def _dir_info(p) -> dict:
    from pathlib import Path as _P
    p = _P(p)
    drive = (p.drive or str(p)[:2]) if str(p) else ""
    try:
        u = shutil.disk_usage(str(p))
        return {"path": str(p), "exists": p.exists(), "drive": drive,
                "free_gb": round(u.free / 1e9, 1), "total_gb": round(u.total / 1e9, 1)}
    except Exception as e:
        return {"path": str(p), "exists": False, "drive": drive, "error": str(e)}


@app.get("/api/paths")
def api_paths():
    """给前端展示：本项目 outputs / ComfyUI input 各在哪、是否同盘、还剩多少。

    顺带说明一件事——模型文件不在这套逻辑里，只读名字不碰字节。
    """
    a = _dir_info(OUT)
    b = _dir_info(COMFY_INPUT)
    same = bool(a.get("drive")) and a.get("drive") == b.get("drive")
    return {
        "outputs": a,
        "comfy_input": b,
        "same_drive": same,
        "note": ("两边同盘：复制只是同盘读写，不会把模型或图另外占一份到别的盘。"
                 if same else
                 "两边不同盘：上传首帧/参考图是真实复制（不是硬链接），已按体积做空间守卫。"),
        "model_files": "只通过 /object_info 读模型名字，不复制、不链接、不改动。",
    }


@app.get("/api/deep")
def api_deep(seg: str = "", q: str = "", offset: int = 0, limit: int = 80, random: int = 0, n: int = 5):
    """本地深层词典分页查询（只有 lexicon_level=deep 时才有内容）。

    random=1 时忽略 offset/limit，改为从当前筛选结果里随机抽 n 条。
    """
    lv = promptkit.lexicon_level()
    if lv != "deep":
        return {"ok": False, "error": "深层词典没启用（projects/lexicon_level.txt 写 deep 后刷新）", "total": 0, "items": [], "counts": {}}
    data = promptkit._load_deep()
    counts = {k: len(v) for k, v in data.items()}
    ql = (q or "").strip().lower()
    items = []
    for s2, mapping in data.items():
        if seg and s2 != seg:
            continue
        for zh, t in mapping.items():
            if ql and ql not in zh.lower() and ql not in t.lower():
                continue
            items.append({"seg": s2, "zh": zh, "t": t})
    total = len(items)
    if random:
        import random as _random
        nn = max(1, min(50, int(n or 5)))
        pick = _random.sample(items, nn) if total > nn else list(items)
        return {"ok": True, "total": total, "offset": 0, "counts": counts, "items": pick, "random": True}
    off = max(0, int(offset or 0))
    lim = max(1, min(300, int(limit or 80)))
    return {"ok": True, "total": total, "offset": off, "counts": counts, "items": items[off:off + lim]}


@app.get("/api/models")
def api_models(force: int = 0):
    """ComfyUI 当前可用的模型清单（60 秒缓存）。换模型不用重启控制台。"""
    now = time.time()
    if not force and _MODELS_CACHE["data"] and now - _MODELS_CACHE["t"] < 60:
        return _MODELS_CACHE["data"]
    try:
        oi = comfy.object_info(COMFY_URL)
    except Exception as e:
        raise HTTPException(503, f"读不到 ComfyUI 的模型清单：{e}")

    def opts(node: str, field: str) -> list:
        try:
            v = oi.get(node, {}).get("input", {}).get("required", {}).get(field, [None])[0]
            return v if isinstance(v, list) else []
        except Exception:
            return []

    data = {
        "ckpt": opts("CheckpointLoaderSimple", "ckpt_name"),
        "unet": opts("UNETLoader", "unet_name"),
        "clip": opts("CLIPLoader", "clip_name"),
        "clip_type": opts("CLIPLoader", "type"),
        "vae": opts("VAELoader", "vae_name"),
        "lora": opts("LoraLoaderModelOnly", "lora_name"),
    }
    _MODELS_CACHE.update({"t": now, "data": data})
    return data


@app.get("/api/options")
def api_options():
    try:
        oi = comfy.object_info(COMFY_URL)
    except comfy.ComfyError as e:
        return {"ok": False, "error": str(e)}
    ks = (oi.get("KSampler") or {}).get("input", {}).get("required", {})
    return {
        "ok": True,
        "samplers": ks.get("sampler_name", [[]])[0],
        "schedulers": ks.get("scheduler", [[]])[0],
    }


@app.post("/api/upload")
async def api_upload(file: UploadFile = File(...)):
    """收一张参考图，存进 ComfyUI 的 input 目录，返回它认的文件名。"""
    if not COMFY_INPUT.exists():
        raise HTTPException(500, f"找不到 ComfyUI 的 input 目录：{COMFY_INPUT}")
    ext = Path(file.filename or "x.png").suffix.lower()
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
        raise HTTPException(400, "只收 png / jpg / webp / bmp")
    data = await file.read()
    if len(data) > 30 * 1024 * 1024:
        raise HTTPException(400, "图片超过 30MB，先压一下再传")
    name = f"console_up_{int(time.time() * 1000)}{ext}"
    _disk_guard(COMFY_INPUT, len(data))
    (COMFY_INPUT / name).write_bytes(data)
    return {"ok": True, "name": name, "bytes": len(data)}


@app.get("/api/presets")
def api_presets():
    return {"items": read_presets()}


@app.post("/api/presets")
def api_add_preset(p: PresetIn):
    items = [i for i in read_presets() if i.get("name") != p.name]
    items.append({"name": p.name, "params": p.params})
    write_presets(items)
    return {"ok": True, "items": items}


@app.delete("/api/presets/{name}")
def api_del_preset(name: str):
    items = [i for i in read_presets() if i.get("name") != name]
    write_presets(items)
    return {"ok": True, "items": items}


@app.post("/api/wordgen")
def api_wordgen(w: WordIn):
    """中文 -> 英文词条（整词优先，其次最长匹配切分）。"""
    try:
        return promptkit.wordgen(w.text, w.seg)
    except Exception as e:
        return {"ok": False, "input": w.text, "groups": [], "source": "none",
                "unknown": w.text, "error": f"生成失败：{e}"}


@app.post("/api/wordgen/save")
def api_wordgen_save(w: WordSaveIn):
    """把一条词条写进词典，成功后前端刷新词条按钮。"""
    try:
        res = promptkit.save_word(w.zh, w.t, w.seg, extra=w.extra, target_book=w.target_book)
        if res.get("ok"):
            res["lib"] = promptkit._merged_lib()
        return res
    except Exception as e:
        return {"ok": False, "error": f"保存失败：{e}"}


@app.post("/api/generate")
def api_generate(g: GenIn):
    if not (g.prompt or "").strip():
        raise HTTPException(400, "正向提示词是空的，写点什么再生成")
    if not (1 <= g.steps <= 60):
        raise HTTPException(400, "步数要在 1~60 之间")

    meta, wf = load_workflow(g.workflow_id)
    # 视频的宽高由 megapixels + 画幅比例决定，前端传的尺寸不参与，也不该拦
    if meta.get("kind") != "video" and not (256 <= g.width <= 2048 and 256 <= g.height <= 2048):
        raise HTTPException(400, "尺寸要在 256~2048 之间")
    params = g.model_dump()
    params["seed"] = g.seed if g.seed >= 0 else random.randint(1, 2**31 - 1)
    params["tag"] = (g.tag or "aigirl").strip()

    # 模型槽位注入：模板 meta.model_slots 声明要换哪些 loader 的入参
    for _key, _spec in (meta.get("model_slots") or {}).items():
        _val = (g.models or {}).get(_key)
        if _val is None or _val == "":
            continue
        _node = wf.get(_spec.get("node"))
        if isinstance(_node, dict):
            set_path(_node, _spec.get("path", "inputs."), _val)

    # 画质前缀：用户串里没写就自动补，避免画质掉档
    prompt = (g.prompt or "").strip()
    prefix = meta.get("prompt_prefix", "")
    if prefix and "masterpiece" not in prompt.lower():
        prompt = prefix + prompt
    params["prompt"] = prompt
    params["negative"] = (g.negative or "").strip() or meta.get("defaults", {}).get("negative", "")

    mapping = meta.get("params", {})
    values = {
        "prompt": prompt,
        "negative": params["negative"],
        "width": g.width,
        "height": g.height,
        "seed": params["seed"],
        "steps": g.steps,
        "cfg": g.cfg,
        "sampler": g.sampler,
        "scheduler": g.scheduler,
        "lora_strength": g.lora_strength,
        "lora_char_name": (g.lora_char or meta.get("defaults", {}).get("lora_char") or ""),
        "lora_style_name": (g.lora_style or meta.get("defaults", {}).get("lora_style") or ""),
        "lora_style_strength": float(g.lora_style_strength),
        "image": g.image,
        "denoise": g.denoise,
        "filename_prefix": f"console_{safe_tag(params['tag'])}",
    }
    for key, spec in mapping.items():
        if key not in values:
            continue
        node = wf.get(spec.get("node"))
        if not isinstance(node, dict):
            continue          # 模板里没这个节点（比如没挂 LoRA）就跳过，不报错
        set_path(node, spec["path"], values[key])

    # 视频档位：把该档位要改的节点一次性盖上去（一采/超分/二采）
    mode = (g.mode or meta.get("defaults", {}).get("mode") or "").strip()
    if mode and mode in (meta.get("modes") or {}):
        for dotted, val in (meta["modes"][mode].get("set") or {}).items():
            node_id, _, tail = dotted.partition(".")
            node = wf.get(node_id)
            if isinstance(node, dict):
                set_path(node, tail, val)
        params["mode"] = mode

    # 视频时长
    sec_spec = meta.get("seconds")
    if sec_spec:
        node = wf.get(sec_spec.get("node"))
        if isinstance(node, dict):
            set_path(node, sec_spec["path"], float(g.seconds or 5.0))

    # 视频首帧（复用上传接口传进来的文件名）
    ff_spec = meta.get("first_frame")
    if ff_spec and g.image:
        node = wf.get(ff_spec.get("node"))
        if isinstance(node, dict):
            set_path(node, ff_spec["path"], g.image)
    elif meta.get("kind") == "video" and not g.image:
        raise HTTPException(400, "视频要先选一张首帧图")

    try:
        pid = comfy.submit(COMFY_URL, wf)
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e)) from e

    JOBS[pid] = {"params": params, "started": time.time(), "files": []}
    return {"ok": True, "prompt_id": pid, "params": params}


@app.get("/api/job/{pid}")
def api_job(pid: str):
    try:
        st = comfy.job_state(COMFY_URL, pid)
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e)) from e

    info = JOBS.setdefault(pid, {"params": {}, "started": time.time(), "files": []})
    st["elapsed"] = round(time.time() - info["started"], 1)

    if st.get("state") == "done" and not info.get("files"):
        info["files"] = archive(pid, st.get("images", []), info.get("params", {}))
    if info.get("files"):
        st["files"] = info["files"]
        st["params"] = info.get("params", {})
    return st


@app.post("/api/cancel/{pid}")
def api_cancel(pid: str):
    try:
        comfy.cancel(COMFY_URL, pid)
    except comfy.ComfyError as e:
        raise HTTPException(502, str(e)) from e
    return {"ok": True}


_NAME_RE = re.compile(
    r"^(?P<ts>\d{8}_\d{6})_(?P<wf>[a-z0-9_]+)_(?P<tag>.*?)_seed(?P<seed>-?\d+)"
    r"_(?P<w>\d+)x(?P<h>\d+)_s(?P<steps>\d+)(?:_(?P<idx>\d+))?\.(?P<ext>png|jpg|mp4|webm)$"
)


def _parse_name(name: str) -> dict:
    """从归档文件名里把参数读回来；解析不出来就返回空 dict。"""
    m = _NAME_RE.match(name)
    if not m:
        return {}
    d = m.groupdict()
    return {
        "workflow": d["wf"],
        "tag": d["tag"].strip("_") or "未命名",
        "seed": int(d["seed"]),
        "w": int(d["w"]),
        "h": int(d["h"]),
        "steps": int(d["steps"]),
    }


@app.get("/api/history")
def api_history(limit: int = 60, q: str = ""):
    """列出 outputs 里的成片，最新的在前。q 会按文件名做不区分大小写的子串筛选。"""
    q = (q or "").strip().lower()
    files = [p for p in OUT.iterdir() if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".webm")]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    items = []
    for p in files:
        if q and q not in p.name.lower():
            continue
        st = p.stat()
        items.append({
            "name": p.name,
            "url": f"/api/out/{p.name}",
            "size": st.st_size,
            "mtime": int(st.st_mtime),
            "kind": "video" if p.suffix.lower() in (".mp4", ".webm") else "image",
            **_parse_name(p.name),
        })
        if len(items) >= limit:
            break
    return {"items": items}


@app.delete("/api/history/{name}")
def api_history_delete(name: str):
    """删掉一张成片。只接受 outputs 目录里的 png 文件名。"""
    if "/" in name or "\\" in name or ".." in name or Path(name).suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".webm"):
        raise HTTPException(400, "非法文件名")
    p = OUT / name
    if not p.exists():
        raise HTTPException(404, "文件不存在")
    p.unlink()
    return {"ok": True, "name": name}


@app.get("/api/out/{name}")
def api_out(name: str):
    # 只允许 outputs 下的普通文件名，防止路径穿越
    if "/" in name or "\\" in name or ".." in name:
        raise HTTPException(400, "非法文件名")
    p = OUT / name
    if not p.exists():
        raise HTTPException(404, "文件不存在")
    return FileResponse(p, media_type="image/png")


app.mount("/static", StaticFiles(directory=str(STATIC)), name="static")


@app.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@app.exception_handler(HTTPException)
def http_error(_request, exc: HTTPException):
    return JSONResponse(status_code=exc.status_code, content={"ok": False, "error": exc.detail})
