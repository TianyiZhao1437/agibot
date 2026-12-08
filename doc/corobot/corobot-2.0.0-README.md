# CoRobot

CoRobot是一个机器人大模型应用集成框架，方便与模型（policy）进行集成，可以部署在机器人(或与机器人直连的带显卡的主机)上运行，控制机器人自主完成大模型所支持的任务。

CoRobot基于GDK（genie development kit）实现，抽象出大模型应用的标准接口，支持不同形式的部署方式（函数调用、远程调用、远程服务），方便开源模型和闭源模型的快速集成。

CoRobot还提供了UI界面，方便用户与机器人进行交互，控制任务的初始化、开始和结束。

## 主要特性

- 🚀 **灵活部署方式** - 支持模型以函数调用、远程调用和远程服务的形式接入
- 🤖 **标准化机器人控制接口** - 统一的模型输入输出协议
- 📊 **多模态数据支持** - 支持图像、关节状态的低延时获取和时间戳对齐
- 🎯 **精确运动控制** - 支持多种控制模式（绝对/相对位姿、关节角度）

## 快速开始

### 环境要求

- Python 3.10
- 机器人与部署模型的主机通过网线直连，并设置主机IP为 10.42.0.103，确保主机上可以 ping 10.42.0.101 (机器人IP)

### 安装与运行（概览）

- 机器人环境安装（端侧整包）：参考文档“安装指南”。核心步骤：下载端侧整包、解压、安装服务并重启相关 systemd 服务。
- 4090/服务器端 Conda 环境：创建 `corobot` 环境，升级 `libstdc++` 运行库，安装 `corobot` 与 `corobot-client`（内网镜像或从机器人拉取），初始化配置并安装 GDK。

#### 机器人环境安装（摘要）

```bash
sudo su
cd /home/agi
wget <端侧版本整包链接>
tar -zxvf <端侧版本整包.tar.gz>

sync
./app/bin/install_genie_app_service.sh
systemctl restart genie_app
systemctl restart agibot_perfguard
systemctl restart a2d_mode_switch_server.service
```

#### 服务器/4090 安装（摘要）

```bash
# 1) 创建并激活环境
conda create -n corobot python==3.10.12
conda activate corobot

# 2) 升级 libstdc++ 运行库
conda install -c conda-forge "libstdcxx-ng>=12" "libgcc-ng>=12"

# 3) 安装 corobot（任选其一）
# 3.1 直接从内网拉取whl
pip install <corobot.whl包链接> -i https://pypi.tuna.tsinghua.edu.cn/simple/
# 3.2 从机器人上拉取（推荐，版本随整包）
export PIP_INDEX_URL=https://mirrors.bfsu.edu.cn/pypi/web/simple
curl -sSL http://10.42.0.101:8849/install_corobot.sh | bash -s corobot

# 4) 初始化默认配置并安装 GDK 依赖
corobot_init --force
corobot_install
```

#### 运行

- 启动 Remote Env（默认读取 `~/.cache/agibot/corobot/remote_env.yml`）：

```bash
conda activate corobot
corobot_remote_env
```

- 启动 App 与 GUI（默认读取 `~/.cache/agibot/corobot/app.yml`）：

```bash
conda activate corobot
corobot_app
corobot_gui
```

打开浏览器访问: http://127.0.0.1:7860/

> 详细的安装与使用说明请参见下方“使用说明”链接。

## 使用说明
- [安装指南](./docs/content/installation.md)
- [详细使用说明与集成方式](./docs/content/index.md)

### 项目结构

```
corobot/
├── README.md                    # 项目说明文档
├── pyproject.toml              # Python项目配置文件
├── config/                      # 配置文件目录
│   ├── app_config.yml          # 应用主配置文件（参考）
│   ├── openpi_policy_task_config.yml  # OpenPI策略任务配置
│   ├── service_policytask_config.yml  # 服务策略任务配置
│   ├── replay.yml              # replay配置
│   └── remote_env.yml            # remote_env配置
├── src/                         # 源代码目录
│   └── corobot/                # 核心代码包
│       ├── __init__.py         # 包初始化文件
│       ├── app/                # 应用程序模块
│       │   ├── __init__.py
│       │   ├── app.py          # 主应用程序 - 管理PolicyTask动态加载
│       │   └── gui/            # GUI界面模块
│       │       ├── __init__.py
│       │       └── gui.py      # Gradio Web界面
│       ├── policy_tasks/       # 策略任务模块
│       │   ├── __init__.py
│       │   ├── policy_task_base.py      # PolicyTask基类
│       │   ├── openpi_policy_task.py    # OpenPI策略任务实现
│       │   └── service_policy_task.py   # 服务策略任务实现
│       ├── envs/               # 环境接口模块
│       │   ├── __init__.py
│       │   └── genie_env.py      # G01机器人环境接口
│       ├── protocol/           # 通信协议模块
│       │   ├── __init__.py
│       │   └── protocol_schemas.py  # 协议模式定义
│       ├── transport/          # 通信传输模块
│       │   ├── __init__.py
│       │   └── msgpack_numpy.py     # 消息包序列化
│       └── utils/              # 工具函数模块
│           ├── __init__.py
│           ├── api_decorators.py    # API装饰器
│           ├── dds_setting.py       # DDS环境设置
│           ├── log_setting.py       # 日志配置
│           ├── process_utils.py     # 进程工具
│           ├── singleton.py         # 单例模式
│           └── yaml_utils.py        # YAML工具
```

### 核心模块说明

- **envs**: 提供标准化的机器人环境接口，支持本地和远程部署
- **protocol**: 定义机器人控制的数据模型和通信协议
- **motion_control**: 实现机器人的运动控制逻辑，支持多种控制模式
- **dataloader**: 管理机器人传感器数据和状态信息的加载
- **transport**: 处理网络通信，支持WebSocket和消息压缩
- **app**: 提供Flask应用，支持动态加载PolicyTask
---

**注意**: 请确保在安全环境下使用，并遵循相关安全规范。更多配置文件默认位于 `~/.cache/agibot/corobot/`。
