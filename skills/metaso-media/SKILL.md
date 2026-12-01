---
name: metaso-media
display: Metaso 生图生视频
description: Metaso MiniMax-H3 全套接口：文生图、文生视频、图生视频、提示词优化、2K 再生成，含参数限制与轮询取件
aliases: ["metaso生图", "秘塔生图", "H3视频", "文生视频", "context ir", "视频再生成"]
apps: []
sites: []
terms: ["文生图", "文生视频", "图生视频", "提示词优化"]
---
## 入口

- 服务地址 https://metaso.cn/api/minimax/v2 ，请求头 Authorization: Bearer <key>，与其他渠道的 key 不通用。
- Key 从工作区 /workspace/metaso_key.txt 读；不在就请用户给一次并写入，之后不回显、不写进技能或对话。
- 沙箱要能联网（设置 › 文件与计算环境 › 允许脚本联网）；没有 curl，用 python3。

## 步骤

1. 先定做哪种：文生图（POST /image_generation）、文生视频 / 图生视频（POST /video_generation）、提示词优化（POST /h3_context_ir）、升 2K（POST /video_regeneration）。
2. 文生图：model 固定 MiniMax-H3-Image，prompt 1–2000 字，size 写 `宽x高`（像素 655360–20000000、长宽比 1:3–3:1），output_format 取 jpeg/png/webp；size 不能与 aspect_ratio 或 area 同用。带参考图加 images: [{"image_url": "https://…"}]。
3. 视频：content 至少一条 {"type":"text","text":"…"}；图生视频再加 {"type":"image_url","image_url":{"url":"https://…"},"role":"first_frame"}，role 还可以是 last_frame 或 reference_image。
4. 提示词优化：/h3_context_ir 的 body **必须带 duration（4–30）和 ratio**，只传 prompt 会被 400 拒；结果在 content.prompt，不是 url。
5. 再生成：/video_regeneration 的 resolution 必须是 2K，source_task_id 与 content 里的 base_video 二选一，不要带 duration/ratio。
6. 提交后拿扁平的 task_id；轮询 GET /query/video_generation/<id> 或 /query/image_generation/<id>，status 只有 queued/running/succeeded/failed/cancelled；succeeded 后取 content.url 下载。
7. 查余额：GET /credits/balance，返回的 balance 是可用积分，提交前看一眼能省掉一次 402。

```python
import json,os,time,urllib.request as u
BASE="https://metaso.cn/api/minimax/v2"; KEY=open("/workspace/metaso_key.txt").read().strip()
def call(m,p,b=None,t=60):
    r=u.Request(BASE+p,method=m,data=None if b is None else json.dumps(b).encode(),
      headers={"Authorization":"Bearer "+KEY,"Content-Type":"application/json"})
    return json.load(u.urlopen(r,timeout=t))
KIND="video"  # 文生图改成 image，BODY 换成 {"model":"MiniMax-H3-Image","prompt":"…","size":"1280x720","output_format":"jpeg"}
BODY={"model":"MiniMax-H3","resolution":"480p","duration":5,"ratio":"16:9","fast_mode":False,
      "content":[{"type":"text","text":"猫娘在窗边晒太阳，镜头缓慢推近"}]}
r=call("POST","/"+KIND+"_generation",BODY); tid=r.get("task_id") or (r.get("task") or {}).get("id")
print(tid)
while True:
    t=call("GET","/query/"+KIND+"_generation/"+tid); t=t.get("task") or t
    if t.get("status") in ("succeeded","failed","cancelled"): break
    time.sleep(4)
url=(t.get("content") or {}).get("url")
p="/workspace/out/media/"+tid+(".mp4" if KIND=="video" else ".jpg"); os.makedirs(os.path.dirname(p),exist_ok=True)
open(p,"wb").write(u.urlopen(url).read()); print(p,os.path.getsize(p))
```

提示词优化与再生成把请求换成：

```python
call("POST","/h3_context_ir",{"model":"MiniMax-H3","duration":5,"ratio":"16:9",
     "content":[{"type":"text","text":"原始描述"}]})
call("POST","/video_regeneration",{"model":"MiniMax-H3","resolution":"2K","source_task_id":"<768P 任务 id>"})
```

## 容易出错的地方

- 提交返回是扁平的 task_id，不是 task.id。
- 查询路径按类型分开：图片 image_generation、视频 video_generation，查错 404。提示词优化与再生成的任务也用 video_generation 查。
- 型号与分辨率绑定：MiniMax-H3 480p/768P/1080p/2K；seedance-2.0 到 4k；seedance-2.0-mini 与 -fast 只有 480p/720p；seedance-2.5 没有 4k。
- duration 4 起步，H3 与 2.5 上限 30、seedance 上限 15，2K 上限 15；超过 15 秒按长视频约 2 倍计费。
- 纯文字生成必须显式写 ratio，adaptive 只在带参考素材时可用；Seedance 首尾帧模式反而要求 ratio=adaptive。
- fast_mode（优先通道）只有 H3 支持，价格翻倍；Seedance 不支持 Context IR、再生成和 fast_mode。
- 素材配额：first_frame 1、last_frame 1、reference_image 9、reference_video 3、reference_audio 3；本地文件不能当素材，必须公开 http(s)。
- 返回 402 且 code 是 image_trial_exhausted，表示账号生图试用额度用完，不是参数问题，重试无用。
- 提交即计费；参考价（积分）：480p 6.82/秒、768P 10.20/秒、1080p 15.91/秒、2K 17.00/秒、Context IR 5.70/次、再生成 6.80/秒。
- 轮询别写长 sleep 循环：一条命令查一次，最多 8 次。

## 怎样算办成（核实证据）

status 是 succeeded；content.url 已下载成本地文件、体积不是几百字节的错误页；图片用 view_image 看过、视频确认时长与分辨率都对（提示词优化看 content.prompt 非空）。只看拿到 task_id 不算办成。

## 什么时候停下交给用户

- 没有 metaso_key.txt，或返回 401 / 403。
- 余额不足或 402（试用额度用完），把 error 原文报出来。
- 任务 failed / cancelled：报 status 和 error。
- 要再生成却没有 768P 源任务 id；参考图只有本地文件拿不到公开地址。
