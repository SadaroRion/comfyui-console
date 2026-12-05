"""提示词生成器：分段词库 + 角色卡。

角色卡不在这里手写第二份，而是直接从 _scripts/anima出图.py 里读 CHARS，
保证「界面看到的 tag」和「命令行脚本画出来的 tag」永远同一套。
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import sys

# 角色卡来源（可选）：指向本机 anima 出图脚本；找不到就只用内置通用角色，不影响启动
ANIMA_SCRIPT = (os.environ.get("ANIMA_SCRIPT") or "").strip()
ZH2EN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "zh2en.json")

# ---- 本地扩展词典（不进 git）----
# 词条文件：projects/zh2en_local.json      → 已在 .gitignore 里
# 开关文件：projects/local_dict.on              → 同样在 .gitignore 里
# 环境变量：COMFY_LOCAL_DICT=1          → 临时开启
# 默认关闭：配置缺失、开关没开，一律当作没有这本词典。
_HERE = os.path.dirname(os.path.abspath(__file__))
LOCAL_DICT_FILE = os.path.join(_HERE, "zh2en_local.json")
LOCAL_DICT_SWITCH = os.path.join(_HERE, "local_dict.on")
LOCAL_DICT_SEGS = ("quality", "outfit", "action", "scene", "lighting")

# ---- 风险拦截规则（出图前检查提示词）----
# 规则文件：projects/risk_rules.json  → 改完不用重启，下次出图即生效
RISK_RULES = os.path.join(_HERE, "risk_rules.json")


def local_dict_enabled() -> bool:
    """开关：环境变量 or 本地的 local_dict.on 文件。两者都不在就是关。"""
    env = (os.environ.get("COMFY_LOCAL_DICT") or "").strip().lower()
    if env in ("1", "true", "on", "yes"):
        return True
    return os.path.exists(LOCAL_DICT_SWITCH)

# 画质前缀（与 anima出图.py 的 QUALITY_PREFIX 一致）
QUALITY = "masterpiece, best quality, score_7, none"

# 负向提示词默认串
NEGATIVE_DEFAULT = (
    "worst quality, low quality, score_1, score_2, score_3, "
    "artist name, blurry, jpeg artifacts, chromatic aberration"
)

# 负向每一项的作用（给界面做悬停说明）
NEGATIVE_NOTES = [
    ("worst quality", "最差质量，压掉明显劣化"),
    ("low quality", "低质量"),
    ("score_1 / score_2 / score_3", "低评分档，抑制崩坏"),
    ("artist name", "不要画出画师署名/水印"),
    ("blurry", "模糊"),
    ("jpeg artifacts", "压缩噪点"),
    ("chromatic aberration", "色差紫边"),
]

# 常用词库：t = 实际插入的英文，zh = 给人看的中文
# 动作细分（界面「精细调节」面板的四组，不属于五段主词库）
ACTION_DETAIL = {
    "姿势": [
        {"t": "lying on stomach", "zh": "趴着"},
        {"t": "lying on side", "zh": "侧躺"},
        {"t": "squatting, crouching", "zh": "蹲下"},
        {"t": "running", "zh": "跑步"},
        {"t": "dancing", "zh": "跳舞"},
        {"t": "hugging own knees", "zh": "抱膝"},
        {"t": "leaning against wall", "zh": "倚靠"},
        {"t": "stretching", "zh": "伸懒腰"},
    ],
    "朝向": [
        {"t": "facing viewer", "zh": "正面"},
        {"t": "profile, side view", "zh": "侧面"},
        {"t": "looking back over shoulder", "zh": "回眸"},
        {"t": "looking down", "zh": "低头"},
        {"t": "looking up", "zh": "抬头"},
        {"t": "closed eyes", "zh": "闭眼"},
    ],
    "镜头": [
        {"t": "full body", "zh": "全身"},
        {"t": "upper body", "zh": "半身"},
        {"t": "close-up", "zh": "特写"},
        {"t": "from above", "zh": "俯视"},
        {"t": "from below", "zh": "仰视"},
        {"t": "from behind", "zh": "背面"},
    ],
    "手部": [
        {"t": "hand on hip", "zh": "叉腰"},
        {"t": "crossed arms", "zh": "抱胸"},
        {"t": "reaching out", "zh": "伸手"},
        {"t": "holding umbrella", "zh": "撑伞"},
        {"t": "holding cup", "zh": "拿杯子"},
        {"t": "waving hand", "zh": "招手"},
    ],
}

LIB = {
    "outfit": [
        {"t": "maid outfit, white apron, maid headdress", "zh": "女仆装（原装）"},
        {"t": "bath towel, short towel, towel around body, bare shoulders", "zh": "浴巾裹身"},
        {"t": "white winter coat, fur trim, white scarf, black boots", "zh": "白色冬装大衣"},
        {"t": "white pajamas, nightgown, barefoot", "zh": "睡衣"},
        {"t": "sailor school uniform, pleated skirt", "zh": "水手校服"},
        {"t": "one-piece swimsuit", "zh": "连体泳衣"},
        {"t": "yukata, obi, barefoot", "zh": "浴衣"},
        {"t": "white sundress, frills", "zh": "白色连衣裙"},
        {"t": "hoodie, jeans, sneakers", "zh": "卫衣休闲"},
    ],
    "action": [
        {"t": "standing", "zh": "站着"},
        {"t": "sitting", "zh": "坐着"},
        {"t": "lying on back", "zh": "躺着"},
        {"t": "kneeling, seiza", "zh": "跪坐"},
        {"t": "walking", "zh": "走路"},
        {"t": "jumping", "zh": "跳起来"},
        {"t": "heart hands", "zh": "比心"},
        {"t": "v sign", "zh": "比耶"},
        {"t": "arms up", "zh": "双手举起"},
        {"t": "hand on cheek", "zh": "托腮"},
        {"t": "eating", "zh": "吃东西"},
        {"t": "holding bowl", "zh": "捧碗"},
    ],
    "scene": [
        {"t": "hot spring, onsen, steam, outdoor rock bath, stone edge", "zh": "露天温泉"},
        {"t": "snowy street, snow falling, buildings, street lamp", "zh": "雪夜街道"},
        {"t": "cozy bed, blanket, pillow, soft mattress", "zh": "柔软床铺"},
        {"t": "cafe, window seat, coffee cup, table", "zh": "咖啡店窗边"},
        {"t": "cherry blossoms, petals floating, park", "zh": "樱花公园"},
        {"t": "library, bookshelves, reading", "zh": "图书馆"},
        {"t": "beach, seaside, ocean waves, sand", "zh": "海边"},
        {"t": "starry sky, night, milky way", "zh": "星空下"},
        {"t": "game room, floor, tv screen, controller", "zh": "游戏房间"},
        {"t": "dining table, bowl of rice, chopsticks, food", "zh": "饭桌上"},
    ],
    "lighting": [
        {"t": "cinematic lighting, rim light, shallow depth of field", "zh": "电影感"},
        {"t": "morning sunlight, sunbeam, warm soft lighting", "zh": "清晨暖光"},
        {"t": "steam glow, warm lantern light, dim ambience", "zh": "温泉蒸汽灯"},
        {"t": "neon glow, night city, cool tones", "zh": "霓虹夜城"},
        {"t": "soft diffused light, pastel tones, dreamy atmosphere", "zh": "柔光梦幻"},
        {"t": "moonlight, cool blue tones, night", "zh": "冷色月光"},
        {"t": "backlight, sun flare, outdoor", "zh": "逆光日光"},
    ],
}


def _load_chars() -> dict:
    """读角色卡：优先内置 anima_cards.py；设了 ANIMA_SCRIPT 环境变量就用外部脚本。

    两处都失败就返回空，前端自动降级为手填。
    """
    # 1) 内置角色卡（推荐，开箱可用）
    try:
        import anima_cards  # 同目录
        chars = dict(getattr(anima_cards, "CHARS", {}) or {})
        if chars:
            return chars
    except Exception:
        pass
    # 2) 外部脚本（可选，方便自己维护）
    if not ANIMA_SCRIPT:
        return {}
    try:
        spec = importlib.util.spec_from_file_location("_anima_card", ANIMA_SCRIPT)
        if spec is None or spec.loader is None:
            return {}
        mod = importlib.util.module_from_spec(spec)
        old_argv = sys.argv
        sys.argv = ["_anima_card"]  # 防止脚本误吃命令行参数
        try:
            spec.loader.exec_module(mod)
        finally:
            sys.argv = old_argv
        return dict(getattr(mod, "CHARS", {}) or {})
    except Exception:
        return {}


def _load_zh2en() -> dict:
    """读中文→英文词典；文件不存在/坏了就返回空，不影响主流程。"""
    try:
        with open(ZH2EN, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _load_local_dict() -> dict:
    """读本地 本地扩展词典。关闭 / 文件缺失 / 内容坏了 → 返回空 dict，绝不抛错。

    结构与 zh2en.json 完全一致：{段: {中文: 英文}}。
    下划线开头的键（_说明/_示例…）是给人看的注释，加载时跳过。
    """
    if not local_dict_enabled():
        return {}
    if not os.path.exists(LOCAL_DICT_FILE):
        return {}
    try:
        with open(LOCAL_DICT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return {}
    if not isinstance(data, dict):
        return {}
    out = {}
    for seg, mapping in data.items():
        if seg.startswith("_") or not isinstance(mapping, dict):
            continue
        pairs = {k: v for k, v in mapping.items() if not k.startswith("_") and k and isinstance(v, str) and v.strip()}
        if pairs:
            out[seg] = pairs
    return out


def _load_local_dict_raw() -> dict:
    """原样读 本地扩展文件（保留 _说明 之类的注释键），用于回写。"""
    if not os.path.exists(LOCAL_DICT_FILE):
        return {}
    try:
        with open(LOCAL_DICT_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _merged_lib() -> dict:
    """内置 LIB + 用户词典，按段合并并按英文去重（同 t 只留先出现的）。"""
    merged = {k: [dict(x) for x in v] for k, v in LIB.items()}
    for seg, mapping in _load_zh2en().items():
        if seg not in merged or not isinstance(mapping, dict):
            continue
        seen = {x["t"] for x in merged[seg]}
        for zh, t in mapping.items():
            if not zh or not t or t in seen:
                continue
            merged[seg].append({"t": t, "zh": zh})
            seen.add(t)
    # 本地 本地扩展词典（启用时）并进同一批 chips，但打上 extra 标记，前端描边区分
    for _seg in LOCAL_DICT_SEGS:
        merged.setdefault(_seg, [])
    for seg, mapping in _load_local_dict().items():
        if seg not in merged:
            continue
        seen = {x["t"] for x in merged[seg]}
        for zh, t in mapping.items():
            if not zh or not t or t in seen:
                continue
            merged[seg].append({"t": t, "zh": zh, "extra": True})
            seen.add(t)

    _detail_tags = {it["t"] for grp in ACTION_DETAIL.values() for it in grp}
    if "action" in merged:
        merged["action"] = [x for x in merged["action"] if x.get("t") not in _detail_tags]
    return merged


def builder_payload() -> dict:
    """一次性把生成器需要的所有数据交给前端。"""
    chars = _load_chars()
    char_list = [
        {
            "key": key,
            "shape": card.get("shape", ""),
            "outfit": card.get("outfit", ""),
        }
        for key, card in chars.items()
    ]
    return {
        "quality": QUALITY,
        "negative": NEGATIVE_DEFAULT,
        "negative_notes": [{"term": t, "zh": z} for t, z in NEGATIVE_NOTES],
        "lib": _merged_lib(),
        "action_detail": ACTION_DETAIL,
        "chars": char_list,
        "chars_source": ("builtin" if char_list else ""),
        "dict_size": sum(len(v) for v in _load_zh2en().values()),
        "extra": {
            "enabled": local_dict_enabled(),
            "loaded": sum(len(v) for v in _load_local_dict().values()),
            "file_exists": os.path.exists(LOCAL_DICT_FILE),
        },
    }


def wordgen(text: str, seg_hint: str = "") -> dict:
    """中文 -> 英文词条。整词优先，其次最长匹配切分，按段归组。

    返回：
      {ok, input, groups:[{seg,t,matched:[{zh,t}]}], unknown, source, seg_hint}
    """
    text = (text or "").strip()
    result = {"ok": False, "input": text, "groups": [], "unknown": "", "source": "none"}
    if not text:
        result["error"] = "输入是空的"
        return result

    dic = _load_zh2en()
    extra_dic = _load_local_dict()
    if extra_dic:
        for seg, mapping in extra_dic.items():
            dic.setdefault(seg, {})
            for zh, t in mapping.items():
                dic[seg].setdefault(zh, t)
    if seg_hint and seg_hint in dic:
        pass  # 只影响排序，不限制匹配范围

    # 1) 整词命中
    for seg, mapping in dic.items():
        if text in mapping:
            result["groups"] = [{
                "seg": seg,
                "t": mapping[text],
                "matched": [{"zh": text, "t": mapping[text]}],
            }]
            result["ok"] = True
            result["source"] = "dict"
            return result

    # 2) 最长匹配切分
    hits = []          # [(zh, seg, t)]
    unknown = []
    i = 0
    n = len(text)
    while i < n:
        matched = False
        for L in range(min(8, n - i), 0, -1):
            piece = text[i:i + L]
            for seg, mapping in dic.items():
                if piece in mapping:
                    hits.append((piece, seg, mapping[piece]))
                    i += L
                    matched = True
                    break
            if matched:
                break
        if not matched:
            unknown.append(text[i])
            i += 1

    if hits:
        buckets = {}
        order = ["quality", "outfit", "scene", "lighting"]
        for zh, seg, t in hits:
            buckets.setdefault(seg, {"seg": seg, "t": "", "matched": []})
            buckets[seg]["matched"].append({"zh": zh, "t": t})
        groups = []
        for seg in order:
            if seg in buckets:
                b = buckets[seg]
                b["t"] = ", ".join(m["t"] for m in b["matched"])
                groups.append(b)
        for seg, b in buckets.items():
            if seg not in order:
                b["t"] = ", ".join(m["t"] for m in b["matched"])
                groups.append(b)
        result["groups"] = groups
        result["ok"] = True
        result["source"] = "split"
        result["unknown"] = "".join(unknown)
    else:
        result["unknown"] = text
        result["error"] = "词典里没找到，结果可以手动编辑后再存"
    return result


def save_word(zh: str, t: str, seg: str, extra: bool = False) -> dict:
    """把一条中文→英文写进词典（英文重复的跳过，中文已存在的覆盖）。

    extra=True 时写进本地专用文件 zh2en_local.json（不进 git）；
    该词典没启用时拒绝写入，避免主人以为存进去了其实没生效。
    """
    zh = (zh or "").strip()
    t = (t or "").strip().strip(",")
    seg = (seg or "").strip()
    if not zh or not t:
        return {"ok": False, "error": "中文和英文都不能空"}
    if seg not in LOCAL_DICT_SEGS:
        return {"ok": False, "error": "段不对，只能是 quality/outfit/action/scene/lighting"}

    if extra:
        if not local_dict_enabled():
            return {"ok": False, "error": "本地 本地扩展词典没启用（先建 projects/local_dict.on 或设 COMFY_LOCAL_DICT=1 再重启）"}
        target = LOCAL_DICT_FILE
        dic = _load_local_dict_raw()
    else:
        target = ZH2EN
        dic = _load_zh2en()

    dic.setdefault("quality", {})
    dic.setdefault("quality", {})
    dic.setdefault("outfit", {})
    dic.setdefault("action", {})
    dic.setdefault("scene", {})
    dic.setdefault("lighting", {})
    dic.setdefault(seg, {})

    # 去重：同一段里英文完全相同的，别重复存
    for z2, t2 in dic[seg].items():
        if t2 == t and z2 != zh:
            return {"ok": False, "skipped": True, "error": f"这一段里已经有同样英文的词条「{z2}」"}

    old = dic[seg].get(zh)
    dic[seg][zh] = t
    try:
        with open(target, "w", encoding="utf-8") as f:
            json.dump(dic, f, ensure_ascii=False, indent=2)
    except Exception as e:
        return {"ok": False, "error": f"写词典失败：{e}"}
    return {
        "ok": True, "zh": zh, "t": t, "seg": seg, "replaced": old,
        "extra": bool(extra),
        "total": sum(len(v) for k, v in dic.items() if not k.startswith("_")),
    }


def compose(sections: dict) -> str:
    """后端侧的拼装（与前端逻辑一致），用于校验与「直接可用」。"""
    order = ["quality", "character", "outfit", "action", "scene", "lighting"]
    parts = [(sections.get(k) or "").strip(" ,") for k in order]
    return ", ".join(p for p in parts if p)
