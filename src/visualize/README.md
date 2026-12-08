# Sensor viewer

Read-only web viewer for G2 sensor data, via CoRobot RemoteEnv (`ws://172.16.27.90:8891`).
It only calls `get_observation()` and never sends actions.

## Run

```bash
python3.12 -m venv .venv
.venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m visualize
```

Open http://127.0.0.1:8080/. Use `--host 0.0.0.0` to allow other machines on the network.

| Option | Default | |
|---|---|---|
| `--robot-host` / `--robot-port` | `172.16.27.90` / `8891` | CoRobot service |
| `--host` / `--port` | `127.0.0.1` / `8080` | web server |
| `--state-hz` | 10 | state polling rate |
| `--image-hz` | 5 | camera refresh rate, 0 disables |

## Page

- Errors and faults (`err_code`, `err_msg`, `faults`)
- Cameras (all non-empty streams; depth shown as grayscale)
- Joints: head, waist, arms, grippers (table + 30 s chart)
- End wrench (force, torque)
- Poses (end, tool, waist, base, tf) as xyz + roll/pitch/yaw
- Base position trajectory
- All state fields (raw values + sparklines)

## API

| Path | |
|---|---|
| `/ws` | pushes `{status, data}` on each new sample |
| `/api/status` | connection status |
| `/api/snapshot` | latest observation without images |
| `/api/camera/{name}` | latest frame (JPEG/PNG) |

One robot connection is shared by all browsers.
