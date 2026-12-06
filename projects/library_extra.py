"""扩展词库（SFW 部分）。

这里只放「通用、安全」的提示词条目，按段归好组。
分级（擦边 / 深层）的条目**不写在这里**——那些从主人自己的
`zh2en_risque.json` / `zh2en_deep.json` 读，由 promptkit 自动合并。

分组名（g）必须和 promptkit.GROUP_RULES 里的组名对得上，
否则会落到「其它」组里。
"""

EXTRA = {
    # ---------------- 角色 / 身份 ----------------
    "character": [
        # 西幻
        {"t": "saint, holy aura, white robe, cross pendant", "zh": "圣女", "g": "西幻"},
        {"t": "nun, nun's habit, rosary, veil", "zh": "修女", "g": "西幻"},
        {"t": "knight, armor, cape, gauntlets", "zh": "骑士", "g": "西幻"},
        {"t": "princess, tiara, ball gown, elegant", "zh": "公主", "g": "西幻"},
        {"t": "witch, witch hat, staff, cloak", "zh": "女巫", "g": "西幻"},
        {"t": "elf, pointy ears, forest, sleeveless dress", "zh": "精灵", "g": "西幻"},
        {"t": "dragon girl, horns, tail, scales", "zh": "龙娘", "g": "西幻"},
        {"t": "angel, feathered wings, halo, white dress", "zh": "天使", "g": "西幻"},

        # 现代
        {"t": "student, school uniform, backpack, badge", "zh": "学生", "g": "现代"},
        {"t": "office lady, blazer, pencil skirt, pantyhose", "zh": "OL 职场", "g": "现代"},
        {"t": "barista, apron, cafe interior, holding cup", "zh": "咖啡店员", "g": "现代"},
        {"t": "idol, stage lighting, microphone, sparkle", "zh": "偶像", "g": "现代"},
        {"t": "nurse, nurse cap, white uniform, stethoscope", "zh": "护士", "g": "现代"},
        {"t": "photographer, camera, neck strap, casual", "zh": "摄影师", "g": "现代"},
        {"t": "painter, beret, paintbrush, canvas, apron", "zh": "画家", "g": "现代"},
        {"t": "singer, microphone, headphones, casual", "zh": "歌手", "g": "现代"},

        # 东方
        {"t": "miko, japanese shrine, hakama, gohei", "zh": "巫女", "g": "东方"},
        {"t": "kimono, obi, geta, japanese clothes, hair ornament", "zh": "和服少女", "g": "东方"},
        {"t": "katana, japanese sword, hakama, kimono, sword sheath", "zh": "剑客", "g": "东方"},
        {"t": "qipao, china dress, hair ornament, side slit", "zh": "旗袍少女", "g": "东方"},
        {"t": "scholar, hanfu, holding book, calligraphy brush", "zh": "书生", "g": "东方"},
        {"t": "taoist, robe, talisman, long hair, chinese clothes", "zh": "道士", "g": "东方"},

        # 科幻
        {"t": "pilot suit, mecha, cockpit, helmet, cables", "zh": "机甲驾驶员", "g": "科幻"},
        {"t": "android, mechanical joints, glowing eyes, circuitry", "zh": "仿生人", "g": "科幻"},
        {"t": "cyberpunk, techwear, neon visor, hologram", "zh": "赛博美人", "g": "科幻"},
        {"t": "spacesuit, space helmet, astronaut, stars", "zh": "太空员", "g": "科幻"},
        {"t": "holographic, data stream, futuristic, glowing particles", "zh": "AI 少女", "g": "科幻"},

        # 日常
        {"t": "casual clothes, cardigan, friendly smile, small smile", "zh": "邻家少女", "g": "日常"},
        {"t": "traveler, backpack, cloak, boots, scarf", "zh": "旅人", "g": "日常"},
        {"t": "florist, apron, holding flowers, bouquet", "zh": "花店女孩", "g": "日常"},

        # 发型
        {"t": "long straight hair", "zh": "长直发", "g": "发型"},
        {"t": "long wavy hair", "zh": "长卷发", "g": "发型"},
        {"t": "short hair", "zh": "短发", "g": "发型"},
        {"t": "very short hair", "zh": "超短发", "g": "发型"},
        {"t": "twintails", "zh": "双马尾", "g": "发型"},
        {"t": "ponytail", "zh": "单马尾", "g": "发型"},
        {"t": "side ponytail", "zh": "侧马尾", "g": "发型"},
        {"t": "low ponytail", "zh": "低马尾", "g": "发型"},
        {"t": "high ponytail", "zh": "高马尾", "g": "发型"},
        {"t": "double bun, hair bun", "zh": "双丸子头", "g": "发型"},
        {"t": "bob cut", "zh": "波波头", "g": "发型"},
        {"t": "blunt bangs", "zh": "齐刘海", "g": "发型"},
        {"t": "see-through bangs", "zh": "空气刘海", "g": "发型"},
        {"t": "parted bangs, middle part", "zh": "中分刘海", "g": "发型"},
        {"t": "hime cut", "zh": "公主切", "g": "发型"},
        {"t": "braid, side braid", "zh": "麻花辫", "g": "发型"},
        {"t": "twin braids", "zh": "双麻花辫", "g": "发型"},
        {"t": "drill hair", "zh": "螺旋卷", "g": "发型"},
        {"t": "ahoge", "zh": "呆毛", "g": "发型"},
        {"t": "wolf cut", "zh": "狼尾", "g": "发型"},
        {"t": "flipped hair", "zh": "外翻发尾", "g": "发型"},
        {"t": "braided hair", "zh": "编发", "g": "发型"},
        {"t": "wet hair", "zh": "湿发", "g": "发型"},
        {"t": "streaked hair", "zh": "挑染发", "g": "发型"},
        {"t": "two-tone hair", "zh": "双色发", "g": "发型"},
        {"t": "gradient hair", "zh": "渐变发色", "g": "发型"},
        {"t": "fluffy hair", "zh": "蓬松发", "g": "发型"},
    ],

    # ---------------- 动作 / 表情 / 镜头 ----------------
    "action": [
        # 表情
        {"t": "smile", "zh": "微笑", "g": "表情"},
        {"t": "laughing, open mouth", "zh": "大笑", "g": "表情"},
        {"t": "blush, embarrassed", "zh": "害羞", "g": "表情"},
        {"t": "expressionless", "zh": "面无表情", "g": "表情"},
        {"t": "surprised, wide eyes", "zh": "惊讶", "g": "表情"},
        {"t": "pout, angry", "zh": "生气", "g": "表情"},
        {"t": "sad, tearful", "zh": "难过", "g": "表情"},
        {"t": "sleepy, half-closed eyes", "zh": "困倦", "g": "表情"},
        {"t": "smug", "zh": "得意", "g": "表情"},
        {"t": "wink, one eye closed", "zh": "眨眼", "g": "表情"},
        {"t": "smirk", "zh": "坏笑", "g": "表情"},
        {"t": "gentle smile, soft eyes", "zh": "温柔", "g": "表情"},
        {"t": "serious, focused", "zh": "认真", "g": "表情"},
        {"t": "confused, tilted head", "zh": "疑惑", "g": "表情"},
        {"t": "satisfied, closed eyes", "zh": "满足", "g": "表情"},
        {"t": "cold expression", "zh": "冷淡", "g": "表情"},
        {"t": "heavy blush, red face", "zh": "脸红", "g": "表情"},
        {"t": "tears, crying", "zh": "流泪", "g": "表情"},
        {"t": "happy, closed eyes", "zh": "闭眼笑", "g": "表情"},
        {"t": "open mouth, surprised mouth", "zh": "张嘴惊讶", "g": "表情"},

        # 镜头
        {"t": "full body", "zh": "全身", "g": "镜头"},
        {"t": "upper body", "zh": "半身", "g": "镜头"},
        {"t": "close-up", "zh": "特写", "g": "镜头"},
        {"t": "portrait, headshot", "zh": "大头照", "g": "镜头"},
        {"t": "cowboy shot", "zh": "七分身", "g": "镜头"},
        {"t": "three-quarter view", "zh": "三分身", "g": "镜头"},
        {"t": "from above", "zh": "俯视", "g": "镜头"},
        {"t": "from below", "zh": "仰视", "g": "镜头"},
        {"t": "from behind", "zh": "背面", "g": "镜头"},
        {"t": "from side, profile", "zh": "侧面", "g": "镜头"},
        {"t": "front view", "zh": "正面", "g": "镜头"},
        {"t": "looking back", "zh": "回眸", "g": "镜头"},
        {"t": "looking up", "zh": "仰望", "g": "镜头"},
        {"t": "looking down", "zh": "低头", "g": "镜头"},
        {"t": "low angle", "zh": "低角度", "g": "镜头"},
        {"t": "high angle", "zh": "高角度", "g": "镜头"},
        {"t": "bird's eye view", "zh": "鸟瞰", "g": "镜头"},
        {"t": "wide shot", "zh": "远景", "g": "镜头"},
        {"t": "medium shot", "zh": "中景", "g": "镜头"},
        {"t": "POV", "zh": "主观视角", "g": "镜头"},
        {"t": "silhouette", "zh": "剪影", "g": "镜头"},
        {"t": "eye level", "zh": "平视", "g": "镜头"},
    ],

    # ---------------- 画质 / 风格 ----------------
    
    # 关系 · 接触（两人之间发生的事，写在 A 和 B 中间）
    "relation": [
        {"t": "hugging each other", "zh": "互相拥抱", "g": "接触"},
        {"t": "carrying the other person", "zh": "抱着对方", "g": "接触"},
        {"t": "one hand on the other's waist", "zh": "手放在对方腰上", "g": "接触"},
        {"t": "holding hands", "zh": "手牵手", "g": "接触"},
        {"t": "leaning on the other's shoulder", "zh": "靠在对方肩上", "g": "接触"},
        {"t": "arms around the neck", "zh": "手臂环着脖子", "g": "接触"},
        {"t": "facing each other", "zh": "面对面", "g": "对视"},
        {"t": "looking at each other", "zh": "互相对视", "g": "对视"},
        {"t": "standing back to back", "zh": "背对背站着", "g": "站位"},
        {"t": "standing behind the other person", "zh": "站在对方身后", "g": "站位"},
        {"t": "side by side", "zh": "并排站着", "g": "站位"},
        {"t": "shielding the other person", "zh": "把对方护在身后", "g": "站位"},
    ],
    "quality": [
        {"t": "cel shading, anime coloring", "zh": "赛璐璐", "g": "风格"},
        {"t": "thick painting, impasto", "zh": "厚涂", "g": "风格"},
        {"t": "watercolor (medium)", "zh": "水彩", "g": "风格"},
        {"t": "monochrome, lineart", "zh": "黑白线稿", "g": "风格"},
        {"t": "pixel art", "zh": "像素风", "g": "风格"},
        {"t": "3d render, cgi", "zh": "3D 渲染", "g": "风格"},
        {"t": "oil painting (medium)", "zh": "油画", "g": "风格"},
        {"t": "pencil sketch", "zh": "铅笔素描", "g": "风格"},
        {"t": "ukiyo-e", "zh": "浮世绘", "g": "风格"},
        {"t": "vaporwave", "zh": "蒸汽波", "g": "风格"},
        {"t": "retro, film grain", "zh": "复古胶片", "g": "风格"},
        {"t": "flat color", "zh": "扁平色块", "g": "风格"},
    ],
}
