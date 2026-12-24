# 配置本地工作区

[返回首页](../README.md)

## 运行模式

- `python workbench.py --demo` 启动临时演示。示例项目、提交及笔记来自 [demo.py](../demo.py)。演示与普通模式使用不同数据库。演示模式忽略模型和项目设置。
- `python workbench.py` 使用普通工作区。第一次启动会创建 `data/`。后续对话和记录保存到 `data/atuan.sqlite3`。
- 加 `--no-browser` 可关闭自动打开浏览器。加 `--port 0` 可请求系统分配空闲端口，使用终端打印的地址。默认端口是 8765，被占用时会换用可用端口。

## 指定 Git 项目

先启动一次普通模式，然后退出。在仓库根目录执行：

```sh
python -c "import shutil; from pathlib import Path; p=Path('data/projects.json'); p.exists() or shutil.copyfile('projects.example.json',p)"
```

也可以手动复制 [项目配置示例](../projects.example.json)。配置文件是 JSON 数组，每个元素表示一个项目。修改后重启。

| 字段 | 含义 |
| --- | --- |
| `id` | 唯一且稳定的小写标识，允许数字、下划线和短横线，首字符为字母 |
| `name`、`aliases` | 显示名称与匹配自然语言问题的别名 |
| `folder` | Git 项目的根目录，相对路径以阿团源码目录为基准。请仅填写可信项目 |
| `description`、`url` | 可选的介绍和 HTTPS 链接 |
| `documents` | 允许检索的项目内 Markdown 文件。省略时读取 README.md 与 CHANGELOG.md；空数组表示不读文档 |

Git 项目卡片读取当前分支最近 60 条提交和已跟踪文件状态。默认缓存 90 秒，可手动刷新。文档按 UTF-8 读取，单文件上限 2 MB。选择项目时请注意，Git 提交摘要也可能含内部信息。

## 本地模型

以下两种方式任选其一。已启动的服务地址优先。普通模式下如果不设置环境变量，阿团仅使用本地工具。以下变量在启动工作台的终端设置。

### 已有本机服务

例如本机已经有一个监听 8080 端口、模型别名为 `local-model` 的 Chat Completions 服务，可以在 PowerShell 中执行以下命令。

```powershell
$env:ATUAN_MODEL_URL = "http://127.0.0.1:8080/v1"
$env:ATUAN_MODEL_NAME = "local-model"
python workbench.py
```

在 Bash 或 zsh 中可使用以下命令。

```sh
ATUAN_MODEL_URL=http://127.0.0.1:8080/v1 ATUAN_MODEL_NAME=local-model python3 workbench.py
```

请将端口、前缀与模型别名改成你自己的值。若推理服务需要鉴权，用本地环境变量 `ATUAN_API_KEY` 传入。不要把密钥写进源码或 Issue。请求会追加 `/chat/completions`，工具规划需要模型支持结构化 JSON。服务不兼容或输出无效时，工作台会回退到本地检索。

### 让阿团启动 llama.cpp

先准备你有权使用的 GGUF 文件并安装 `llama-server`。把 `ATUAN_GGUF` 设为权重文件位置。程序从 PATH 查找 `llama-server`，也可以用 `ATUAN_SERVER` 指定可执行文件。

例如，将权重放在项目的 `data/` 目录并命名为 `model.gguf` 后，在 PowerShell 执行以下命令。

```powershell
$env:ATUAN_GGUF = "data/model.gguf"
python workbench.py
```

阿团会使用 8192 token 窗口、单并发、临时端口和随机会话密钥。需要支持 `--reasoning off`、`--no-webui` 的 llama-server 构建。空闲 8 分钟后停止自行启动的模型，也可以在界面右上角手动释放。用户自行运行的模型服务由用户管理。

## 可选数据源

- 在项目条目里设置 `benchmarks` 为 `true` 可启用实测 CSV 查询。支持项目内 `results/text.csv` 和 `results/image.csv`。文本表需包含 model、input、window、kv、threads、cpu_moe、decode_tps、ttft_ms，图像表需包含 size、scheduler、steps、precision、cfg、median_s、peak_allocated_mib。可在问题里指定输入长度或图像边长。
- 版本查询默认读取已配置的 CHANGELOG.md。若项目设置 `releases` 为 `true`，并且设置了 `ATUAN_RELEASE_URL`，则向该本机 HTTP 端点发送包含 `question` 的 JSON。响应需包含 `hits` 列表，每项有 version、title、text、quote、url；另需 `plan.versions` 及 `missing` 数组。演示模式不会访问该服务。

## 数据维护

停止服务后，可复制整个 `data/` 目录备份。导出的 Markdown 包含来源摘录。删除对话不会删除已经保存的任务；从配置移除仓库也不会自动清除已有记录。
