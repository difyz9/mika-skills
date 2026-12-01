---
name: metaso-kie-media
description: Generate images and image-to-video via local Metaso/KIE CLI.
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [image-generation, video-generation, kie, metaso, media]
    related_skills: [kie-models, short-drama-image-prompts]
---

# Metaso / KIE 媒体生成

本地 CLI：`/Users/apple/opt/guan/autodl_api`（纯标准库，无需安装）。
文生图走 KIE GPT Image 2.5；图生视频、首尾帧、参考素材走秘塔 MiniMax-H3 / Seedance。

## When to Use

用户要「生成图片 / 关键帧 / 故事板 / 分镜图」「图生视频 / 首尾帧」「用 KIE 或秘塔出图」时用本技能。

## 凭证（两个，互不通）

| 用途 | 变量 | 来源 |
|---|---|---|
| KIE 图片 | `KIE_API_KEY` | `~/.zshrc` 第 51 行 `export KIE_API_KEY=***` |
| 秘塔视频 | `METASO_API_KEY` | 项目内 `.env` |

```bash
cd /Users/apple/opt/guan/autodl_api
export KIE_API_KEY=$(sed -n 's/^export KIE_API_KEY=//p' ~/.zshrc | tr -d '"' | head -1)
set -a; . ./.env; set +a     # 取用 METASO_API_KEY
```

**不要用 `zsh -ic` 拿 key**——用户的 `.zshrc` 里有 conda init，交互式启动会抛 conda 报错并污染输出。
CLI 自己不读 `.env`，必须显式 source。永远不要把 key 打印出来或写进文件。

> **接口细节不在这里**：请求体字段、型号与分辨率对应、素材配额、单价、402 与轮询处理，见 `metaso-media`（秘塔 H3 / H3-Image）和 `kie-image`（KIE GPT Image）。本技能只管工作流与工艺：多段衔接、时间轴提示词、画风保真、脚本。

## 价格（只记实测结论）

单价表查 `metaso-media`；KIE 图片 1K=3、2K=10、4K=16 credits。**实际扣费以任务前后 `balance` 差值为准**，
目录价只作文案。Seedance 2.5 实测约 165 credits/秒（720p），是 H3 480p 的 20 倍。

## 实测约束（踩过的）

- **视频最短 4 秒**（H3 480p/768P/1080p 为 4–30s，2K 为 4–15s）。分镜里 2 秒的短镜不能单独生成，
  做法：每镜按 4 秒生成，剪辑时从片头截到目标时长；这是常规留头量，不是浪费。
- **垫首帧会“太安静”**：只给 `--first-frame` + 一句笼统描述，模型倾向把画面冻住。
  提示词必须显式写“摄像机怎么动 + 主体做什么动作”（例：`镜头从围墙外缓慢推过铁门` / `右手食指点向花圃三下`）。
- 实测一段 4s 480p 端到端约 25–40 秒出结果，9 段串行约 5 分钟。
- 视频输出带音轨，成片拼接要统一 `fps/sar/采样率` 再 concat，否则拼接处会跳。
- **Seedance 用首帧时必须 `--ratio adaptive`**：给 `--first-frame` 又写 `--ratio 16:9` 会被服务端 400 拒
  （`Seedance 首尾帧模式要求 ratio=adaptive (2013)`）。画幅由首帧图自带。

每跑完一段就 `balance` 一次，用前后差值算真实单价——目录价只作文案，实际扣费以差值为准。

## 多段拼接：5 秒一节 · 尾帧承接

默认颗粒是 **5 秒一节**。单段上限 30s 也能一段出完，但长片用 5s 更可控：错了只赔一节，不是全片。

> **铁律：多段短片一律用上一段视频的尾帧作下一段的首帧。** 不许每段重新出首帧或重出图——换了脸、光了、构图，观众一眼看出来。
> 只有一种例外：剧情明确换场（换地/换时间），且用户同意硬切。

```bash
# 1 取上一段最后一帧
ffmpeg -v error -y -sseof -0.08 -i C1.mp4 -frames:v 1 C1-尾帧.png
# 2 上传换公开 URL，当下一段的 --first-frame（Seedance 必须 --ratio adaptive）
# 3 生成
python3 -m metaso_h3 create --model seedance-2.5 --prompt "$(cat p.txt)" \
  --first-frame "$URL" --resolution 720p --duration 5 --ratio adaptive --wait --output C2.mp4
# 4 拼接时把下一段的首帧裁掉，否则接缝上多一个重复帧（24fps 一帧 = 0.042s）
ffmpeg -i C1.mp4 -i C2.mp4 -filter_complex \
 "[0:v]trim=0:5.056,setpts=PTS-STARTPTS,fps=24,setsar=1[v0];[1:v]trim=0.042:5.056,setpts=PTS-STARTPTS,fps=24,setsar=1[v1];\
  [0:a]atrim=0:5.056,asetpts=PTS-STARTPTS[a0];[1:a]atrim=0.042:5.056,asetpts=PTS-STARTPTS[a1];\
  [v0][a0][v1][a1]concat=n=2:v=1:a=1[v][a]" -map "[v]" -map "[a]" \
 -c:v libx264 -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k 连播.mp4
```

- 整套做完一步：`scripts/chain_segment.py`（取帧→上传→提交→等→下载→报余额）。
- 拼成连播用 `scripts/concat_clips.py`（自动按 fps 裁掉后段重复的 1 帧）：
  `python3 scripts/concat_clips.py --out 连播-15s.mp4 C1.mp4 C2.mp4 C3.mp4`，输出时长/尺寸/条数。
- **接缝核验用帧差，不靠眼缘**：抽接缝前后各一帧与中间一帧算平均差，接缝差应在相邻普通帧差的 2 倍以内；
  再抽 3 张目视确认构图/姿态/色调咬合。
- 已生成的片段可以被**重新解释**而不必重拍：用户中途改题材时，先看现有画面能不能换一套叙事解释
  （同一张“跪在花前”既可以是老人在赏花，也可以是少年在摘花），能对上就不重生，省一整轮预算。
- **拼好的成片是一份快照**：某一段出了 v2 之后，旧成片里还是 v1。用户点名某个成片文件要剪、要发之前，
  先确认它拼的是哪一版；改过段就重拼一遍再剪，别拿旧快照交付。切片用 `-ss 起 -t 时长`（重编码），
  剪完 `ffprobe` 核对时长小数点。

## 时间轴分段式提示词（强制写法）

视频提示词**一律**按「总述行 + 主体块 + 分段节拍 + 音频块 + 负面约束」五块写，不做“一段话讲完”。
完整骨架、范本、5 秒短剧版与常见错误见 `references/timeline-prompt-template.md`。

```text
<总述行>：15秒<风格><画质>，<视角>，<场景>，<景深/运动模糊语汇>
[核心主体设定]
主体/角色：外观、材质、锁定词
[0-2秒｜小标题写事件]
视角/机位。谁在哪做什么、什么在变、镜头怎么动。
[2-5秒｜…]
…
[音频与音效]
音乐（类型+节奏）+ 音效（逐条，与动作卡点）
[负面约束]
本片真容易犯的那几条
```

硬规则：

- **每拍带秒数与小标题**；5 秒用 3 拍（1.2–2 秒/拍），15 秒用 5 拍（2–4 秒/拍）。
- **小标题写事件不写情绪**（`[5-9秒｜斧头卡进木桩]` ✅ / `[5-9秒｜很紧张]` ❌）。
- **每拍第一句给视角或机位**（`第一人称视角。` / `低角度仰拍。` / `切至 FPV 俯冲视角。`）。
- **第一拍不许静止**：从上一段末帧起步时，开头就写已经在发生的动作，
  不写“继续…/指尖下探”这类延续句（实测会冻 1–1.5 秒）。
- **写可见结果，不写意图**：`扑身护住玫瑰` 会读成“被压在地上”；写“双臂张开挡在花前、肩背拱起”。
- **一拍只落一个变化**；第二个点子拆到下一节，用尾帧承接。
- **暴力词过量会把画风拉成暗调写实**：改用“擦过/卡进/趔趄”，并在 [负面约束] 里压住风格。

## 画风保真：一次漂移吃掉一整段预算

即使提示词第一句写了画风，模型仍会往“写实暗调”漂；**暴力与血腥词是最大诱因**
（械斗、碾碎、血、尸体这类词一出现，明亮的 Q 版就变成暗调半写实动漫，人物比例也跟着变）。

保风三件套（缺一件就会漂）：

1. **风格锁首尾各写一次**：开头定基底（`2D 日式赛璐璐 Q 版、三头身、粗黑描边、明亮柔和的平涂色块`），
   结尾再复述一遍亮度与线条要求。只写开头不管用。
2. **显式排除漂移方向**：结尾加一句否定清单——
   `不要暗调、不要写实皮肤质感、不要写实比例、不要血迹、不要黑色电影感`。
   正向要求比“不要变暗”有效得多，两者一起写。
3. **别从暗调特写起步**：承接的尾帧若是暗调手部/血污特写，第一拍先给“镜头急速拉出到明亮全景”，
   否则整段都锁在首帧的暗色里。

另外：要写痛苦/冲突但不想跑偏，用**物理结果代替暴力词**——“踩扁的花瓣、溅开的汁水”
而不是“血”，出画能看懂且不会把画风拖走。

改版后**保留旧版文件**（`C4-反击.mp4` 与 `C4-反击-v2.mp4` 并存），别覆盖；旧版是“为什么不能这么写”的对照证据。

单帧/关键帧的派生（板子逐格 i2i）见 `references/storyboard-to-keyframes.md`。

## 标准流程

```bash
# 1 离线校验（不花钱、不发请求）
python3 -m metaso_h3 kie create --model gpt-image-2-5-flare-text-to-image \
  --prompt "$(cat p.txt)" --resolution 1K --ratio 9:16 --dry-run

# 2 提交 + 等待 + 下载（一步到位，会扣费）
python3 -m metaso_h3 kie create --model … --prompt "$(cat p.txt)" \
  --resolution 2K --ratio 9:16 --wait --output outputs/x.png

# 失败/超时后不要重提，复用 task id
python3 -m metaso_h3 kie wait TASK_ID --interval 3 --wait-timeout 300
python3 -m metaso_h3 kie download TASK_ID --wait --output outputs/x.png
```

- 提示词走 `--prompt-file` 或 `--prompt "$(cat f.txt)"`，别把长中文塞进命令行历史。
- 输出目录必须已存在，`download` 不覆盖同名文件。
- 图片 URL 14 天失效，做完立刻下载。
- **绝不自动重试 POST**；超时后任务仍在服务端跑，用 task id 取回。
- 批量：`createTask` 限 20 次/10 秒，可并行提交再逐个 `wait`；`recordInfo` 每 task 10 次/秒。
- 结果核验：`ffprobe` 看视频时长/分辨率，图片看实际像素尺寸，别只看返回 200。

## 提示词从哪来

本库已有可直接抄的写法（生成前先读对应规范，别现编）：

- 关键帧 / 设定图：`Knowledge/AI短剧 Skills/静态图与首帧提示词规范.md`
- 分镜切分：`Knowledge/AI短剧 Skills/分镜到提示词生产规范.md`
- 视频提示词：`Knowledge/AI短剧 Skills/Seedance 提示词规范.md`（`@` 引用、分时段）与 `MiniMax H3 提示词规范.md`（三字段/六段式）

写图提示词的硬要求：画幅与焦段 → 空间层次 → 人物落位朝向 → 定格神态 → 光线画风排除项；
同一角色的外观词逐字复用，禁止换同义词。九宫格故事板要显式声明 `3 by 3 grid`、
`thin white gutters`、`no panel numbers, no captions`。

## 边界

不做配音与成片剪辑（分段拼接与接缝核验属本技能范围，见「多段拼接」与 `scripts/chain_segment.py`）；
不做本地图片上传（参考图必须公开 HTTPS URL，可先走 KIE 上传接口 `https://kieai.redpandaai.co/api/file-stream-upload` 换 URL，有效期 24h）。
