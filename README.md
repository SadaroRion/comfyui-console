# ComfyUI 控制台

给本地 ComfyUI 套一个网页壳：**写提示词 → 调参数 → 点一下出图 / 出视频**，不用手改 workflow JSON，也不用敲命令行。

![status](https://img.shields.io/badge/python-3.10%2B-blue) ![status](https://img.shields.io/badge/ComfyUI-0.3%2B-green) ![status](https://img.shields.io/badge/license-MIT-lightgrey)

---

## 它能干什么

| 能力 | 说明 |
|---|---|
| 🖼 **文生图** | 通用模板，UNET / CLIP / VAE 分离加载或单体 Checkpoint 都支持 |
| 🖌 **图生图** | 传一张参考图 + 提示词改，`denoise` 控制改动幅度 |
| 🎬 **图生视频** | MiniMax-H3 整套视频链路，一采验证 / 二采出正式片 |
| 🆚 **A/B 对比** | 同一个 seed、同一套参数，只差一个词，连跑两张并排看 |
| 📚 **出图历史** | 缩略图墙、大图查看、删除、按标签 / seed 搜索 |
| ⚡ **批量出图** | 一次 1–8 张，自动换 seed，每张都进历史 |
| 🧩 **提示词生成器** | 五段式拼装 + 中文转英文 + 可扩展词库 |
| 💾 **参数组** | 把一套参数（含提示词、seed）存下来，一键还原 |
| 🔧 **模型可换** | 下拉直接换，自动读 ComfyUI 里所有可用模型 |

---

## 快速开始

```bash
git clone https://github.com/SadaroRion/comfyui-console.git
cd comfyui-console

# 1) 装依赖（Python 3.10+）
pip install fastapi uvicorn python-multipart

# 2) 把配置复制一份改成你自己的路径
cp config.example.json config.json

# 3) 先启动 ComfyUI（默认 8188 端口），再启动控制台
python -m uvicorn app:app --host 127.0.0.1 --port 8766
```

然后打开 <http://127.0.0.1:8766>。顶部状态灯绿 = 连上 ComfyUI 了。

> Windows 用户可以直接双击 `启动.bat`（会自动开浏览器）。

### 配置

两种方式，**环境变量优先**：

**方式一：`config.json`**（放项目根目录，不进 git）

```json
{
  "comfy_url": "http://127.0.0.1:8188",
  "comfy_input": "W:/ComfyUI_windows_portable/ComfyUI/input"
}
```

| 字段 | 作用 | 不填会怎样 |
|---|---|---|
| `comfy_url` | ComfyUI 的地址 | 默认 `http://127.0.0.1:8188` |
| `comfy_input` | ComfyUI 的 `input` 目录（图生图/视频首帧要放这里） | 默认 `项目同级/ComfyUI/input` |

**方式二：环境变量** `COMFY_URL` / `COMFY_INPUT`，写法同上。

---

## 界面

顶部四个 Tab，切过去只显示那一格要用的卡片，不再一长条往下翻：

| Tab | 里面有什么 |
|---|---|
| 🖼 **文生图** | 提示词 · 参数 · 模型 · 开始生成 / 批量出图 / 参数组 |
| 🖌 **图生图** | 提示词 · 参数 · 模型 · 参考图 + denoise + 重绘 |
| 🎬 **视频** | 参数（自动隐藏尺寸，视频尺寸由档位决定）· 首帧 + 运动提示词 + 档位 + 时长 |
| 🆚 **对比** | 提示词 · 参数 · A 词 / B 词 + 跑对比 |

右栏「结果」和「历史作品」常驻，切 Tab 不会丢。

### 参数说明

每一项下面都写了人话说明，常见含义：

| 参数 | 默认 | 说明 |
|---|---|---|
| 尺寸 | 832×1216 | 越大越慢 |
| 步数 | 12 | turbo 模型 12 步够用；8 步更快，20 步以上收益很小 |
| 引导强度 CFG | 1.0 | turbo 模型必须 ≈1.0，调高容易糊 |
| LoRA 权重 | 0.8 | 角色不够像可以提到 1.0 |
| 采样器 / 调度器 | er_sde / simple | 这个组合最稳 |
| 随机种子 | -1 | -1 每次随机；填固定值可复现同一张 |

出图后结果区会显示一行完整参数（seed / 尺寸 / 步数 / CFG / 采样器 / LoRA / 提示词），**照着填回去就能复现**。

---

## 提示词生成器

右上角「🧩 提示词生成器」打开，五段式：

| 段 | 作用 |
|---|---|
| 画质 | 固定前缀，一般不动 |
| 角色 | 外形骨架（脸 / 发型 / 眼睛 / 耳朵 / 尾巴），换角色点一下 |
| 服装 | 换装只动这一段 |
| 动作 · 姿势 | 独立一段，空着就由模型自由发挥；右侧「精细调节」可以只加「姿势 / 朝向 / 镜头 / 手部」 |
| 场景 | 地点与环境（动作已挪到上一段） |
| 光线 | 决定氛围——**换了场景一定要跟着换光线** |

五段实时拼成一条英文串，点「填入正向提示词」直接塞进去。点词条 chip 也会自动同步，不用手动点。

**中文转英文**：输入「赛博街道雨夜」「水手服配樱花公园」这类中文，自动切词、给出英文 tag 并归到对应段，可一键存入词库。

---

## 加自己的 workflow

模板放 `projects/workflows/*.json`，一个文件一个模板：

```json
{
  "meta": {
    "id": "my_workflow",
    "name": "我的出图模板",
    "kind": "image",
    "prompt_prefix": "masterpiece, best quality, ",
    "params": {
      "prompt":   { "node": "4", "path": "inputs.text" },
      "negative": { "node": "5", "path": "inputs.text" },
      "width":    { "node": "6", "path": "inputs.width" },
      "seed":     { "node": "7", "path": "inputs.seed" }
    },
    "defaults": { "width": 1024, "height": 1024, "steps": 20, "cfg": 7.0 },
    "model_slots": {
      "unet": { "node": "1", "path": "inputs.unet_name", "label": "主模型", "kind": "unet" }
    }
  },
  "workflow": { "1": { "class_type": "UNETLoader", "inputs": {} } }
}
```

- `params`：每一项写「节点 id + 从该节点算起的点路径」，后端照着塞值
- `model_slots`：声明这个模板允许换哪些模型，界面上就会出现下拉框（`kind` 决定列哪类模型）
- 视频模板额外支持 `kind: "video"`、`modes`（多档位，每档带一组 `set` 覆盖项）、`seconds`、`first_frame`

怎么拿到 workflow JSON：ComfyUI 里开「开发者模式」→ **导出 API 格式**。

---

## 出图归档

`outputs/` 下，文件名自带全部关键参数：

```
20261205_155709_anima_my_tag_seed20261205_832x1216_s12.png
   时间戳     模板   标签      种子        尺寸    步数
```

---

## 文件安全：不会碰你的模型

| 事项 | 本控制台怎么做 |
|---|---|
| 读模型 | 只调 ComfyUI 的 `/object_info`，拿模型**名字字符串**，一个字节都不读 |
| 用模型 | workflow 里写文件名，让 ComfyUI 自己加载 |
| 复制模型 / 建硬链接 | **从来不做**，代码里没有 `os.link` / `shutil.copy` |

真正会落盘的只有两处，都是普通写入：

1. 出图/出视频从 ComfyUI `output` 读回来，存进 `outputs/`
2. 上传参考图或视频首帧，写进 ComfyUI `input/`

两处写之前都会过空间守卫：**目标盘剩余空间不到本次体积的 2 倍就直接拒绝（HTTP 507）**，不会写到一半把盘撑爆。

界面「🔧 模型」卡片底部会实时显示两边路径和剩余空间，跨盘时会明确提示「上传是真实复制，不是硬链接」。

---

## 常见问题

| 现象 | 原因 / 处理 |
|---|---|
| 顶部红条「连不上 ComfyUI」 | ComfyUI 没开，或 `comfy_url` 填错、端口不是 8188 |
| 报 `Node 'ID #xxx' has no class_type` | workflow JSON 写坏了；重新导出 API 格式 |
| 出图全花 / 色块 | VAE 挂错。Anima 用 `qwen_image_vae`，别用 `ae.safetensors` |
| 下拉框里没有我的模型 | 模型没放进 ComfyUI 的 `models` 对应子目录；放好后点「刷新模型」 |
| 图生图报找不到 input 目录 | `comfy_input` 没配置，或路径写错 |
| 上传首帧后报 `ffprobe failed` | 文件名/路径里有中文等非 ASCII 字符，换成英文路径 |
| 任务「找不到了」 | ComfyUI 中途重启过，重新生成即可 |
| 出图很慢 | 显存小 + ComfyUI 里还缓存着别的模型，先卸掉多余模型 |

---

## 目录结构

```
comfyui-console/
├─ 启动.bat                 双击启动（Windows）
├─ config.example.json      配置模板（复制成 config.json）
├─ app.py                   FastAPI 入口：路由 / 参数注入 / 归档
├─ comfy.py                 ComfyUI 客户端：探活 / 提交 / 轮询 / 取图
├─ promptkit.py             提示词词库与拼装
├─ static/                  前端（index.html / style.css / app.js，无框架）
├─ workflows/               出图模板，一个 JSON 一个模板
└─ outputs/                 出图归档（不进 git）
```

## 技术栈

- 后端：FastAPI + uvicorn，ComfyUI 走 HTTP API（`/prompt` `/history` `/object_info` `/view`）
- 前端：原生 HTML / CSS / JS，无构建步骤、无框架、无 CDN 依赖
- 通信：REST + 轮询（1.5 秒一次），任务状态存在内存

## 许可

MIT


## LoRA 分类（2026-12-06）

`models\loras` 现在按子目录分类，控制台两个下拉直接按目录分组显示：

| 目录 | 放什么 |
|---|---|
| `人物\` | 角色 / 一致性 LoRA |
| `画风\` | 风格 / 质感 LoRA |
| `视频\` | MiniMax H3 加速 LoRA（视频页用，不出现在两个下拉里） |
| `待定\` | 拿不准归类的，两个下拉都会列出来 |

新增 LoRA 只要放进对应目录，点「刷新模型」就能看到；工作流里 `lora_name` 要写成 `人物\\xxx.safetensors` 这种带目录的形式。
