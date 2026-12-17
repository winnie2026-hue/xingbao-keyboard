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

## 推送：一条指令

维护者只说一句「更新 GitHub」，由 AI 执行 `python tools\push_github.py`，三步一次做完：

1. 用 `sync_repo.py` 把 `D:\Rime` 的源码对齐到工作副本；
2. `git add -A` 后提交，说明默认是「更新源码 年月日 时分」；
3. 推送 `main` 到远端。

脚本自己读系统代理并传给 git；凭据优先用 `tools\.github_token`（从本机系统凭据取出的 OAuth token，已 gitignore，不进仓库），没有它才退回 Windows 凭据管理器。两条路都不弹窗，不需要打开任何界面。日志会打印实际用了哪个代理、哪种凭据、推完的提交号。

参数（AI 用）：`-m "说明"` 指定提交说明，`--dry-run` 只看不动。

换电脑时把克隆目录放到 `~/Documents/GitHub/xmjd6-personal` 就能直接用；放在别处则设环境变量 `XINGBAO_REPO` 指向它。新机器上先把 `tools\.github_token` 拷过去（或让它走凭据管理器）。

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
| `credential helper 'manager' told us to quit`，或弹窗被取消 | 凭据过期，git 要交互登录 | 一般不会出现：脚本优先用 `tools\.github_token`，绕开凭据管理器 |
| `non-fast-forward` | 远端有别的设备推来的新提交 | `git -C ... pull --rebase origin main` 再推 |
| `Bad credentials` / `401` | token 被撤销或过期 | 从 GitHub Desktop 重新登录，再把新 token 取出来写回 `tools\.github_token` |

`tools\.github_token` 是 GitHub Desktop 登录产生的 OAuth token，只放本机、绝不进仓库；它对仓库有 push 权限。

## 安装包放 Releases

1. 在 `D:\Rime` 打两个包：

   ```
   python tools\build_mobile_full.py "发布\星宝键道-多端通用安装包-<版本>.zip" --shared "D:\Rime\weasel-0.17.4\data" --universal
   python tools\build_github_update.py "<上一个更新包作模板>" "发布\星宝键道-GitHub更新包-<版本>.zip"
   ```

   更新包的模板必须是更新包，拿安装包当模板会打出 300 MB 以上的错包。

2. 建 release 并传附件，也由 AI 走 API 完成，不需要开网页：

   ```
   POST https://api.github.com/repos/winnie2026-hue/xingbao-keyboard/releases
        {"tag_name":"v<版本>","target_commitish":"main","name":"<标题>","body":"<说明>"}
   POST https://uploads.github.com/repos/.../releases/<id>/assets?name=<文件名>
        Authorization: token <tools\.github_token>  Content-Type: application/zip
   ```

   332 MB 的包用 `curl.exe --proxy http://127.0.0.1:12000 --data-binary @<文件>` 流式上传，约 5 分钟；这种长任务要放到独立进程里跑（`Start-Process cmd /c`），否则对话一中断上传就被掐掉。

3. **附件名只能用 ASCII**。实测 PATCH 成中文名 `星宝键道-多端通用安装包-20261217.11.zip`，GitHub 会把它改成 `-.-20261217.11.zip`——非 ASCII 段被逐个替换成 `-`。所以统一命名成 `xingbao-<版本>-full.zip`，中文说明写在 release 正文里。

4. 源码更新包不必传到仓库，它是给已有设备做增量替换用的。

这一步只发布文件，不会替任何设备部署输入法。

## 维护约定

- 功能与编码的改动过程写进 [AI 交接说明](AI交接说明-星宝键道当前规则.md)，面向使用者的变化写进 [CHANGELOG.md](CHANGELOG.md)。
- 版本号三处同步：`xingbao.schema.yaml` 的 `version`、`README.md` 顶部、`tools/build_mobile_full.py` 里的断言。
- 来源与署名见 [SOURCES.md](SOURCES.md)，保持各文件原有作者说明。
- 不要把运行中的用户目录整体上传，`phrase_usage.tsv`、`*.userdb` 属于本机数据。
