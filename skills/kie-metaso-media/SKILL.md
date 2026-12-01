---
name: kie-metaso-media
display: KIE / Metaso 生图生视频
description: 一个入口生成图片与视频：图片走 KIE GPT Image，视频与首尾帧走 Metaso H3 / Seedance，含提示词优化与 2K 再生成
aliases: ["生图", "生视频", "kie", "metaso", "秘塔", "文生图", "文生视频", "图生视频"]
apps: []
sites: []
terms: ["生图", "生视频", "改图", "提示词优化"]
---
## 入口

- 两家服务，两把 key，互不通：KIE 走 https://api.kie.ai ，Metaso 走 https://metaso.cn/api/minimax/v2 ，都是 Authorization: Bearer <key>。
- Key 放 /workspace/kie_key.txt 与 /workspace/metaso_key.txt；不在就请用户给一次并写入，之后不回显、不写进对话。
- 沙箱要能联网；没有 curl，用 python3。

## 选谁（路由）

| 要什么 | 用谁 | 接口 |
| --- | --- | --- |
| 图片、改图 | KIE | POST /api/v1/jobs/createTask，model 用 gpt-image-2-text-to-image 或 -image-to-image（2.5 写全名） |
| 视频、图生视频、首尾帧、参考素材 | Metaso | POST /video_generation |
| 只优化提示词 | Metaso | POST /h3_context_ir，必须带 duration 与 ratio |
| 768P 升 2K | Metaso | POST /video_regeneration，resolution 必须是 2K |
| 查任务 | KIE / Metaso | GET /api/v1/jobs/recordInfo?taskId= ；GET /query/{video\|image}_generation/<id> |
| 余额 | KIE / Metaso | GET /api/v1/chat/credit ；GET /credits/balance |

型号与价格会变：调用前用 kie-models 技能里的 `GET /api/v1/models` 与 `GET /api/v1/models/<型号>/schema` 核对，不要只凭本文的型号名。

## 两家返回形状不同（最容易错的地方）

| | KIE | Metaso |
| --- | --- | --- |
| 提交返回 | data.taskId | 扁平的 task_id |
| 结果位置 | data.resultJson 是**字符串**，再 json.loads 一次取 resultUrls[] | task.content.url（提示词优化在 content.prompt） |
| 状态 | waiting / queuing / generating / success / fail | queued / running / succeeded / failed / cancelled |

```python
import json,time,urllib.request as u
def call(base,key,path,body=None):
    r=u.Request(base+path,method="POST" if body is not None else "GET",
      data=None if body is None else json.dumps(body).encode(),
      headers={"Authorization":"Bearer "+key,"Content-Type":"application/json"})
    return json.load(u.urlopen(r,timeout=90))
KIE,MES="https://api.kie.ai","https://metaso.cn/api/minimax/v2"
kk=open("/workspace/kie_key.txt").read().strip(); mk=open("/workspace/metaso_key.txt").read().strip()
# 图片：KIE
tid=call(KIE,kk,"/api/v1/jobs/createTask",{"model":"gpt-image-2-text-to-image",
     "input":{"prompt":"猫娘插画","resolution":"1K","aspect_ratio":"1:1"}})["data"]["taskId"]
while True:
    s=call(KIE,kk,"/api/v1/jobs/recordInfo?taskId="+tid)["data"]
    if s["state"] in ("success","fail"): break
    time.sleep(4)
print(json.loads(s["resultJson"])["resultUrls"][0])
# 视频：Metaso
mid=call(MES,mk,"/video_generation",{"model":"MiniMax-H3","resolution":"480p","duration":5,
     "ratio":"16:9","content":[{"type":"text","text":"猫娘在窗边晒太阳"}]}).get("task_id")
while True:
    t=call(MES,mk,"/query/video_generation/"+mid); t=t.get("task") or t
    if t["status"] in ("succeeded","failed","cancelled"): break
    time.sleep(4)
open("/workspace/out/media/"+mid+".mp4","wb").write(u.urlopen(t["content"]["url"]).read())
```

## 硬约束（记这几条就够）

- KIE 图片：resolution 取 1K/2K/4K；2K 不支持 5:4、4:5、3:1、1:3、9:21，4K 不支持 3:1、1:3、9:21；background 只在 1K 生效；文生图带 input_urls、图生图不带参考图都会失败；1K 约 3 credits。
- Metaso 视频：型号与分辨率绑定（H3 480p/768P/1080p/2K；seedance-2.0 到 4k；mini 与 fast 只有 480p/720p）；duration 4 起，H3 与 2.5 上限 30、seedance 15、2K 15；纯文字必须显式写 ratio；素材只收公开 http(s)。
- Metaso 生图走 H3-Image 时另有 size 规则；账号没开通会返回 402 image_trial_exhausted，不是参数问题。
- 两边都是提交即计费：失败先看 error，不要原样重发；轮询一条命令查一次，别写长 sleep。

## 怎样算办成（核实证据）

KIE 看 state=success 且 resultUrls 已下载；Metaso 看 status=succeeded 且 content.url 已下载。文件体积不是几百字节的错误页，图片用 view_image 看过、视频核对时长与分辨率，才算办成。

## 什么时候停下交给用户

- 缺 key 文件，或返回 401/403。
- 余额或试用额度不足（KIE 非 200、Metaso 402），把 error 原文报出来。
- 任务 fail/failed：报状态与错误原文。
- 参考图只有本地文件、拿不到公开地址；或要再生成却没有 768P 源任务。
