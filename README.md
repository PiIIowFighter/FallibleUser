# FallibleUser

在 FallibleUser 根目录下运行 `run_FallibleUser.python`，会执行 ReqElicitGym + 消融 Interviewer，并按配置注入「不清晰」用户回答（与 TrueSim2 环境变量名一致）。

## 配置 API 与 Base URL

**解析优先级**（高 → 低）：

1. 命令行参数  
2. **当前终端已设置的环境变量**  
3. `run_FallibleUser.python` 文件顶部的默认常量（`API_KEY`、`BASE_URL`、`MODEL_NAME` 等）

| 项目 | 环境变量 | 命令行 | 说明 |
|------|----------|--------|------|
| API Key | `TRUESIM_API_KEY` 或 `OPENAI_API_KEY` | `--api-key` | 至少配置其一（环境变量或参数或文件内 `API_KEY`） |
| Base URL | `TRUESIM_BASE_URL` | `--base-url` | OpenAI 兼容端点，例如 `https://api.chatanywhere.tech/v1` |
| 模型 | `TRUESIM_MODEL` | `--model` | 未在命令行/环境/文件中提供时会报错，需显式设置 |

其他常用环境变量（与 TrueSim2 一致）：`TRUESIM_TEMPERATURE`、`TRUESIM_MAX_TOKENS`、`TRUESIM_TIMEOUT`。

**PowerShell 示例**（仅当前窗口生效）：

```powershell
$env:TRUESIM_API_KEY = "sk-..."
$env:TRUESIM_BASE_URL = "https://api.chatanywhere.tech/v1"
$env:TRUESIM_MODEL = "gpt-5.1"
```

**Bash / zsh**：

```bash
export TRUESIM_API_KEY=sk-...
export TRUESIM_BASE_URL=https://api.chatanywhere.tech/v1
export TRUESIM_MODEL=gpt-5.1
```

配置好后在 `FallibleUser` 目录下执行下面的命令；也可用 `--api-key` / `--base-url` / `--model` 覆盖环境变量与文件默认值。

## 运行方法

在仓库中进入本目录后执行（`--mode full` 表示跑全部任务；`--unclear-error-level` 控制「不清晰」注入档位：`low` / `medium` / `high`）：

```bash
python run_FallibleUser.python --mode full --unclear-error-level high
```

```bash
python run_FallibleUser.python --mode full --unclear-error-level medium
```

```bash
python run_FallibleUser.python --mode full --unclear-error-level low
```

说明：`low` / `medium` / `high` 三档对应不同的主触发概率与三类错误（slot_omission、specificity_reduction、referential_ambiguity）权重；需更多控制时可查看脚本中的 `--unclear-p-trigger`、`--unclear-weights` 等参数。

## 其他说明

- 默认工作目录为 **FallibleUser 根目录**；依赖与数据路径以脚本内默认为准。  
- 查看全部参数：`python run_FallibleUser.python -h`  
