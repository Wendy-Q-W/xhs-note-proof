# 开发指南

## 本地开发

项目按目录运行，Python 3.9+标准库即可。运行时不需要安装依赖。可选的虚拟环境用于隔离本地工具，不是必要步骤。

```bash
python tools/project.py check
python -m unittest discover -s tests -p "test_*.py"
```

`tests/test_regression.py`保存审校、材料匹配、保真和桥接的行为回归；`tests/test_project.py`检查CLI入口、记录复现与分发包可运行性。

## 修改代码

围绕可观察行为编写回归：给出输入、预期材料状态、应保留事实或应拒绝的旧语义结果。避免只测试某个正则字符串或函数内部常量。覆盖正常表达与相邻反例，例如“不要加微信”和“不要犹豫，加微信购买”。

代码修改后先运行相关测试，再执行整个测试集与`tools/project.py check`。回归里的语义对象是合成协议夹具；不能将通过这些测试描述为调用了真实模型。

## 修改规则和来源

机器规则位于 [rules.json](../references/rules.json)，来源与边界见 [sources.md](../references/sources.md)。更新时实际核对官方原文，登记来源、日期、适用范围并升级规则版本。新来源不能仅凭搜索摘要或首页可达标为verified。

规则版本与应用版本分别管理：规则内容变化更新`rules.json`的version；项目发布更新`project.json`及`scripts/common.py`的VERSION。`engine.py`从公共版本常量读取，不另行硬编码。

## 更新记录示例

`examples/recorded-workflow/`包含历史原文和两阶段语义记录。若规则版本、规范化或指纹逻辑变化，旧记录可能被正确拒绝。此时重新执行真实宿主审查并注明日期，不要仅修改指纹让旧判断看起来可用；原始记录仍保存在历史验证目录。

## 导出与验证

```bash
python tools/project.py bundle --out dist
```

该命令显式选择运行资源、技能说明、许可证、行为测试与验证记录，生成固定ZIP元数据和SHA-256清单；不会打包`.github`、本地输入或`output`。GitHub项目本身保留完整文档，导出包使用 [精简使用说明](skill-readme.md)。

`dist`、`output`、缓存和虚拟环境已经被Git忽略。发布前检查[更新日志](../CHANGELOG.md)、测试结果、规则状态和授权说明。当前没有自动创建GitHub Release或向市场发布的工作流。
