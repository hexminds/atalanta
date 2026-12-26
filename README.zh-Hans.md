# Atalanta 操作系统

> 本文为 [README.md](README.md) 的中文导览入口；仓库治理与文档以英文为唯一事实源（中文译文镜像位于 `docs/zh-Hans/`）。

Atalanta 是基于 **Matum** 语言与 **Tatum** 汇编/链接工具链构建的 64 位独立操作系统，具备：

- **全栈自研工具链**：16→32→64 位引导链、零第三方运行时的 Freestanding 内核与 KEX 用户态可执行格式；
- **确定性镜像与自动化验证**：内置 `tools/doctor.py` 上游能力探针、32 路并发 Bochs 启动链、串口/显存 Golden 校验与双次构建镜像 SHA-256 逐字节一致检查；
- **纯 Python 3 标准库编排**：零外部脚本依赖，跨环境一键复现。

## 快速开始

```sh
python tools/setup_hooks.py
python tools/doctor.py --strict
python tools/verify.py --fast
python tools/verify.py
```

详细文档导航见 [docs/index.md](docs/index.md) 与 [AGENTS.md](AGENTS.md)。
