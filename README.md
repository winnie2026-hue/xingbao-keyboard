# <img src="./xingbao.png" alt="星宝键道" width="32" height="32"> 星宝键道

星宝键道是一套运行在 **Rime** 上的键道双拼中文输入方案：常用字词少击键、短词候选稳定，五字以上长句交给本地语言模型组句。支持 **Windows 小狼毫** 与 **iPhone／iPad 元书**，两端编码一致、共用同一份完整安装包。

> ⬇️ **[下载最新完整安装包](https://github.com/winnie2026-hue/xingbao-keyboard/releases/latest)**
> 📖 **[打开在线教程（GitBook）](https://winnie-3.gitbook.io/winnie-docs/)**

星宝不是独立输入法软件，需要先安装小狼毫（Windows）或元书（iOS），再把方案导入对应前端。

---

## 下载

- **最新完整安装包（Windows／iOS 通用）**：[Releases → Latest](https://github.com/winnie2026-hue/xingbao-keyboard/releases/latest)，在 Assets 中下载 `xingbao-full-日期-提交号.zip`（约 330 MB，含完整词库、方案、长句模型和元书皮肤 `xingbao.cskin`），同目录附 `.sha256` 校验文件。
- **历史版本**：[Releases 发布记录](https://github.com/winnie2026-hue/xingbao-keyboard/releases)。旧版增量更新包只对应特定旧版本，不能独立安装。
- ⚠️ **不要点绿色 `Code → Download ZIP`**：下载的是仓库源码，不是可安装的完整包。

词库、方案或皮肤更新推送到 main 后，GitHub Actions 会自动打包、校验并发布到 Releases；最新可用版本始终以 Latest 为准。

## 安装与更新

### Windows 小狼毫

1. 安装小狼毫，右键托盘图标 →「用户文件夹」（一般为 `%APPDATA%\Rime`，自定义安装以实际位置为准）。
2. 把完整包解压进该文件夹，方案文件放在最外层，不要再多套一层 `Rime` 目录。
3. 右键托盘图标 →「重新部署」，在方案选单中选择「星宝键道」。

### iPhone／iPad 元书

1. 安装元书，并在系统设置中添加元书键盘。
2. 在元书中用「导入方案 ZIP」选择完整包，手动部署后在方案选单中选择「星宝键道」。
3. 包内 `xingbao.cskin` 是星宝皮肤，需在元书「键盘皮肤」入口单独导入；Windows 用户可忽略此步。

### 更新与备份

下载最新完整包解压覆盖到同一用户文件夹，再「重新部署」即可。覆盖前建议先备份：

| 文件／目录 | 内容 |
| --- | --- |
| `dynamic_phrases.txt` | 自己保存的动态词 |
| `xingbao.cizu.dict.yaml` | 自己添加的词组 |
| `xingbao_fallback.userdb/` | 本机学习记录 |
| `phrase_usage.tsv` | 本机词频统计（`=ow` 排行榜） |

覆盖安装通常不会删除这些文件，但先备份最稳妥。更详细的安装、更新、卸载与排错步骤，见在线教程的「安装与更新」页。

---

## 在线教程

编码规则、词组取码、简码与功能用法等教程统一放在 GitBook，仓库首页不再展开：

### 📖 [星宝键道使用教程（GitBook）](https://winnie-3.gitbook.io/winnie-docs/)

教程包含：

- **安装与更新**：Windows／iOS 安装、覆盖更新、备份、卸载与常见问题
- **音码与形码**：双拼键位、音码、形码与字根概念
- **词组与 630 简码**：两字／三字／四字词组取码，声笔与声笔笔简码、630 全表 PDF
- **星宝功能**：反查、快捷自造词、日期时间与农历、计算换算、汇率、随机密码、快捷启动、表情符号等

> 教程以 GitBook 在线版为准；仓库中的 `docs/` 目录是该教程的同步源文件，普通下载用户无需打开。

---

## 关于星宝

- 星宝在[星空键道](https://github.com/xkinput/Rime_JD)与[星猫键道6](https://github.com/hugh7007/xmjd6-rere)的编码和词库基础上做个人化整理，保留键道输入思路。来源与许可见 [SOURCES.md](SOURCES.md)、[LICENSE.md](LICENSE.md)。
- 核心输入、词库、语言模型与个人学习数据均在本机运行，不接入在线大语言模型；安装包不包含个人数据库、设备日志或学习历史。
- 目前支持 Windows 小狼毫与 iOS／iPadOS 元书；Android、鸿蒙和 macOS 尚未适配。
- 版本变化见 [CHANGELOG.md](CHANGELOG.md)。

---

## 维护文档（仓库内保留，普通用户无需阅读）

- [通用安装说明.md](通用安装说明.md) ｜ [手机完整安装说明.md](手机完整安装说明.md) ｜ [INSTALL.md](INSTALL.md)
- [星宝键道-功能说明.md](星宝键道-功能说明.md)
- [词库维护规则.md](词库维护规则.md) ｜ [AGENTS.md](AGENTS.md) ｜ [AI交接说明-星宝键道当前规则.md](AI交接说明-星宝键道当前规则.md)
- [教程/](教程/) ｜ [词库来源/](词库来源/) ｜ [tools/](tools/)
