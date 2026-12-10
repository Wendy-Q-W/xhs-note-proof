# 手动上传到 GitHub

建议仓库名称：`xhs-note-proof`。About说明和topics见 [产品介绍](product-description.md)。本地目录已经是仓库根结构，README、SKILL.md、scripts和docs应在同一层。

## 网页上传

1. 在你的GitHub账号下创建新仓库，选择公开或私有。
2. 上传本目录中的源码、文档和配置，保留文件夹结构。
3. 特别确认`.github/`、`.gitignore`、`.gitattributes`和`.editorconfig`也上传；文件管理器可能默认隐藏它们。
4. 根目录应直接出现README.md、SKILL.md和LICENSE，不要把项目整体多套一层目录，也不要只上传ZIP。
5. 提交后查看README及本地文档链接，随后查看Actions中的CI运行结果。

网页上传方式取决于浏览器及GitHub页面能力。官方步骤见 [向仓库添加文件](https://docs.github.com/en/repositories/working-with-files/managing-files/adding-a-file-to-a-repository)。如果隐藏文件或目录较难上传，可使用GitHub Desktop或Git命令行。

## 可选：Git命令行

在仓库根目录执行。将最后的远程地址替换为你刚创建仓库的实际地址；本项目没有预填账号，也没有设置远程仓库。

```bash
git init
git add .
git commit -m "Initial import of xhs-note-proof"
git branch -M main
git remote add origin <你的仓库地址>
git push -u origin main
```

如果已有Git仓库或远程配置，按现有状态处理，不要重复覆盖。上述命令由你手动决定执行。

## 上传范围

提交项目源码和文档。`.gitignore`排除了本地输入、会话状态、输出、缓存和分发产物；历史验证目录与合成示例有意保留。项目不再包含两套市场目录或市场提交ZIP。

## 仓库可选设置

- 在About中填写简介及topics。
- 默认分支可使用main。
- 仓库启用Actions后，检查多平台任务；若组织策略限制第三方Actions，按账号策略调整。
- 需要发布版本时，可先运行通用导出命令再手动创建Release。

许可证已按本次选择设置为MIT；第三方规范引用的权利说明见 [NOTICE](../NOTICE.md)。
