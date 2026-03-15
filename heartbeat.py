"""agent-heartbeat: Lightweight heartbeat monitoring for AI agents.

A minimal Python library that lets any AI agent send heartbeats,
track health status, and auto-recover from failures.

Usage:
    from heartbeat import Heartbeat
    
    hb = Heartbeat(name="my-agent", check_interval=300)
    
    @hb.check
    def check_gpu():
        import torch
        return torch.cuda.is_available()
    
    @hb.on_fail
    def restart_gpu():
        subprocess.run(["nvidia-smi", "-r"])
    
    hb.start()  # runs forever
"""
import time, json, threading, traceback
from dataclasses import dataclass, field, asdict
from typing import Callable, Optional, Dict, List
from pathlib import Path
from datetime import datetime

@dataclass
class HealthCheck:
    name: str
    check_fn: Callable
    on_fail_fn: Optional[Callable] = None
    last_status: bool = True
    last_run: float = 0
    fail_count: int = 0
    
@dataclass
class HeartbeatConfig:
    name: str = "agent"
    check_interval: int = 300      # seconds between checks
    state_file: str = "heartbeat.json"
    max_fails: int = 3             # consecutive fails before on_fail
    log_fn: Optional[Callable] = None  # custom logger

class Heartbeat:
    """Lightweight heartbeat system for AI agents."""
    
    def __init__(self, name: str = "agent", check_interval: int = 300,
                 state_file: str = "heartbeat.json"):
        self.config = HeartbeatConfig(
            name=name, check_interval=check_interval, state_file=state_file
        )
        self.checks: List[HealthCheck] = []
        self.running = False
        self._thread = None
    
    def check(self, fn: Callable) -> Callable:
        """Decorator: register a health check."""
        self.checks.append(HealthCheck(name=fn.__name__, check_fn=fn))
        return fn
    
    def on_fail(self, check_name: str) -> Callable:
        """Decorator: register a failure handler for a check."""
        def decorator(fn):
            for c in self.checks:
                if c.name == check_name:
                    c.on_fail_fn = fn
            return fn
        return decorator
    
    def run_checks(self) -> Dict:
        """Run all checks, return status dict."""
        results = {}
        for check in self.checks:
            try:
                status = check.check_fn()
                check.last_status = bool(status)
                check.last_run = time.time()
                if status:
                    check.fail_count = 0
                else:
                    check.fail_count += 1
            except Exception as e:
                check.last_status = False
                check.fail_count += 1
                results[check.name] = {"status": "error", "error": str(e)}
                continue
            
            results[check.name] = {
                "status": "ok" if check.last_status else "fail",
                "fail_count": check.fail_count
            }
            
            # Trigger on_fail if needed
            if check.fail_count >= self.config.max_fails and check.on_fail_fn:
                try:
                    check.on_fail_fn()
                except:
                    pass
        
        return results
    
    def snapshot(self) -> Dict:
        """Get current state as dict."""
        return {
            "agent": self.config.name,
            "timestamp": datetime.now().isoformat(),
            "uptime_s": time.time() - self._start_time if hasattr(self, '_start_time') else 0,
            "checks": {
                c.name: {
                    "ok": c.last_status,
                    "fails": c.fail_count,
                    "last_run": c.last_run
                }
                for c in self.checks
            }
        }
    
    def save_state(self):
        """Persist state to file."""
        Path(self.config.state_file).write_text(
            json.dumps(self.snapshot(), indent=2)
        )
    
    def _loop(self):
        """Internal heartbeat loop."""
        self._start_time = time.time()
        while self.running:
            self.run_checks()
            self.save_state()
            time.sleep(self.config.check_interval)
    
    def start(self, blocking: bool = False):
        """Start heartbeat. blocking=True runs in foreground."""
        self.running = True
        if blocking:
            self._loop()
        else:
            self._thread = threading.Thread(target=self._loop, daemon=True)
            self._thread.start()
    
    def stop(self):
        """Stop heartbeat."""
        self.running = False
        if self._thread:
            self._thread.join(timeout=5)

# CLI
if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="agent-heartbeat monitor")
    sub = parser.add_subparsers(dest="cmd")
    
    status_p = sub.add_parser("status", help="Show current status")
    status_p.add_argument("--file", default="heartbeat.json")
    
    args = parser.parse_args()
    
    if args.cmd == "status":
        try:
            data = json.loads(Path(args.file).read_text())
            print(f"Agent: {data['agent']}")
            print(f"Last heartbeat: {data['timestamp']}")
            for name, check in data.get('checks', {}).items():
                icon = "✅" if check['ok'] else "❌"
                print(f"  {icon} {name} (fails: {check['fails']})")
        except FileNotFoundError:
            print("No heartbeat file found. Is the agent running?")
    else:
        parser.print_help()
