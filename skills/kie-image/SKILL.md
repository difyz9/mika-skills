---
name: kie-image
display: KIE 生图
description: 用 KIE 的 GPT Image 接口生成或改图：提交任务、轮询结果、把图下载到工作区
aliases: ["kie生图", "KIE画图", "gpt-image画图"]
apps: []
sites: []
terms: ["生图", "改图"]
---
## 入口

- 独立服务 `https://api.kie.ai`，`Authorization: Bearer <key>` 鉴权，和 Mika 内置图片模型无关，不用打开 App。
- 沙箱跑命令前确认「设置 › 文件与计算环境 › 允许脚本联网」开着。
- Key 从 `/workspace/kie_key.txt` 读；不在就请用户给一次写入，之后不回显。

## 步骤

1. 选模型：`gpt-image-2-text-to-image`（纯文字）；有参考图 URL 用 `gpt-image-2-image-to-image`。2.5 要写全名 `gpt-image-2-5-flare-…` / `-sunburst-…`，后缀同样是 `text-to-image`、`image-to-image`。
2. 组 `input`：`prompt`（≤20000 字）、`resolution`（`1K`/`2K`/`4K`）、`aspect_ratio`、`background`（只在 1K 生效）、`input_urls`（≤16 个公开 http(s)，仅图生图）。
3. 一次跑完（提交就计费，跑前先跟用户确认张数和分辨率）：

```python
import json,os,time,urllib.request as u
M="gpt-image-2-text-to-image";INP={"prompt":"画面要求","resolution":"1K","aspect_ratio":"1:1"}
k=open("/workspace/kie_key.txt").read().strip()
def c(m,p,b=None):
    r=u.Request("https://api.kie.ai"+p,method=m,data=b and json.dumps(b).encode(),
      headers={"Authorization":"Bearer "+k,"Content-Type":"application/json"})
    d=json.load(u.urlopen(r,timeout=90))
    assert d["code"]==200,(d["code"],d["msg"]);return d["data"]
t=c("POST","/api/v1/jobs/createTask",{"model":M,"input":INP})["taskId"];print(t)
while True:
    s=c("GET","/api/v1/jobs/recordInfo?taskId="+t)
    if s["state"] in("success","fail"):break
    time.sleep(4)
assert s["state"]=="success",(s.get("failCode"),s.get("failMsg"))
for i,x in enumerate(json.loads(s["resultJson"])["resultUrls"]):
    o=f"/workspace/out/images/{t}-{i}.png";os.makedirs(os.path.dirname(o),exist_ok=True)
    open(o,"wb").write(u.urlopen(x).read());print(o,os.path.getsize(o))
```

4. 进相册或发给别的 App 用 `image_save`；核对画面用 `view_image`。

## 容易出错的地方

- `data.resultJson` 是**字符串**，要再 `json.loads` 一次才有 `resultUrls`。
- 2K 不支持 `5:4`/`4:5`/`3:1`/`1:3`/`9:21`，4K 不支持 `3:1`/`1:3`/`9:21`；2.5 的 `27:16`/`16:27`/`9:8`/`8:9` 只在 1K；`background` 带到 2K/4K 会被拒。
- 文生图带 `input_urls`、图生图不带，都会失败，重试同一 payload 没用。
- `code` 不是 200 就是被拒（鉴权、余额、参数），先读 `msg` 再改参数；任务失败看 `failCode`/`failMsg`。
- 每张都收费：GPT Image 2 的 1K 3 credits（约 $0.015），2K 5 credits；别为挑一张反复提交同一 prompt。
- 模型价格查 `GET /api/v1/models?q=gpt-image-2`，余额查 `GET /api/v1/chat/credit`，新系列（如 `gpt-image-2-6`）参数以 `GET /api/v1/models/<型号>/schema` 为准。

## 怎样算办成（核实证据）

`state` 是 `success`；`resultUrls` 已下载成文件、不是几百字节的错误页；`view_image` 确认画面符合要求再说办成。

## 什么时候停下交给用户

- 没有 `kie_key.txt`，或返回 401/403。
- 余额不够这次的分辨率和张数。
- 服务商以 `failCode` 拒了内容：如实上报，不换措辞重试。
- 超过 5 分钟仍在 `generating`：报 taskId，让用户决定继续等还是放弃。
