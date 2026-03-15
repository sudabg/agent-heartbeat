# agent-heartbeat 🫀

Lightweight heartbeat monitoring for AI agents. Zero dependencies. Under 200 lines.

## Install

```bash
pip install agent-heartbeat
```

## Usage

```python
from heartbeat import Heartbeat

hb = Heartbeat(name="my-agent", check_interval=300)

@hb.check
def gpu_available():
    import torch
    return torch.cuda.is_available()

@hb.on_fail("gpu_available")
def restart_gpu():
    import subprocess
    subprocess.run(["nvidia-smi", "-r"])

hb.start()  # non-blocking, runs in background
```

## Features

- **Zero dependencies** — pure Python stdlib
- **Decorator API** — register checks with `@hb.check`
- **Auto-recovery** — trigger handlers on repeated failures
- **State persistence** — JSON snapshot for dashboard integration
- **CLI status check** — `agent-heartbeat status`

## Why?

AI agents run autonomously for hours/days. Things break silently. This library gives you:
- Health checks that run on a schedule
- Auto-recovery when things fail
- A status file you can monitor externally

Inspired by [Karpathy's autoresearch](https://github.com/karpathy/autoresearch) crash detection pattern.

## License

MIT
