# 更新现有 GitHub 仓库

目标仓库：[winnie2026-hue/xmjd6-personal](https://github.com/winnie2026-hue/xmjd6-personal)。这次更新现有仓库，不需要重新建库或再建 Fork。仓库保持原来的私有设置即可。

## 这个更新包是什么

“星猫个人版-GitHub更新包-20261211.zip”是整理好的仓库源码，解压后最外层直接看到 README.md、方案文件和 lua、opencc、tools 等目录。它没有 .git，也不是手机可直接导入的完整安装包。

已包括当前持续大小写功能的源码、新首页、个人改动摘要、来源与致谢、更新日志及安装说明。没有包含用户数据库、使用日志、设备标识、build、sync 或旧安装包；人工词和正式保存的 dynamic_phrases.txt 保留。

## 用 GitHub Desktop 更新

1. 打开 GitHub Desktop，在左上角 **Current repository** 选择 `xmjd6-personal`。如果另一台电脑还没下载这个仓库，先通过 **File → Clone repository** 克隆自己的现有仓库。
2. 若有 **Fetch origin**，先点击检查远端；如果出现 **Pull origin**，先拉取已有更新。有自己的未提交修改时先保存，不要直接覆盖重叠文件。
3. 点击 **Repository → Show in Explorer**，打开这个仓库在电脑上的文件夹。
4. 解压 GitHub 更新包，将解压后的**内容**复制到上一步打开的仓库文件夹，合并文件夹并替换本次同名文件。不要额外套一层目录，也不要删除仓库原有的 `.git` 或其他自己的文件。
5. 回到 GitHub Desktop，在 **Changes** 查看改动。应该能看到 README、来源文档、更新日志和本轮大小写相关文件；不应看到个人用户数据库、上屏记录或编译缓存。
6. 左下角 **Summary** 填：`更新个人版说明、来源和手机英文大小写切换`。
7. 点击 **Commit to …**，按钮尾部是当前分支名称；再点击上方 **Push origin**。
8. 点击 **Repository → View on GitHub**，确认首页显示“星猫个人版 · xmjd6-personal”，并能打开来源和更新日志。

方案里有约 41 MB 的语法模型文件，超过 GitHub 网页单文件上传的 25 MB 限制，因此整套源码优先用 Desktop 推送。不要只把 ZIP 当成仓库唯一文件上传，否则首页不会显示包内 README。

本地这份维护目录本身不是已关联远端的 Git 工作副本。准备文件不等于已经提交或推送成功，以上步骤需要在 Desktop 实际克隆的仓库目录完成。

## 把可安装的 ZIP 放到 Releases

源码推送后，可以另外发布现有完整包，让另一台设备下载。不要将源码更新包作为输入法安装包。

1. 打开自己的仓库网页，进入 **Releases → Draft a new release**。
2. 选择或创建一个发布标签，例如 `personal-2026.12.11`；目标分支选刚才更新的分支。
3. 标题填 `星猫个人版 · 2026-12-11 大小写切换版`，说明参考 [CHANGELOG.md](CHANGELOG.md) 的第一节。
4. 附件上传 **星猫个人版-多端通用安装包-20261211-大小写切换版.zip**，再点击 **Publish release**。

这一步只是发布安装文件，不会替任何设备部署输入法。私有仓库的访问者仍需登录获准访问的 GitHub 账号；给别人一个链接并不会自动授予权限。

## 维护约定

- 编码与功能修改记录在 [AI 交接说明](AI交接说明-星猫键道当前规则.md)，面向使用者的变化写入 [CHANGELOG.md](CHANGELOG.md)。
- `.gitignore` 排除生成数据、Python 缓存及安装 ZIP；安装 ZIP 作为 Releases 附件维护。
- 不要把运行中的 Rime 用户目录整体上传。本更新包是经过挑选的维护源码。
- 来源与署名见 [SOURCES.md](SOURCES.md)；保持各文件原有作者说明。
