---
lang: python
scope: reference
id: env
---

# GDK Env 接口文档（Python）

## 概述

Env（环境）模块为 G02 机器人提供统一的观测与控制接口，适用于强化学习、VLA、遥操作等需要对机器人进行 step(action) → observation 式交互的场景。Env 将相机图像、机器人状态、TF 等数据聚合为统一的 `dict` 格式观测，并支持通过 `dict` 格式动作执行轨迹控制。

## 接口说明

### Env 类

该类封装了观测获取、轨迹执行与参考系设置等功能。

#### 1. 构造函数

- **无参构造**：`Env()`

  - 使用默认相机组（所有可用相机）

- **指定相机类型**：`Env(camera_types: list[CameraType])`

  - **参数**：

| 参数名         | 类型                  | 描述                                           |
| :------------- | :-------------------- | :--------------------------------------------- |
| `camera_types` | `list[CameraType]`    | 相机类型列表；空列表表示使用默认相机组         |

- **返回值**：`Env` 实例

- **示例**：

  ```python
  import agibot_gdk
  import time

  if agibot_gdk.gdk_init() != agibot_gdk.GDKRes.kSuccess:
      print("GDK初始化失败")
      exit(1)

  # 使用默认相机
  env = agibot_gdk.Env()

  # 或指定相机类型
  # env = agibot_gdk.Env(camera_types=[
  #     agibot_gdk.CameraType.kHeadColor,
  #     agibot_gdk.CameraType.kHandLeftColor,
  #     agibot_gdk.CameraType.kHandRightColor,
  # ])

  agibot_gdk.gdk_release()
  ```

#### 2. `get_observation(include_images, include_states)`

- **功能**：获取最新观测数据，返回 `dict` 格式
- **参数**：

| 参数名            | 类型  | 默认值 | 描述                         |
| :---------------- | :---- | :----- | :--------------------------- |
| `include_images`  | `bool` | `True` | 是否包含相机图像             |
| `include_states`  | `bool` | `True` | 是否包含机器人关节与状态数据 |

- **返回值**：`dict`，观测数据结构如下

**观测 dict 顶层字段**：

| 字段名             | 类型              | 描述                   |
| :----------------- | :---------------- | :--------------------- |
| `protocol_version` | `str`             | 协议版本，如 "1.1.2"   |
| `timestamps`       | `dict[str, int]`  | 各传感器时间戳（纳秒） |
| `images`           | `dict`            | 图像数据，见下表       |
| `states`           | `dict`            | 机器人状态，见下表     |

**images 子结构**（各键为可选，相机未开启时该键不存在）：

| 键名 | 类型 | 描述 |
| :--- | :--- | :--- |
| `head` | `dict` | 头部彩色相机 |
| `head_depth` | `dict` | 头部深度相机 |
| `hand_left` | `dict` | 左手相机 |
| `hand_right` | `dict` | 右手相机 |
| `head_left_fisheye` | `dict` | 头部左鱼眼 |
| `head_right_fisheye` | `dict` | 头部右鱼眼 |
| … | … | 其他相机键 |

**单个图像 dict 结构**：

| 字段名        | 类型    | 描述                     |
| :------------ | :------ | :----------------------- |
| `encoding`   | `str`   | 编码格式（如 "JPEG"）     |
| `color_format` | `str` | 颜色格式（如 "RGB"）     |
| `width`      | `int`   | 图像宽度                 |
| `height`     | `int`   | 图像高度                 |
| `image_data` | `bytes` | 图像原始字节数据         |

**states 子结构**（各键为可选，未获取到数据时该键不存在）：

**关节位置**

| 键名 | 类型 | 描述 |
| :--- | :--- | :--- |
| `head_joint_states` | `list[float]` | 头部关节角（弧度） |
| `arm_joint_states` | `list[float]` | 双臂关节角（弧度），左右臂拼接 |
| `waist_joint_states` | `list[float]` | 腰部关节角（弧度） |
| `gripper_states` | `list[float]` | 夹爪状态 |
| `hand_joint_states` | `list[float]` | 灵巧手关节角（弧度） |
| `effector_states` | `list[float]` | 末端执行器状态 |

**关节速度 / 模式 / 力矩**

| 键名 | 类型 | 描述 |
| :--- | :--- | :--- |
| `arm_velocity` | `list[float]` | 双臂关节速度（弧度/秒） |
| `arm_mode` | `list[int]` | 双臂关节控制模式 |
| `arm_effort` | `list[float]` | 双臂关节力矩（牛顿·米） |
| `head_velocity` | `list[float]` | 头部关节速度 |
| `head_mode` | `list[int]` | 头部关节模式 |
| `head_effort` | `list[float]` | 头部关节力矩 |
| `waist_velocity` | `list[float]` | 腰部关节速度 |
| `waist_mode` | `list[int]` | 腰部关节模式 |
| `waist_effort` | `list[float]` | 腰部关节力矩 |
| `motor_velocity` | `list[float]` | 全身电机速度（旧版，已逐步废弃） |
| `motor_mode` | `list[int]` | 全身电机模式 |
| `motor_effort` | `list[float]` | 全身电机力矩 |

**末端位姿（结构化格式）**

末端执行器位姿、六维力、六维速度均包含 `arm_base_link`（相对于机械臂基座）和 `base_link`（相对于机器人基座）两个参考系版本，每个版本下有 `left_arm` / `right_arm` 两个方向。

| 键名 | 类型 | 描述 |
| :--- | :--- | :--- |
| `end_pose` | `dict` | 末端执行器位姿 |
| `end_wrench` | `dict` | 末端执行器六维力 |
| `end_twist` | `dict` | 末端执行器六维速度 |
| `tool_pose` | `dict` | 工具坐标系位姿 |
| `tool_wrench` | `dict` | 工具坐标系六维力 |
| `tool_twist` | `dict` | 工具坐标系六维速度 |
| `waist_pose` | `dict` | 腰部位姿 |

以 `end_pose` 为例，结构如下（`end_wrench` / `end_twist` 等结构相同）：

```python
obs["states"]["end_pose"] = {
    "arm_base_link": {           # 相对于机械臂基座
        "left_arm":  {"position": [x, y, z], "orientation": [qx, qy, qz, qw]},
        "right_arm": {"position": [x, y, z], "orientation": [qx, qy, qz, qw]},
    },
    "base_link": {               # 相对于机器人基座
        "left_arm":  {"position": [x, y, z], "orientation": [qx, qy, qz, qw]},
        "right_arm": {"position": [x, y, z], "orientation": [qx, qy, qz, qw]},
    },
}
```

`end_wrench` 中每个方向为 `{"force": [fx, fy, fz], "torque": [tx, ty, tz]}`；
`end_twist` 中每个方向为 `{"linear": [vx, vy, vz], "angular": [wx, wy, wz]}`；
`waist_pose` 直接为 `{"position": [x, y, z], "orientation": [qx, qy, qz, qw]}`。

**TF**

| 键名 | 类型 | 描述 |
| :--- | :--- | :--- |
| `tf` | `dict[str, dict]` | 坐标变换树，键为子坐标系名称（`child_frame_id`） |

每条 TF 数据结构：

```python
obs["states"]["tf"]["some_frame"] = {
    "timestamp_ns": 1234567890,
    "frame_id": "base_link",
    "child_frame_id": "some_frame",
    "position": [x, y, z],
    "orientation": [qx, qy, qz, qw],
}
```

**触觉传感器（末端力传感器阵列）**

| 键名 | 类型 | 描述 |
| :--- | :--- | :--- |
| `left_ee_force` | `dict` | 左末端触觉传感器阵列 |
| `right_ee_force` | `dict` | 右末端触觉传感器阵列 |

```python
obs["states"]["left_ee_force"] = {
    "controlled": False,          # 是否处于力控模式
    "sensors": {
        "sensor_name": {
            "rows": 4,
            "cols": 4,
            "resolution_x": 0.005,    # X 方向分辨率（米）
            "resolution_y": 0.005,    # Y 方向分辨率（米）
            "normal_force":  [...],   # 法向力，长度 rows×cols（牛顿）
            "shear_force_x": [...],   # 切向力 X，长度 rows×cols
            "shear_force_y": [...],   # 切向力 Y，长度 rows×cols
            "contact": [...],         # 接触状态（1=接触），长度 rows×cols
            "valid":   [...],         # 数据有效性标记，长度 rows×cols
            "err_code": 0,            # 错误码，0 表示正常
        }
    }
}
```

**机器人位姿与状态**

| 键名 | 类型 | 描述 |
| :--- | :--- | :--- |
| `robot_position` | `list[float]` | 机器人底盘全局位置 [x, y, z]（米） |
| `robot_orientation` | `list[float]` | 机器人底盘全局姿态 [qx, qy, qz, qw] |
| `copilot_state` | `str` | copilot 状态描述字符串 |
| `copilot_reward` | `str` | copilot reward 信息 |
| `joint_current_values` | `list[float]` | 关节电流值 |

**电机错误状态**

| 键名 | 类型 | 描述 |
| :--- | :--- | :--- |
| `end_mode` | `list[int]` | 末端控制模式 |
| `err_code` | `list[int]` | 各关节错误码，0 表示正常 |
| `err_msg` | `list[str]` | 各关节错误描述 |

**已弃用字段**

| 键名 | 描述 |
| :--- | :--- |
| `end_wrench_states` | 原始 12 维六维力，已被 `end_wrench` 替代 |
| `end_velocity` | 原始 12 维末端速度，已被 `end_twist` 替代 |

- **示例**：

  ```python
  import os
  import agibot_gdk
  import time

  if agibot_gdk.gdk_init() != agibot_gdk.GDKRes.kSuccess:
      print("GDK初始化失败")
      exit(1)

  env = agibot_gdk.Env()

  # 获取完整观测
  obs = env.get_observation()
  print(f"协议版本: {obs['protocol_version']}")
  print(f"时间戳: {obs['timestamps']}")

  # 将图像保存到当前路径
  for name, img in obs.get("images", {}).items():
      if img and img.get("image_data"):
          enc = img.get("encoding", "").upper()
          ext = "jpg" if enc in ("JPEG", "JPG") else "png" if enc == "PNG" else "bin"
          path = os.path.join(os.getcwd(), f"{name}.{ext}")
          with open(path, "wb") as f:
              f.write(img["image_data"])
          print(f"已保存: {path}")

  # 仅获取状态，不包含图像（节省带宽）
  obs_states_only = env.get_observation(include_images=False, include_states=True)

  # 打印观测（obs 为纯 dict，可直接 print）
  print(obs_states_only)

  agibot_gdk.gdk_release()
  ```

#### 3. `execute_trajectory(action)`

- **功能**：执行轨迹动作
- **参数**：

| 参数名  | 类型  | 描述                           |
| :------ | :---- | :----------------------------- |
| `action` | `dict` | 轨迹动作，结构与 Action 协议对应 |

**action dict 结构**（各键为可选）：

| 键名                       | 类型       | 描述                  |
| :------------------------- | :--------- | :-------------------- |
| `trajectory_reference_time`| `float`    | 从当前位置执行轨迹的参考时间（秒） |
| `left_arm`                 | `dict`     | 左臂控制，见下表       |
| `right_arm`                | `dict`     | 右臂控制               |
| `head`                     | `list[list[float]]` | 头部关节轨迹 |
| `waist`                    | `dict`     | 腰部控制               |
| `left_effector`            | `list[list[float]]` | 左末端执行器  |
| `right_effector`           | `list[list[float]]` | 右末端执行器 |
| `frame_id`                 | `str`      | 指定目标坐标系；不填写时默认为 `base_link` |

> **安全提示：**`trajectory_reference_time` 表示从机器人当前位置执行该轨迹所使用的时间。当轨迹较长时，应适当增大该值；如果设置过小，机器人可能以过快速度执行轨迹，存在碰撞风险。

**左臂/右臂控制 dict**（`left_arm` / `right_arm`）：

| 键名   | 类型       | 描述                     |
| :----- | :--------- | :----------------------- |
| `kind` | `str`      | 控制类型，如 `EEF_ABS`、`JOINT_ABS` |
| `values` | `list[list[float]]` | 控制值序列         |

- `JOINT_ABS` 表示绝对关节角控制，`values` 中的每一项为一组关节角。
- `EEF_ABS` 表示绝对末端位姿控制，`values` 中的每一项按 `[x, y, z, qx, qy, qz, qw]` 排列；前 3 项为末端位置，后 4 项为 `xyzw` 顺序的四元数。该模式仅手部控制支持（对应 `left_arm` / `right_arm`）。

**腰部控制 dict**（`waist`）：

| 键名   | 类型       | 描述                     |
| :----- | :--------- | :----------------------- |
| `kind` | `str`      | 控制类型，如 "ABS_POSE"、"ABS_JOINT" |
| `values` | `list[list[float]]` | 控制值序列         |

> `EEF_ABS` 仅手部控制支持，腰部不支持该模式。

- **返回值**：无，失败时抛出 `std::runtime_error`

- **示例**：

  ```python
  import agibot_gdk
  import time

  if agibot_gdk.gdk_init() != agibot_gdk.GDKRes.kSuccess:
      print("GDK初始化失败")
      exit(1)

  env = agibot_gdk.Env()

  # 构造轨迹动作（双臂关节空间控制）
  action = {
      "trajectory_reference_time": 1.0,
      "left_arm": {
          "kind": "JOINT_ABS",
          "values": [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]]  # 左臂 7 关节
      },
      "right_arm": {
          "kind": "JOINT_ABS",
          "values": [[0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]]  # 右臂 7 关节
      }
  }

  try:
      env.execute_trajectory(action)
      print("轨迹执行成功")
  except Exception as e:
      print(f"轨迹执行失败: {e}")

  agibot_gdk.gdk_release()
  ```

#### 4. `set_reference_frame_poses(l_reference_frame_name, r_reference_frame_name, l_qx, l_qy, l_qz, l_qw, r_qx, r_qy, r_qz, r_qw)`

- **功能**：设置左右末端执行器参考坐标系名称及姿态（四元数 x,y,z,w），用于后续解算
- **参数**：

| 参数名 | 类型   | 描述                     |
| :----- | :----- | :----------------------- |
| `l_reference_frame_name` | `str` | 左臂参考坐标系名称     |
| `r_reference_frame_name` | `str` | 右臂参考坐标系名称     |
| `l_qx` | `float`| 左末端参考系四元数 x    |
| `l_qy` | `float`| 左末端参考系四元数 y    |
| `l_qz` | `float`| 左末端参考系四元数 z    |
| `l_qw` | `float`| 左末端参考系四元数 w    |
| `r_qx` | `float`| 右末端参考系四元数 x    |
| `r_qy` | `float`| 右末端参考系四元数 y    |
| `r_qz` | `float`| 右末端参考系四元数 z    |
| `r_qw` | `float`| 右末端参考系四元数 w    |

- **返回值**：无，失败时抛出 `std::runtime_error`

- **示例**：

  ```python
  import agibot_gdk
  import time

  if agibot_gdk.gdk_init() != agibot_gdk.GDKRes.kSuccess:
      print("GDK初始化失败")
      exit(1)

  env = agibot_gdk.Env()

  # 设置左右末端参考系名称及姿态（单位四元数示例）
  try:
      env.set_reference_frame_poses("arm_l_link3", "arm_r_link3",
                                    0.0, 0.0, 0.0, 1.0,
                                    0.0, 0.0, 0.0, 1.0)
      print("参考系设置成功")
  except Exception as e:
      print(f"参考系设置失败: {e}")

  agibot_gdk.gdk_release()
  ```

## 使用注意事项

1. **GDK 初始化**：使用 Env 前必须先调用 `gdk_init()` 初始化 GDK 系统
2. **GDK 释放**：程序结束前必须调用 `gdk_release()` 释放资源
3. **观测格式**：`get_observation` 返回纯 Python `dict`，可直接 `print(obs)` 或序列化为 JSON
4. **动作格式**：`execute_trajectory` 接受 `dict`，与 CoRobot 协议 Action 结构一致
5. **可选字段**：观测与动作中的各字段均为可选，未提供的键不会出现在 dict 中

## 应用场景

- **强化学习**：作为 Gym-like 环境的 step 接口
- **算法验证**：快速搭建 obs–action 闭环测试
