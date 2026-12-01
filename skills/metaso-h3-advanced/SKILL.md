---
name: metaso-h3-advanced
display: Metaso 高级用法
description: Metaso H3 的提示词优化（Context IR）、视频再生成、优先通道与参考素材组合，以及 Seedance 的边界
aliases: ["context ir", "提示词优化", "视频再生成", "H3高级"]
apps: []
sites: []
terms: ["提示词优化", "再生成"]
---
## 入口

- 同一个服务 https://metaso.cn/api/minimax/v2 ，鉴权和 key 位置与 metaso-media 相同（/workspace/metaso_key.txt）。
- 这里只写 metaso-media 没覆盖的四件事：Context IR、视频再生成、优先通道、参考素材组合；文生/图生视频本身看 metaso-media。

## 步骤

1. 提示词优化（Context IR，只出提示词不出视频）：POST /h3_context_ir，body 要有 model=MiniMax-H3、content 里的 text，**还必须带 duration（4–30）和 ratio**，缺了会被 400 拒；可附带参考素材。返回 task_id 后用 /query/video_generation/<id> 查，结果在 task.content.prompt。
2. 视频再生成（768P → 2K）：POST /video_regeneration，body 必须 resolution 是 2K，并且 source_task_id 与 content 里的 base_video 二选一；不要再传 duration 和 ratio，服务端按源任务走。
3. 优先通道：create 的 body 加 fast_mode: true，价格按所选时长翻倍，只有 MiniMax-H3 支持。
4. 参考素材都放在 content 数组里：first_frame 最多 1、last_frame 最多 1、reference_image 最多 9、reference_video 最多 3、reference_audio 最多 3；图片素材前 5 张免费，超出按张计费，音频免费。
5. Seedance 系列（seedance-2.0 / -mini / -fast / 2.5）不支持 Context IR、再生成和 fast_mode；aigc_watermark 只能省略或传 false。

```python
import json,time,urllib.request as u
BASE="https://metaso.cn/api/minimax/v2"; KEY=open("/workspace/metaso_key.txt").read().strip()
def call(m,p,b=None,t=60):
    r=u.Request(BASE+p,method=m,data=None if b is None else json.dumps(b).encode(),
      headers={"Authorization":"Bearer "+KEY,"Content-Type":"application/json"})
    return json.load(u.urlopen(r,timeout=t))
# Context IR：duration 和 ratio 不能省
BODY={"model":"MiniMax-H3","duration":5,"ratio":"16:9",
      "content":[{"type":"text","text":"猫娘在窗边晒太阳，镜头缓慢推近"}]}
r=call("POST","/h3_context_ir",BODY); tid=r.get("task_id") or (r.get("task") or {}).get("id")
while True:
    t=call("GET","/query/video_generation/"+tid); t=t.get("task") or t
    if t.get("status") in ("succeeded","failed","cancelled"): break
    time.sleep(3)
print(t.get("status"), (t.get("content") or {}).get("prompt"))
```

再生成把请求换成：

```python
BODY={"model":"MiniMax-H3","resolution":"2K","source_task_id":"<768P 任务的 id>"}
r=call("POST","/video_regeneration",BODY)
```

## 容易出错的地方

- /h3_context_ir 不是「只传 prompt」：漏 duration 会被 400「当前分辨率的 duration 必须为 4 到 30 的整数」拒掉。
- 再生成只接受 resolution=2K，传 768P 或 1080P 会失败；同时别带 duration/ratio。
- Context IR 的结果在 content.prompt（英文分镜描述），没有 content.url，按 url 取会拿到空。
- 面板上的「1 个 / 2 个 / 4 个」输出个数，在现有接口契约里没有对应字段，别按面板猜参数。
- 计费倍率：超过 15 秒按长视频价（约 2 倍），优先通道再翻一倍；H3 的 2K 最长 15 秒。
- 参考素材的地址必须是公开 http(s)，本地文件不认。
- 参考价（积分）：480p 6.82/秒、768P 10.20/秒、1080p 15.91/秒、2K 17.00/秒、Context IR 5.70/次、再生成 6.80/秒，超出前 5 张的图片素材 5.70/张。

## 怎样算办成（核实证据）

status 是 succeeded；Context IR 看 content.prompt 非空、是分镜式描述；再生成看 content.url 能下载、成片分辨率和时长符合预期。只看 task_id 返回不算办成。

## 什么时候停下交给用户

- 没有 metaso_key.txt，或返回 401 / 403。
- 返回 402（余额或试用额度不足），把 error 原文报出来。
- 任务 failed/cancelled：报 status 和 error。
- 要再生成、但手上没有 768P 的源任务 id；或要给 Seedance 用 Context IR / 优先通道。
