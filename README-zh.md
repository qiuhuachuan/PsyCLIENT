# PsyCLIENT

### Client Simulation via Conversational Trajectory Modeling for Trainee Practice and Model Evaluation in Mental Health Counseling

**EMNLP 2026 · Main Conference**

https://aclanthology.org/2026.emnlp-main.45.pdf

**PsyCLIENT** 是一个通过对话轨迹建模实现心理咨询来访者模拟的框架。它结合来访者档案、对话历史、逐轮目标行为与参考内容，生成具有背景一致性和多样行为表现的中文咨询互动，支持咨询技能练习、咨询对话合成与自动化咨询系统的交互式评估。

本项目提供 **PsyCLIENT-CP** 中文来访者档案，以及基于 **FastAPI + Vue 3** 的「虚拟来访者咨询练习室」。使用者扮演咨询师，与模拟来访者进行多轮对话。

> 当前网页应用面向本机单用户训练。模拟来访者及其对话用于训练与研究，不构成心理诊断、治疗建议或真实来访者评估结果。

## 虚拟来访者咨询练习室

采用暖白与鼠尾草绿配色的三栏工作台，适配桌面和移动端。前端由 FastAPI 同源托管，Vue **3.5.13** 已放入本地静态目录，**无需 Node.js、前端构建或在线 CDN**。

- **档案浏览：** 检索 120 份来访者档案，查看主诉、职业和完整背景。
- **轨迹选择：** 选择对话行为轨迹，启动演示或模型会话。
- **多轮练习：** 支持中文输入法组合输入；Enter 发送，Shift + Enter 换行。
- **会话管理：** 查看历史记录、结束和恢复练习。
- **笔记记录：** 手动保存；切换会话和导出前自动保存；关闭页面前提示未保存内容。
- **数据导出：** 将笔记、模式、对话和行为标签导出为 JSON。
- **目标行为展示：** 可选择显示预设目标行为，辅助理解练习设置。

## 快速启动

### 1. 获取代码并安装依赖

需要 **Python 3.10 或以上版本**。以下命令适用于 macOS / Linux：

```bash
git clone https://github.com/qiuhuachuan/PsyCLIENT.git
cd PsyCLIENT

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows PowerShell 可使用：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. 启动服务

```bash
python -m uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

- 练习室：[http://127.0.0.1:8000](http://127.0.0.1:8000)
- API 文档：[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)

### 3. 启用模型模式（可选）

在启动服务的终端设置密钥：

```bash
export DEEPSEEK_API_KEY='你的密钥'
python -m uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

Windows PowerShell：

```powershell
$env:DEEPSEEK_API_KEY = '你的密钥'
python -m uvicorn app:app --reload --host 127.0.0.1 --port 8000
```

当前模型模式沿用 `llm_api.py` 中的 `deepseek-flash`；实际可用性取决于所配置接口及账户的模型权限。请求超时为 **45 秒**，不自动重试；调用失败时保留前端输入，不保存半轮对话。

## Docker 一键部署（7007 端口）

先安装并启动 Docker，安装支持 `--wait-timeout` 的 Docker Compose 插件。Ubuntu 等 Linux 系统或 macOS 下，确保已配置的 `DEEPSEEK_API_KEY` 已导出到当前终端环境，然后在项目目录运行：

```bash
./deploy.sh
```

脚本直接读取当前进程继承的系统环境变量，将密钥注入运行容器，不读取项目 `.env` 文件，也不把密钥写入镜像、文件或命令行参数。若变量缺失或为空，会在构建前报错；无需模型时可运行 `./deploy.sh --demo`。

如果刚修改 `~/.bashrc`，请在当前终端执行 `source ~/.bashrc`（配置项需使用 `export DEEPSEEK_API_KEY=...`）；修改 `/etc/environment` 后请重新登录。脚本不会自动加载系统配置文件。若需要通过 `sudo` 部署，可在 sudo 策略允许时运行 `sudo --preserve-env=DEEPSEEK_API_KEY ./deploy.sh`，避免普通 `sudo` 丢弃密钥变量。定时任务或 systemd 部署也需将该变量传入部署进程。

部署成功后访问 [http://localhost:7007](http://localhost:7007)，API 文档位于 [http://localhost:7007/docs](http://localhost:7007/docs)。远程部署时将 `localhost` 替换为服务器地址；宿主机和容器端口均为 **7007**。

脚本会检查 Docker、构建镜像、在后台启动服务，并等待健康检查通过。更新代码或密钥后再次执行 `./deploy.sh` 即可重新部署。容器配置了自动重启，会话数据库保存在宿主机 `out/sessions.sqlite3`，重建容器不会删除数据。请使用同一宿主机用户运行脚本，以保持数据目录权限一致。

```bash
# 以下命令在项目目录执行
docker compose -p psyclient logs -f psyclient  # 查看日志
docker compose -p psyclient ps                # 查看状态
docker compose -p psyclient down              # 停止并移除容器，保留 out/ 数据
```

## 使用流程

1. 浏览或检索档案，选择要练习的模拟来访者。
2. 选择行为轨迹与会话模式，创建练习。
3. 以咨询师身份发送消息，与模拟来访者对话。
4. 按需显示目标行为，并记录练习笔记。
5. 结束练习或之后恢复；导出 JSON 用于个人复盘或经适当设计的研究分析。

## 配置与数据存储

| 配置项             | 默认值                 | 说明                                     |
| ------------------ | ---------------------- | ---------------------------------------- |
| `DEEPSEEK_API_KEY` | 未设置                 | 模型模式所需的服务端密钥；演示模式不需要 |
| `PSYCLIENT_DB`     | `out/sessions.sqlite3` | SQLite 数据库路径                        |

对话、轨迹标签、会话状态和笔记保存在服务端 SQLite 中。浏览器 `localStorage` 仅记录最近打开的会话 ID。数据库文件已加入 `.gitignore`。

## 代码结构

```text
app.py                      # FastAPI 路由、展示字段整理、SQLite 与角色转换
index.htm                   # Vue 单页模板
static/
    app.js                  # 前端状态、交互与 API 调用
    style.css               # 响应式页面样式
    vue.global.prod.js      # 本地 Vue 3.5.13
PsyCLIENT.py                # 来访者档案/轨迹读取、行为选择、提示词与回复生成
llm_api.py                  # DeepSeek 模型接口
client_profile/             # 来访者档案
conv_trajectory/            # 对话行为轨迹
out/
    sessions.sqlite3        # 运行时自动生成的会话数据库
requirements.txt            # Python 依赖
deploy.sh                   # 读取系统环境变量，一键部署到 7007 端口
Dockerfile                  # 应用镜像定义
compose.yaml                # 容器、端口与数据持久化配置
tests/test_app.py           # 接口与适配层测试
```

## 引用

如果本项目对你的研究有帮助，请引用：

```bibtex
@inproceedings{qiu-etal-2026-client,
    title = "Client Simulation via Conversational Trajectory Modeling for Both Trainee Practice and Model Evaluation in Mental Health Counseling",
    author = "Qiu, Huachuan  and
      Chen, Zhaoming  and
      Chen, Yuqian  and
      Xie, Yuan  and
      Lu, Yu  and
      Lan, Zhenzhong",
    editor = "Lee, Hung-Yi  and
      Dev, Sunipa  and
      Li, Junyi Jessy  and
      Elliott, Desmond",
    booktitle = "Proceedings of the 2026 Conference on Empirical Methods in Natural Language Processing",
    month = oct,
    year = "2026",
    address = "Budapest, Hungary",
    publisher = "Association for Computational Linguistics",
    url = "https://aclanthology.org/2026.emnlp-main.45/",
    doi = "10.18653/2026.emnlp-main.45",
    pages = "975--1016",
    ISBN = "979-8-89176-459-0",
    abstract = "LLM-based client simulation provides a scalable approach to novice counselor training, counseling-dialogue synthesis, and interactive evaluation of automated counseling systems. However, existing approaches are limited by insufficient profile diversity, weak behavioral grounding, and the lack of open Chinese-language resources for simulated counseling clients. We propose PsyCLIENT, a framework that conditions simulated-client responses on client profiles, dialogue histories, and conversational trajectories specifying target behaviors and content constraints at each client turn. We also construct PsyCLIENT-CP, a dataset of 120 Chinese client profiles spanning 60 counseling topics. Evaluations involving 24 professional counselors show that PsyCLIENT receives higher ratings of perceived authenticity and training utility than the comparison methods. In a separate source-identification study, PsyCLIENT dialogues were more frequently misclassified as human-client interactions than those generated by the baselines. These results suggest that conversational trajectory modeling can transform static client profiles into behavior-guided, dynamically unfolding counseling interactions."
}
```

## 联系

问题反馈与功能建议请提交至 [GitHub Issues](https://github.com/qiuhuachuan/PsyCLIENT/issues)。

论文相关联系：Huachuan Qiu — [qiuhuachuan@westlake.edu.cn](mailto:qiuhuachuan@westlake.edu.cn)。
