# 来源、参考资料与致谢

## 直接上游与方案沿革

本个人版直接基于 [hugh7007/xmjd6-rere](https://github.com/hugh7007/xmjd6-rere) 修改。2026-12-11 核对 GitHub 元数据时，其默认分支为 `xmjd6`。

上游 README 记录的沿革为：星空键道6.2 → 星猫键道6.3。星空键道仓库为 [xkinput/Rime_JD](https://github.com/xkinput/Rime_JD)。上游说明提及吅吅大山，当前方案头部列有 Proud丶Cat、热热佬、仰望星空、一生浮生等维护者；这些作者的方案、词库与脚本构成本版基础。

本版的单字固定顺序、多字词学习规则、三次入库记录器、简拼长度限制、标点与翻页调整、手机模式键适配，属于个人定制。它们不代表上游的默认行为。

## 原教程与用户提供的参考文档

- [星猫键道主教程](https://my.feishu.cn/docx/ZgQ8deGPlozhWCxOyeucBvHJnPe)
- [补充参考文档一](https://my.feishu.cn/docx/GvlmdrdTzo2dwYx59zEcAV5gngb)
- [补充参考文档二](https://my.feishu.cn/docx/YH2ddSco4oeXhfxbcamcHiIVnq6)
- [星空键道：简码说明](https://pingshunhuangalex.gitbook.io/rime-xkjd/advance-in-xkjd/shorthand)

以上保留使用者提供的参考入口；飞书的访问权限由文档所有者决定。本版当前行为以实际配置和本仓库说明为准，不把参考文档内的全部功能当成本版已启用功能。

引用范围：说明字根、音码、形码这类概念时，只引用第一篇的**「学习教程」章节**（双拼打字思路、左右互击／飞键、进阶笔划、词语与简码规则）。该教程其余部分涉及的自造词命令、并击方案、默认带首笔形码的取码方式等，本版均已改成自己的做法，编码与词库以[词库维护规则](词库维护规则.md)为准。

上游 README 还列有 [天行键](https://github.com/wzxmer/rime-txjx) 作为相关项目；这是上游的参考链接，不据此声称本版直接使用了该项目代码。使用者曾体验过 [Keytao](https://keytao.rea.ink/install)，本版没有引入 Keytao 程序或服务。

## 引擎、载体和依赖

| 组件 | 用途与来源 |
|---|---|
| [Rime／librime](https://github.com/rime/librime) | 本地输入引擎 |
| [librime-lua](https://github.com/hchunhao/librime-lua) | 运行 Lua 扩展 |
| [小狼毫](https://github.com/rime/weasel) | Windows 输入法载体 |
| [仓 Hamster](https://apps.apple.com/app/id6446617683) | iOS／iPadOS 输入法载体 |
| [仓普通布局文档](https://ihsiao.com/apps/hamster/docs/guides/custom_keyboard/) | 自定义布局与 sendKeys 动作格式 |
| [仓公开源码](https://github.com/imfuxiao/Hamster) | 排查自定义键盘与动作处理机制；公开 main 不能视为手机所装 2.20.1 的确切源码 |
| [明月拼音](https://github.com/rime/rime-luna-pinyin) | 双拼后备所用的基础拼音词典；完整包从本机 Rime 标准资料复制，保留头部来源说明 |
| [Rime 笔画](https://github.com/rime/rime-stroke) | 笔画反查依赖；原文件保留 CNS11643 等码表来源及整理者说明 |
| [八股文词频](https://github.com/rime/rime-essay) | `essay.txt` 基础词频资料，随完整包补齐 |
| `zh-hans-t-essay-bgw.gram` | 从现有上游方案继承的本地语法模型；本次没有训练或引入在线大模型 |
| `opencc/` 数据与 Lua 表 | 从现有方案继承的转换、Emoji 等资料，保留文件内原有说明 |

## 署名与许可信息

截至 2026-12-11，GitHub API 未给直接上游识别出明确的仓库许可证，本地维护源码也没有发现单独的 LICENSE 文件。本分支不擅自将整套继承资料声明为 MIT 或其他统一许可证；各组件保留其原有署名与许可说明。

上游 README 中“已获正式授权”的文字描述的是其由星空键道改编的背景，不等于本个人分支另外获得了同样的授权。来源与署名在这里明确区分。

旧版混合说明保存在 [旧版 README](教程/旧版README-历史说明.md)，仅用于追溯，不作为当前功能或安装依据。
