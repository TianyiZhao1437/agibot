这是智元机器人项目，本项目将在该机器人和智元平台上做二次开发。

# 1. 机器人基本信息

智元机器人g2

- 内网ip账号：agi@172.16.27.90

- 密码：见本地 .env.local（不入库），或询问开发者

# 2. 文档

doc下有一些官方文档。gsa为官方仿真平台，coding agent如果要使用gsa，请告知开发者。

# 3. 开发服务器

除了机器人外，cpu开发服务器可用于改机器人开发和代码部署

- 内网账号：ubuntu@172.16.60.29

- 密码：见本地 .env.local（不入库），或询问开发者

- 代码路径：/home/ubuntu/tianyi

# 4. 开发规则

- 除了本文档（README.md）和doc下的官方文档，本项目中所有文档和代码均用英文。文档撰写要求简洁明了

- coding agent 在烧录、控制机器人动作、在机器人上运行代码前，必须征得开发者的同意，以避免安全事故

- 本项目处于起步阶段，每次迭代均按较小且安全的步骤进行，不得直接运行未经仿真验证的激进代码。

# 5. CoRobot

CoRobot是智元基于GDK的模型接入框架。资料在doc/corobot下。

- GDK只能在10.42.1.x网段使用，cpu服务器通过wifi连不上。

- CoRobot的remote模式：机器人上运行remote_env，通过GDK读取数据、执行动作，对外开放8766端口。远程机器用corobot_client连接该端口。

- 配置文件：~/.cache/agibot/corobot/remote_env.yml。motion_controller.enabled设为false时只读数据，不执行动作。

```
机器人                                   cpu服务器
GDK <──本机──> remote_env(:8766) <──wifi──> corobot_client + 模型

流程：读取观测 → 模型计算动作 → 发送动作 → 循环
```
