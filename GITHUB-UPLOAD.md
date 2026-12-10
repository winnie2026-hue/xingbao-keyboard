# GitHub 上传说明

## 推荐方式：Fork 上游

1. 在 GitHub 打开 `https://github.com/hugh7007/xmjd6-rere` 并创建 Fork。
2. 将本目录中的文件覆盖到 Fork 的本地工作副本。
3. 检查变更后提交到个人分支。
4. 仓库说明建议写“基于星猫键道6的个人定制版”，并保留上游链接。

Fork 比新建无历史仓库更合适：它保留来源、提交历史和作者关系，也降低误称原创的风险。

## 不得上传

以下内容已被 `.gitignore` 排除，本发布目录中也没有包含：

- `build/`、`sync/`
- `*.userdb/`、`stats.userdb/`
- `installation.yaml`、`user.yaml`
- `phrase_usage.tsv`、`new_phrase_pending.tsv`、`candidate_order.txt`
- `*.bak-*`、日志和临时文件

这些文件包含编译缓存、设备标识、使用记录、学习数据库或本地备份，不属于可复用源码。

## 发布前检查

- 确认 README 中保留上游来源和方案溯源。
- 确认没有加入个人聊天记录、截图、账号信息或绝对用户路径。
- 确认上游对公开再分发的授权范围；当前上游仓库未见明确 LICENSE 文件。
- 不要把运行中的 Rime 用户目录整体拖入 GitHub，应只上传本发布目录。
