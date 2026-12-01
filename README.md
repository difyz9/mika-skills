# Mika 技能市场

给手机上的 Mika 用的个人技能仓库。Mika 只在「设置 → 记忆与数据 → 技能 → 获取技能」里选到本仓库时，才读取 `main` 分支的 `index.json`；点某一项才下载对应的 `skills/<name>/SKILL.md`，预览只显示文本，不运行任何脚本。

## 布局

```
index.json                      # 版本 1，列出全部技能
skills/x-post-illustrated/SKILL.md
tools/reindex.py                # 改完技能后重新生成 index.json
```

`index.json` 每项：`name`（等于目录名）、`display`、`description`（与 SKILL.md 头部一致）、`sha256`（SKILL.md 字节的 SHA-256）。名称、说明或摘要对不上时 Mika 会拒绝这一项。

## 加一份技能

1. `mkdir -p skills/<name>`，把 `SKILL.md` 放进去。
2. `python3 tools/reindex.py` 重建索引。
3. 提交并推到公开仓库的 `main`。

## 在手机上接入

设置 → 记忆与数据 → 技能 →「技能来源」填本仓库（`<账号>/<仓库名>`），再进「获取技能」。

单份技能不想走仓库时，用同一页的「导入技能」粘贴整份 `SKILL.md` 即可，效果一样。

## 注意

- 技能进「待确认」后要手动「收下」，收下后仍是试用状态，办成一次才转正式。
- 内置技能（随 APK 发布）的名字不能占用，同名会被拒。
- 技能里只能写方法和事实，不要把某个账号的密钥、cookie 写进去。

## 给别的智能体用

技能正文（HTTP 契约、参数限制、python 片段、踩过的坑）和智能体无关，可以直接搬给 Claude Code、omp、hermes 这类 agent。要改的只有四处：

| 位置 | Mika | 其他 agent |
| --- | --- | --- |
| 头部字段 | `name、display、description、aliases、apps、sites、terms` | 通常只要 `name` + `description` |
| 小节标题 | 入口 / 步骤 / 容易出错的地方 / 怎样算办成 / 什么时候停下交给用户 | 可保留，也可压成自由段落 |
| 工作目录 | `/workspace/…` | 对方的工作目录或当前目录 |
| 工具名 | `image_save`、`view_image`、`share_file`、`run_command` | 换成对方自己的执行/看图/存盘工具 |

密钥一律不写进技能：Mika 从 `/workspace/<平台>_key.txt` 读，其他 agent 换成自己的环境变量或密钥文件即可。
