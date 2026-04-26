# FallibleUser 本地工具（GUI + CLI）

在 FallibleUser 仓库根目录下使用。提供 Flask Web 界面与 `tool/cli.py` 命令行，封装 `run_FallibleUser.python` 与 `showcase/run_showcase_unclear_rewrites.py`，不修改核心评测逻辑。

## 安装依赖

```bash
pip install -r requirements.txt
```

## 启动 Web GUI

```bash
python tool/app.py
```

浏览器访问：<http://127.0.0.1:5000>

在 Linux / macOS 上也可执行：

```bash
bash tool/run.sh
```

Windows 上直接用上面的 `python tool/app.py` 即可。

## GUI 与 CLI 默认（一致）

在 **不显式** 指定 `--mode`、`--exp`、`--tree-path` 时，`python tool/cli.py run` 与 Web「运行测评」使用同一套默认，以便与可更换 agent 的界面一致：

- `--mode`：`sample`（与界面上的「抽样数」一致）
- `--exp`：`dfs_init_ctx_gate`
- **不**传 `--tree-path`（由 `run_FallibleUser.python` 在仓库内解析默认树）

显式传入上述参数时，以命令行为准。`--unclear-error-level custom` 时必须带 `--unclear-weights a,b,c`（**三数之和为 1**），内部以占位 level + 权重透传给主脚本。

## CLI 示例

最简 run（与 GUI 全默认 + API Key/模型/数据 等同场景）：

```bash
python tool/cli.py run --data-path data/test.json --api-key sk-...  --model gpt-5.2
```

完整透传主脚本所有参数时：

```bash
python tool/cli.py run --mode test --unclear-error-level high --model gpt-5.2
```

自定义三权重（`custom`）：

```bash
python tool/cli.py run --unclear-error-level custom --unclear-weights 0.35,0.35,0.3 --data-path data/test.json --api-key sk-... --model gpt-5.2
```

Showcase 三类改写 case：

```bash
python tool/cli.py showcase --mode top3 --model gpt-5.2
```

查看最近输出文件、摘要 metrics / conversation：

```bash
python tool/cli.py list-results
python tool/cli.py inspect-metrics --path output/metrics/your_file.json
python tool/cli.py inspect-conversation --path output/conversation/your_file.json
```

## 环境变量（与主项目一致）

解析顺序：显式参数 > `TRUESIM_*` > 主脚本内默认值（GUI/CLI 会设置子进程环境）。

PowerShell:

```powershell
$env:TRUESIM_API_KEY="sk-..."
$env:TRUESIM_BASE_URL="https://api.chatanywhere.tech/v1"
$env:TRUESIM_MODEL="gpt-5.2"
```

bash / zsh:

```bash
export TRUESIM_API_KEY="sk-..."
export TRUESIM_BASE_URL="https://api.chatanywhere.tech/v1"
export TRUESIM_MODEL="gpt-5.2"
```

`OPENAI_API_KEY` 也可作为 API Key 的备选。

## 输出与 Job 文件

- `output/metrics`：评估 JSON
- `output/conversation`：对话 JSON
- `output/cases`：Showcase 生成的 `.jsonl`
- `output/tool/jobs`：后台任务日志 `*.log` 与元数据 `*.json`

## 说明

- 评测与 ReqElicitGym 行为由现有脚本与配置决定，本工具只负责启动与展示。
- `pre_judgement` 仅用于用户回复生成与注入相关决策；`qa_judgement` 用于最终 strict 统计。
