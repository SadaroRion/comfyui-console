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

# ---- 三本词典 ----
# 1) 普通词典 projects/zh2en.json          → 进 git，人人可用
# 2) 擦边词典 projects/zh2en_risque.json   → 本地文件（.gitignore 排除），显示为粉色词条
# 3) 深层词典 projects/zh2en_deep.json    → 本地文件（.gitignore 排除），只用于「中文转英文」查词
#
# 档位由高到低：deep > risque > normal。用下面两种方式切换：
#   环境变量 COMFY_LEXICON=risque
#   文件     projects/lexicon_level.txt（内容写 normal / risque / deep）
_HERE = os.path.dirname(os.path.abspath(__file__))
LOCAL_DICT_FILE = os.path.join(_HERE, "zh2en_local.json")   # 旧文件名，兼容用
LOCAL_DICT_SWITCH = os.path.join(_HERE, "local_dict.on")
RISQUE_FILE = os.path.join(_HERE, "zh2en_risque.json")
RISQUE_SWITCH = os.path.join(_HERE, "risque.on")
DEEP_FILE = os.path.join(_HERE, "zh2en_deep.json")
DEEP_SWITCH = os.path.join(_HERE, "deep.on")
LEVEL_FILE = os.path.join(_HERE, "lexicon_level.txt")
LEVELS = ("normal", "risque", "deep")
LOCAL_DICT_SEGS = ("quality", "outfit", "action", "scene", "lighting")

# 词典里出现的其它段名 → 界面上真正能填的段
# attr（属性兜底段）没有单独的格子，并入动作 · 姿势
_SEG_ALIAS = {"attr": "action", "relation": "action", "character": "action", "count": "action"}


def _norm_seg(seg: str) -> str:
    """把词典段名翻译成界面段名；认不出就退回 action。"""
    s = (seg or "").strip()
    s = _SEG_ALIAS.get(s, s)
    return s if s in LOCAL_DICT_SEGS else "action"

# ---- 风险拦截规则（出图前检查提示词）----
# 规则文件：projects/risk_rules.json  → 改完不用重启，下次出图即生效
RISK_RULES = os.path.join(_HERE, "risk_rules.json")


def lexicon_level() -> str:
    """当前词典档位：normal / risque / deep。

    优先级：环境变量 COMFY_LEXICON > lexicon_level.txt > 开关文件 > normal。
    任何异常都退回 normal，绝不让启动挂掉。
    """
    env = (os.environ.get("COMFY_LEXICON") or "").strip().lower()
    if env in LEVELS:
        return env
    try:
        if os.path.exists(LEVEL_FILE):
            with open(LEVEL_FILE, "r", encoding="utf-8") as f:
                v = (f.read() or "").strip().lower()
            if v in LEVELS:
                return v
    except Exception:
        pass
    # 兼容旧开关：local_dict.on 与 risque.on 都算「擦边」，deep.on 算满级
    if os.path.exists(DEEP_SWITCH):
        return "deep"
    if os.path.exists(RISQUE_SWITCH) or os.path.exists(LOCAL_DICT_SWITCH):
        return "risque"
    return "normal"


def local_dict_enabled() -> bool:
    """兼容旧接口：是否加载了本地扩展（擦边及以上）。"""
    return lexicon_level() in ("risque", "deep")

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
    "count": [
        {"t": "1girl, solo", "zh": "单人"},
        {"t": "2girls, multiple girls, two people", "zh": "双人"},
        {"t": "3girls, multiple girls", "zh": "三人"},
        {"t": "multiple girls, group, crowd", "zh": "群像"},
        {"t": "1boy, 1girl, couple", "zh": "男女两人"},
    ],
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


def _read_lexicon(path: str) -> dict:
    """通用：读一本 {段:{中文:英文}} 词典，跳过 _ 开头的注释键，坏文件返回空。"""
    if not os.path.exists(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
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


def _load_risque() -> dict:
    """擦边词典（档位 >= risque 才读）。"""
    if lexicon_level() not in ("risque", "deep"):
        return {}
    return _read_lexicon(RISQUE_FILE)


def _load_deep() -> dict:
    """深层词典（档位 == deep 才读）。只用于中文转英文，不进 chip。"""
    if lexicon_level() != "deep":
        return {}
    return _read_lexicon(DEEP_FILE)


def _count(dic: dict) -> int:
    return sum(len(v) for v in dic.values() if isinstance(v, dict))


# ============ 段内分组：让人先选方向，再看具体标签 ============
GROUP_RULES = {
    "outfit": [
        ("泳装", r"swim|bikini|towel"),
        ("制服", r"uniform|maid|nurse|sailor|school|nun|police|serafuku|crop top"),
        ("古风", r"kimono|yukata|hanfu|cheongsam|qipao|hanfu|furisode"),
        ("日常", r"winter|pajama|nightgown|hoodie|casual|shirt|sweater|coat|blouse|dress"),
        ("运动", r"sport|jersey|track|hoodie|sneaker"),
        ("礼服", r"dress|gown|suit|tuxedo|blazer"),
    ],
    "action": [
        ("手势", r"heart|sign|thumb|point|hand|peace|wave|arm|fingers"),
        ("表情", r"smile|blush|tear|tongue|lip|wink|laugh|shy|pout"),
        ("互动", r"two|kiss|hold|embrace|hug|carry|couple"),
        ("镜头", r"full body|upper body|close-up|portrait|cowboy|three-quarter|from above|from below|from behind|from side|front view|looking back|looking up|looking down|low angle|high angle|bird's eye|wide shot|medium shot|eye level|silhouette|^pov$"),
        ("姿势", r"sit|stand|ly(ing)?|lay|reclin|kneel|walk|jump|run|crouch|趴|坐|跪|站|躺"),
    ],
    "scene": [
        ("室内", r"room|bed|cafe|bath|kitchen|library|school|classroom|office|bar|shop"),
        ("室外", r"street|park|beach|forest|field|mountain|roof|garden|alley"),
        ("天气", r"snow|rain|cherry|sunset|night|cloud|fog|petal|blossom"),
        ("奇幻", r"castle|temple|ruin|cave|sky|cloud sea|star"),
    ],
    "lighting": [
        ("时段", r"morning|night|dusk|dawn|sunset|midday|twilight|golden hour"),
        ("色温", r"warm|cool|amber|golden|blue|pink|orange|purple"),
        ("特殊", r"neon|backlight|rim|bokeh|glow|shadow|light ray|softbox|volumetric"),
    ],
    "character": [
        ("西幻", r"saint|nun|knight|princess|witch|elf|dragon|angel"),
        ("现代", r"student|office|barista|idol|nurse|photographer|painter|singer"),
        ("东方", r"miko|kimono|katana|qipao|hanfu|taoist|chinese"),
        ("科幻", r"pilot|android|cyberpunk|spacesuit|holographic|mecha"),
        ("发型", r"hair|bangs|ponytail|twintails|braid|bun|bob|ahoge|cut"),
    ],
        "relation": [
        ("接触", r"hug|carry|hold|hand|waist|arm|neck|kiss|lean|touch"),
        ("对视", r"looking at|facing|gaze|eye contact"),
        ("站位", r"back to back|behind|side by side|shield|next to"),
    ],
    "quality": [
        ("画质", r"masterpiece|best|score|high|detail|ultra|8k|sharp"),
        ("风格", r"style|anime|realistic|paint|3d|sketch|watercolor|photo"),
    ],
}


# 扩展词库（SFW）：从 library_extra.py 读，按段追加并按英文去重
def _merge_extra():
    try:
        from library_extra import EXTRA  # 同目录
    except Exception:
        return
    for seg, items in (EXTRA or {}).items():
        LIB.setdefault(seg, [])
        seen = {x["t"] for x in LIB[seg]}
        for it in items:
            t = (it or {}).get("t")
            if not t or t in seen:
                continue
            LIB[seg].append(dict(it))
            seen.add(t)


_merge_extra()


def group_of(seg: str, tag: str, zh: str = "", extra: bool = False) -> str:
    """按英文 tag（兼顾中文名）判断它属于哪一组；判不出来就进「其它」。"""
    low = (tag or "").lower()
    zhx = zh or ""
    for name, pat in GROUP_RULES.get(seg, []):
        if re.search(pat, low):
            return name
    # 中文兜底
    if seg == "outfit":
        if any(w in zhx for w in ("泳", "浴")): return "泳装"
        if any(w in zhx for w in ("制服", "校", "女仆", "护士")): return "制服"
        if any(w in zhx for w in ("和服", "汉服", "旗袍", "浴衣")): return "古风"
        if any(w in zhx for w in ("运动", "卫衣")): return "运动"
    if extra:
        return "私密"
    return "其它"


def _with_group(seg: str, items: list) -> list:
    for it in items:
        if "g" not in it:
            it["g"] = group_of(seg, it.get("t", ""), it.get("zh", ""), bool(it.get("extra")))
    return items


def _merged_lib() -> dict:
    """内置 LIB + 用户词典，按段合并并按英文去重（同 t 只留先出现的）。"""
    merged = {k: [dict(x) for x in v] for k, v in LIB.items()}
    for seg, mapping in _load_zh2en().items():
        if seg not in merged or not isinstance(mapping, dict):
            continue
        seen = {x["t"] for x in merged[seg]}
        seen_zh = {(x.get("zh") or "") for x in merged[seg]}
        for zh, t in mapping.items():
            if not zh or not t or t in seen or zh in seen_zh:
                continue
            merged[seg].append({"t": t, "zh": zh})
            seen.add(t)
            seen_zh.add(zh)
    # 擦边词典（档位 >= risque）并进 chips，打 extra 标记，前端用粉色描边区分。
    # 深层词典故意不并进 chips：条目太多（上千条），只留给「中文转英文」查词用。
    for _seg in LOCAL_DICT_SEGS:
        merged.setdefault(_seg, [])
    for seg, mapping in _load_risque().items():
        if seg not in merged:
            continue
        seen = {x["t"] for x in merged[seg]}
        seen_zh = {(x.get("zh") or "") for x in merged[seg]}
        for zh, t in mapping.items():
            if not zh or not t or t in seen or zh in seen_zh:
                continue
            merged[seg].append({"t": t, "zh": zh, "extra": True})
            seen.add(t)
            seen_zh.add(zh)

    _detail_tags = {it["t"] for grp in ACTION_DETAIL.values() for it in grp}
    if "action" in merged:
        merged["action"] = [x for x in merged["action"] if x.get("t") not in _detail_tags]
    for _seg, _items in merged.items():
        _with_group(_seg, _items)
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
            "level": lexicon_level(),
            "normal": sum(len(v) for v in _load_zh2en().values()),
            "risque": {
                "file_exists": os.path.exists(RISQUE_FILE),
                "loaded": _count(_load_risque()),
            },
            "deep": {
                "file_exists": os.path.exists(DEEP_FILE),
                "loaded": _count(_load_deep()),
            },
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
    # 内置词库（LIB）与精细调节（ACTION_DETAIL）也参与搜索，
    # 否则「女仆装 / 比心 / 回眸 / 撑伞」这些界面里现成的词反而搜不到
    for _seg, _items in LIB.items():
        dic.setdefault(_seg, {})
        for _it in _items:
            dic[_seg].setdefault(_it["zh"], _it["t"])
    for _gname, _items in ACTION_DETAIL.items():
        dic.setdefault("action", {})
        for _it in _items:
            dic["action"].setdefault(_it["zh"], _it["t"])
    # 三层按档位叠加：普通词典 + 擦边词典 + 深层词典。
    # 深层词典的中文是机翻、粒度粗，只让它走「精确命中」（整词相等），
    # 不参与「包含匹配」——否则「猫在沙发上睡觉」会被拆进「睡奸」这类词条。
    _deep = _load_deep()
    _exact_only = set()
    for _mapping in _deep.values():
        _exact_only.update(_mapping.keys())
    for layer in (_load_risque(), _deep):
        for seg, mapping in layer.items():
            dic.setdefault(seg, {})
            for zh, t in mapping.items():
                dic[seg].setdefault(zh, t)
    if seg_hint and seg_hint in dic:
        pass  # 只影响排序，不限制匹配范围

    # 1) 整词命中
    for seg, mapping in dic.items():
        if text in mapping:
            result["groups"] = [{
                "seg": _norm_seg(seg),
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
        # 精确匹配不上的，再试「片段是某个词条的子串」：
        # 例如输入「雪夜」能命中词条「雪夜街道」，输入「蓝发」能命中「蓝色头发」
        if not matched and n - i >= 2:
            best = None          # (片段长度, seg, t, 完整键名)
            for L in range(min(8, n - i), 1, -1):
                piece = text[i:i + L]
                for seg, mapping in dic.items():
                    for key, val in mapping.items():
                        # 深层词典的词条只在精确命中时生效，这里跳过
                        if key in _exact_only:
                            continue
                        # 只要输入片段是词条的一部分就算命中（雪夜 → 雪夜街道、女仆 → 女仆装（原装））
                        if piece in key and (best is None or len(key) < best[3]):
                            best = (L, seg, val, len(key), key)
                if best:
                    break        # 最长的那一段优先
            if best:
                hits.append((best[4], best[1], best[2]))
                i += best[0]
                matched = True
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
                b["seg"] = _norm_seg(b.get("seg"))
                groups.append(b)
        for seg, b in buckets.items():
            if seg not in order:
                b["t"] = ", ".join(m["t"] for m in b["matched"])
                b["seg"] = _norm_seg(b.get("seg"))
                groups.append(b)
        # 词典没覆盖的部分，交给本地翻译兜底
        unk_text = "".join(unknown).strip()
        if unk_text:
            tr = _translate_item(unk_text)
            if tr:
                groups.append(tr)
        result["groups"] = groups
        result["ok"] = True
        result["source"] = "split"
        result["unknown"] = "" if any(g.get("source") == "translate" for g in groups) else unk_text
    else:
        tr = _translate_item(text)
        if tr:
            result["groups"] = [tr]
            result["ok"] = True
            result["source"] = "translate"
            result["unknown"] = ""
        else:
            result["unknown"] = text
            result["error"] = "词典里没找到，翻译兜底也没成功，可以手动编辑后再存"
    return result


_EMPTY_WORDS = set("在的了我你他她它们和与及或把被是在也都很就着过着了吧呢啊呀嘛")


def _translate_item(zh_text: str) -> dict:
    """把一个中文片段翻译成英文 tag 组；失败返回空 dict。"""
    zh_text = (zh_text or "").strip(" ，。,.!！？?、")
    # 只剩虚词的残渣别送翻译：单个「在」会被机翻成 yes 这种完全跑偏的东西
    if len(zh_text) <= 3 and all(c in _EMPTY_WORDS for c in zh_text):
        return {}
    raw = translate_zh_en(zh_text)
    if not raw:
        return {}
    tags = [en_lookup(x) or x for x in clean_english(raw)]
    if not tags:
        return {}
    return {"seg": "action", "t": ", ".join(tags), "matched": [],
            "source": "translate", "zh": zh_text, "en": raw}


def save_word(zh: str, t: str, seg: str, extra: bool = False, target_book: str = "") -> dict:
    """把一条中文→英文写进词典（英文重复的跳过，中文已存在的覆盖）。

    target_book：normal（默认）/ risque / deep，决定存进哪一本。
    extra=True 是老接口，等价于 target_book="risque"。
    """
    zh = (zh or "").strip()
    t = (t or "").strip().strip(",")
    seg = _norm_seg(seg)
    if not zh or not t:
        return {"ok": False, "error": "中文和英文都不能空"}


    book = (target_book or "").strip().lower()
    if not book:
        book = "risque" if extra else "normal"
    if book not in ("normal", "risque", "deep"):
        return {"ok": False, "error": "target_book 只能是 normal / risque / deep"}

    lv = lexicon_level()
    if book == "risque" and lv not in ("risque", "deep"):
        return {"ok": False, "error": "擦边词典没启用（先建 projects/risque.on，或把 projects/lexicon_level.txt 写成 risque）"}
    if book == "deep" and lv != "deep":
        return {"ok": False, "error": "深层词典没启用（先建 projects/deep.on，或把 projects/lexicon_level.txt 写成 deep）"}

    if book == "risque":
        target = RISQUE_FILE
        dic = _read_lexicon(RISQUE_FILE)
    elif book == "deep":
        target = DEEP_FILE
        dic = _read_lexicon(DEEP_FILE)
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
        "book": book, "extra": book != "normal",
        "total": sum(len(v) for k, v in dic.items() if not k.startswith("_")),
    }


def _clean(v: str) -> str:
    return (v or "").strip(" ,")


def _strip_solo(v: str) -> str:
    """多人时只去掉 solo，保留 1girl / 1boy 作为「这一组属于谁」的锚点。"""
    tags = [x.strip() for x in v.split(",")]
    return ", ".join(x for x in tags if x and x != "solo")


def compose(sections: dict) -> str:
    """按「角色 A → 关系 → 角色 B → 场景」分组拼装（与前端 composePrompt 一致）。

    单人：quality → count → character → outfit → action → scene → lighting
    多人：quality → count → [A: character + outfit + action] → relation
          → [B: character2 + outfit2 + action2] → scene → lighting

    多人的判据：count 段里出现 2girls / 3girls / multiple / group / couple / 1boy，
    或 character2 / relation / outfit2 / action2 里填了东西。
    """
    count = _clean(sections.get("count"))
    has_b = any(_clean(sections.get(k)) for k in ("character2", "outfit2", "action2", "relation"))
    multi = has_b or any(w in count for w in
                         ("2girls", "3girls", "multiple", "group", "couple", "1boy"))

    parts = []
    for k in ("quality", "count"):
        v = _clean(sections.get(k))
        if v:
            parts.append(v)

    if not multi:
        for k in ("character", "outfit", "action"):
            v = _clean(sections.get(k))
            if v:
                parts.append(v)
        for k in ("scene", "lighting"):
            v = _clean(sections.get(k))
            if v:
                parts.append(v)
        return ", ".join(parts)

    # ---- 多人：分角色 ----
    a = []
    v = _clean(sections.get("character"))
    if v:
        a.append(_strip_solo(v))
    for k in ("outfit", "action"):
        v = _clean(sections.get(k))
        if v:
            a.append(v)
    if a:
        parts.append(", ".join(a))

    v = _clean(sections.get("relation"))
    if v:
        parts.append(v)

    b = []
    v = _clean(sections.get("character2"))
    if v:
        b.append(_strip_solo(v))
    for k in ("outfit2", "action2"):
        v = _clean(sections.get(k))
        if v:
            b.append(v)
    if b:
        parts.append(", ".join(b))

    for k in ("scene", "lighting"):
        v = _clean(sections.get(k))
        if v:
            parts.append(v)
    return ", ".join(parts)


# ==================== 翻译兜底（Argos Translate，离线） ====================
# 词库没覆盖到的中文片段，交给本地翻译模型，再把译文清理成 tag。
# 完全离线，不需要联网、不需要 key。

_ARGOS = {"ready": None, "tr": None}

# 译文中要丢掉的虚词（SD 提示词不认这些）
_DROP_WORDS = {
    "the", "a", "an", "in", "on", "under", "with", "of", "to", "at", "by", "for",
    "from", "into", "onto", "over", "through", "and", "or", "but", "while", "as",
    "his", "her", "their", "your", "my", "our", "its", "this", "that", "these", "those",
    "is", "are", "was", "were", "be", "being", "been", "has", "have", "had",
    "she", "he", "they", "we", "you", "it", "i", "them", "us",
    "very", "quite", "just", "also", "then", "there", "here", "some", "any",
}

# 译文里常见的「人话动词」，转成 tag 时去掉或替换
_VERB_HINTS = ("wearing", "holding", "put", "sitting", "standing", "looking",
               "walking", "smiling", "carrying", "leaning", "facing", "taking")


def _argos():
    """懒加载 Argos 中英翻译器；没装或没模型就返回 None（不抛错）。"""
    if _ARGOS["ready"] is not None:
        return _ARGOS["tr"]
    try:
        from argostranslate import translate as _at
        trans = [t for t in _at.get_installed_languages()]
        zh = next((x for x in trans if x.code == "zh"), None)
        en = next((x for x in trans if x.code == "en"), None)
        if not zh or not en:
            _ARGOS["ready"] = False
            return None
        _ARGOS["tr"] = zh.get_translation(en)
        _ARGOS["ready"] = True
        return _ARGOS["tr"]
    except Exception:
        _ARGOS["ready"] = False
        return None


def translate_zh_en(text: str) -> str:
    """中文→英文；失败返回空字符串。"""
    tr = _argos()
    if not tr or not (text or "").strip():
        return ""
    try:
        return (tr.translate(text.strip()) or "").strip()
    except Exception:
        return ""


def clean_english(sentence: str) -> list:
    """把译文切成 tag 列表：按标点 / 连词 / 介词切分，去掉虚词与代词。"""
    import re as _re
    if not sentence:
        return []
    s = sentence.replace("，", ",").replace("。", ".").replace("、", ",")
    # 介词与连词都当断句点（In a white dress under a tree → white dress / tree）
    seps = r"[.;,\n]+|\b(?:and|with|under|in|on|at|by|from|of|to|into|onto|over|through|while|as|near|beside|behind|inside)\b"
    chunks = _re.split(seps, s, flags=_re.IGNORECASE)
    out = []
    seen = set()
    for ch in chunks:
        words = [w for w in _re.split(r"\s+", ch.strip()) if w]
        kept = []
        for w in words:
            wl = w.lower().strip("()[]\"'.,")
            if not wl or wl in _DROP_WORDS:
                continue
            if wl in _VERB_HINTS and not kept:
                continue
            kept.append(wl)
        if not kept:
            continue
        phrase = " ".join(kept).strip(" .,")
        if len(phrase) >= 3 and phrase not in seen:
            seen.add(phrase)
            out.append(phrase)
    return out


def en_lookup(fragment: str) -> str:
    """英文片段反查词库：命中就返回词库里最匹配的**单个** tag，否则返回空串。"""
    if not fragment:
        return ""
    dic = _merged_lib()
    frag = fragment.lower().strip()
    words = [w for w in frag.split() if len(w) >= 3]
    if not words:
        return ""
    best = ""
    best_score = 0.0
    for seg, items in dic.items():
        for it in items:
            raw = it.get("t") or ""
            if not raw:
                continue
            # 词条的 t 可能是一组 tag，拆开逐个比
            for cand in [x.strip() for x in raw.split(",") if x.strip()]:
                cl = cand.lower()
                if cl == frag:
                    return cand
                if len(words) < 2:
                    continue          # 单个词只认精确匹配，避免 glowing → glowing signs
                hit = sum(1 for w in words if w in cl)
                score = hit / max(1, len(words))
                if score >= 0.75 and score > best_score:
                    best_score = score
                    best = cand
    return best
