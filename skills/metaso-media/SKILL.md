---
name: metaso-media
display: Metaso 生图生视频
description: 用 Metaso MiniMax-H3 系列做文生图、文生视频、图生视频（首帧/尾帧/参考图）并取回文件
aliases: ["metaso生图", "秘塔生图", "H3视频", "文生视频"]
apps: []
sites: []
terms: ["文生图", "文生视频", "图生视频"]
---
## 入口

- 服务地址 https://metaso.cn/api/minimax/v2 ，请求头 Authorization: Bearer <key>，和别的渠道的 key 不通用。
- Key 从工作区 /workspace/metaso_key.txt 读；文件不在就请用户给一次并写入，之后不回显、不写进技能或对话。
- 沙箱要能联网（设置 › 文件与计算环境 › 允许脚本联网）；没有 curl，用 python3。

## 步骤

1. 先分清要做哪种：文生图（MiniMax-H3-Image）、文生视频、图生视频。图生视频必须有公开 http(s) 参考图，本地文件不能直接用。
2. 组请求体：
   - 文生图 → POST /image_generation：model 固定 MiniMax-H3-Image，prompt 1–2000 字，size 写死像素（如 1280x720），output_format 取 jpeg/png/webp；size 不能与 aspect_ratio 或 area 同时出现。带参考图时加 images: [{"image_url": "https://…"}]。
   - 文生视频 → POST /video_generation：model 取 MiniMax-H3 或 seedance 系列，content 至少一条 {"type":"text","text":"…"}，resolution 必须落在该型号的支持列表内，duration 4 到该型号上限，ratio 显式写（纯文字生成不能用 adaptive）。
   - 图生视频 → 同一接口，content 再加 {"type":"image_url","image_url":{"url":"https://…"},"role":"first_frame"}；role 还可以是 last_frame，或 reference_image（最多 9 张）。
3. 提交后拿 task_id（返回是扁平的 task_id，不是 task.id），立刻记下来。
4. 轮询 GET /query/video_generation/<id> 或 /query/image_generation/<id>，status 只有 queued、running、succeeded、failed、cancelled。
5. succeeded 后取 task.content.url 下载到 /workspace/out/media/（视频 .mp4，图片 .jpg）。
6. 要进相册用 image_save（图片）；发给别的 App 用 share_file。

```python
import json,os,time,urllib.request as u
BASE="https://metaso.cn/api/minimax/v2"; KEY=open("/workspace/metaso_key.txt").read().strip()
def call(m,p,b=None,t=60):
    r=u.Request(BASE+p,method=m,data=None if b is None else json.dumps(b).encode(),
      headers={"Authorization":"Bearer "+KEY,"Content-Type":"application/json"})
    return json.load(u.urlopen(r,timeout=t))
KIND="video"  # 文生图改成 image，并把 BODY 换成 {"model":"MiniMax-H3-Image","prompt":"…","size":"1280x720","output_format":"jpeg"}
BODY={"model":"MiniMax-H3","resolution":"480p","duration":5,"ratio":"16:9","fast_mode":False,
      "content":[{"type":"text","text":"猫娘在窗边晒太阳，镜头缓慢推近"}]}
# 图生视频再加一行：
# BODY["content"].append({"type":"image_url","image_url":{"url":"https://…"},"role":"first_frame"})
r=call("POST","/"+KIND+"_generation",BODY); tid=r.get("task_id") or (r.get("task") or {}).get("id")
print(tid)
while True:
    t=call("GET","/query/"+KIND+"_generation/"+tid); t=t.get("task") or t
    if t.get("status") in ("succeeded","failed","cancelled"): break
    time.sleep(4)
print(t.get("status"), t.get("error"))
url=(t.get("content") or {}).get("url")
p="/workspace/out/media/"+tid+(".mp4" if KIND=="video" else ".jpg"); os.makedirs(os.path.dirname(p),exist_ok=True)
open(p,"wb").write(u.urlopen(url).read()); print(p,os.path.getsize(p))
```

## 容易出错的地方

- 余额：GET /credits/balance，返回 balance 就是可用积分；提交前看一眼能省掉一次 402。

- 视频型号和分辨率绑定：MiniMax-H3 支持 480p/768P/1080p/2K，seedance-2.0 支持 480p/720p/1080p/4k，seedance-2.0-mini 与 -fast 只有 480p/720p，seedance-2.5 没有 4k；传错档位直接被拒。
- duration 范围 4 到型号上限（H3 与 2.5 是 30，seedance 是 15），2K 分辨率下上限降到 15。
- 纯文字生成必须显式写 ratio；只有带参考素材时才能用 adaptive。
- 图生视频的参考图只接受公开 http(s)，本地文件要先想办法变成可访问地址，否则这一步做不了。
- 查询路径按类型分开：图片查 image_generation、视频查 video_generation，查错会 404。
- 返回 402 且 code 是 image_trial_exhausted，表示这个账号的生图试用次数用完了，不是参数问题，不要重试。
- 轮询别写成 sleep 长循环：一条命令只查一次，最多 8 次。
- 提交成功就计费，失败重试前先看 error 原文，别原样重发。

## 怎样算办成（核实证据）

status 是 succeeded；content.url 已下载成本地文件、体积不是几百字节的错误页；图片用 view_image 看过、视频确认时长和画面都对，才说办成。

## 什么时候停下交给用户

- 没有 metaso_key.txt，或返回 401 / 403。
- 余额不足，或返回 402（试用额度用完 / 需要开通权限），把 error 原文报出来。
- 任务 failed 或 cancelled：报 status 和 error。
- 参考图只有本地文件、拿不到公开地址。
