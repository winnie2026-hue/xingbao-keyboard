# 更新 GitHub 仓库

仓库：[winnie2026-hue/xingbao-keyboard](https://github.com/winnie2026-hue/xingbao-keyboard)（私有）。

三个位置要分清：

| 位置 | 作用 |
|---|---|
| `D:\Rime` | 维护目录，同时就是小狼毫用户目录；本身不是 git 仓库 |
| `C:\Users\13787\Documents\GitHub\xmjd6-personal` | 仓库工作副本（目录名是历史遗留，远端仓库名是 `xingbao-keyboard`） |
| GitHub 上的仓库 | 源码与词典数据；安装包放 Releases |

## 仓库里放什么

放：`*.schema.yaml`、`*.custom.yaml`、`*.dict.yaml`、`lua/`、`opencc/`、`tools/`、`cidian/`、`词库来源/`、文档、`fx_rates.tsv`。

不放：`build/`、`sync/`、`发布/`、`weasel-0.17.4/`、`*.userdb`、`installation.yaml`、`user.yaml`、`phrase_usage.tsv`、`new_phrase_pending.tsv`、`candidate_order.txt`。

两项特殊处理：

- **万象语法模型 `wanxiang-lts-zh-hans.gram` 有 366 MB**，超过 GitHub 单文件 100 MB 限制，已在 `.gitignore` 里排除。需要它请下载 Releases 里的安装包。
- **`cidian/` 是 618 个分桶 tsv**，由 `english.dict.yaml` 转换而来，约 4 MB，直接进仓库，这样 clone 下来就能查词。

## 推送：双击就行

双击 `tools\推送GitHub.bat`，或命令行 `python tools\push_github.py`。三步一次做完：

1. 用 `sync_repo.py` 把 `D:\Rime` 的源码对齐到工作副本；
2. `git add -A` 后提交，说明默认是「更新源码 年月日 时分」；
3. 推送 `main` 到远端。

脚本自己读系统代理并传给 git，凭据走 Windows 凭据管理器——GitHub Desktop 登录过就能用，不需要另配 token。日志里会打印它实际用了哪个代理、哪种凭据、推完的提交号。

参数：

```
python tools\push_github.py -m "说明这次改了什么"   指定提交说明
python tools\push_github.py --dry-run              只看会做什么，不提交不推送
```

换电脑时把克隆目录放到 `~/Documents/GitHub/xmjd6-personal` 就能直接用；放在别处则设环境变量 `XINGBAO_REPO` 指向它。

## 手工推送（脚本失灵时）

```
git -C "C:\Users\13787\Documents\GitHub\xmjd6-personal" add -A
git -C "C:\Users\13787\Documents\GitHub\xmjd6-personal" -c i18n.commitEncoding=utf-8 commit -m "说明"
git -C "C:\Users\13787\Documents\GitHub\xmjd6-personal" -c http.proxy=http://127.0.0.1:12000 -c https.proxy=http://127.0.0.1:12000 push origin main
```

**必须带代理**，不带会报 `Could not resolve host: github.com`。走代理前先确认 `127.0.0.1:12000` 在监听。

## 推送失败怎么办

| 报错 | 原因 | 处理 |
|---|---|---|
| `Could not resolve host: github.com` | 直连没代理 | 确认系统代理开着；或手工命令里加 `-c http.proxy=...` |
| `credential helper 'manager' told us to quit`，或弹窗被取消 | 凭据过期，git 要交互登录 | 打开 GitHub Desktop 点一次 `Push origin`，凭据会写回系统；或把 PAT 写进 `tools\.github_token` |
| `non-fast-forward` | 远端有别的设备推来的新提交 | `git -C ... pull --rebase origin main` 再推 |

`tools\.github_token` 已在 `.gitignore` 里，只放本机、绝不进仓库。

## 安装包放 Releases

1. 在 `D:\Rime` 打两个包：

   ```
   python tools\build_mobile_full.py "发布\星宝键道-多端通用安装包-<版本>.zip" --shared "D:\Rime\weasel-0.17.4\data" --universal
   python tools\build_github_update.py "<上一个更新包作模板>" "发布\星宝键道-GitHub更新包-<版本>.zip"
   ```

   更新包的模板必须是更新包，拿安装包当模板会打出 300 MB 以上的错包。

2. 仓库网页 → **Releases → Draft a new release**，标签例如 `xingbao-2026.12.17.11`，标题写版本与主题，说明引用 `CHANGELOG.md` 第一节。
3. 附件上传**多端通用安装包**后发布。源码更新包不必传到仓库，它是给已有设备做增量替换用的。

这一步只发布文件，不会替任何设备部署输入法。

## 维护约定

- 功能与编码的改动过程写进 [AI 交接说明](AI交接说明-星宝键道当前规则.md)，面向使用者的变化写进 [CHANGELOG.md](CHANGELOG.md)。
- 版本号三处同步：`xingbao.schema.yaml` 的 `version`、`README.md` 顶部、`tools/build_mobile_full.py` 里的断言。
- 来源与署名见 [SOURCES.md](SOURCES.md)，保持各文件原有作者说明。
- 不要把运行中的用户目录整体上传，`phrase_usage.tsv`、`*.userdb` 属于本机数据。
