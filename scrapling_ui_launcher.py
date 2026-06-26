#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Scrapling UI Launcher - 优化版本 v2
改进点：
- CDP Edge 直接打开前端UI，不再开两个浏览器窗口（UI和CDP共用同一个Edge）
- 自动路径探测
- 智能检测 Edge 调试窗口是否已运行，避免重复启动
- 优雅的信号处理（Ctrl+C 正常退出）
- 端口占用检测
- 更好的日志输出
"""

import atexit
import importlib.util
import logging
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Optional

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s: %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

# ========== 自动探测路径 ==========
def find_app_dir() -> Path:
    """自动查找项目目录"""
    candidates = [
        Path(__file__).parent.resolve(),
        Path.cwd(),
        Path(r"D:\Scrapling-UI-Desktop"),
        Path.home() / "Scrapling-UI-Desktop",
        Path.home() / "Desktop" / "Scrapling-UI-Desktop",
    ]

    for candidate in candidates:
        backend = candidate / "web-ui" / "backend" / "main.py"
        dist = candidate / "web-ui" / "frontend" / "dist" / "index.html"
        if backend.exists() and dist.exists():
            return candidate.resolve()

    return Path(__file__).parent.resolve()


APP_DIR = find_app_dir()
BACKEND = APP_DIR / "web-ui" / "backend" / "main.py"
DIST_DIR = APP_DIR / "web-ui" / "frontend" / "dist"
EDGE_PROFILE_DIR = APP_DIR / "edge-profile"
BACKEND_PORT = 8000
FRONTEND_PORT = 8787
CDP_PORT = 9222
FRONTEND_URL = f"http://127.0.0.1:{FRONTEND_PORT}"


def is_port_in_use(port: int, host: str = '127.0.0.1') -> bool:
    """检查端口是否被占用"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        try:
            s.settimeout(0.5)
            s.connect((host, port))
            return True
        except (ConnectionRefusedError, socket.timeout, OSError):
            return False


def wait_for_port(port: int, host: str = '127.0.0.1', timeout: float = 15.0) -> bool:
    """等待端口可用"""
    start = time.time()
    while time.time() - start < timeout:
        if is_port_in_use(port, host):
            return True
        time.sleep(0.3)
    return False


def find_edge_executable() -> Optional[Path]:
    """查找 Edge 浏览器路径"""
    candidates = [
        Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
        Path(os.environ.get('PROGRAMFILES', '')) / "Microsoft/Edge/Application/msedge.exe",
        Path(os.environ.get('PROGRAMFILES(X86)', '')) / "Microsoft/Edge/Application/msedge.exe",
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def is_cdp_running() -> bool:
    """检查 CDP 调试端口是否已在运行"""
    return is_port_in_use(CDP_PORT)


def open_edge_with_ui(start_url: str = FRONTEND_URL):
    """打开 Edge 调试窗口并直接打开前端UI（CDP和UI共用同一个Edge窗口）"""
    edge = find_edge_executable()
    if not edge:
        logger.error("[×] 未找到 Edge 浏览器！需要登录的网站无法正常工作。")
        logger.error(f"    请手动打开 Edge，添加启动参数：--remote-debugging-port={CDP_PORT}")
        logger.error(f"    然后访问 {start_url}")
        return False

    EDGE_PROFILE_DIR.mkdir(parents=True, exist_ok=True)

    if is_cdp_running():
        logger.info(f"[√] Edge 调试窗口已在端口 {CDP_PORT} 运行")
        # CDP已运行，尝试在现有窗口打开前端URL
        try:
            # 通过CDP在现有浏览器中打开一个新标签页
            import urllib.request
            import json as _json
            # 获取现有页面列表
            req = urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json/list", timeout=2)
            pages = _json.loads(req.read().decode('utf-8'))
            # 检查前端是否已经打开
            ui_opened = False
            for p in pages:
                if p.get('type') == 'page' and start_url in p.get('url', ''):
                    ui_opened = True
                    break
            if not ui_opened:
                # 创建新标签页打开前端
                urllib.request.urlopen(f"http://127.0.0.1:{CDP_PORT}/json/new?{start_url}", timeout=2)
                logger.info(f"[√] 在现有 Edge 窗口中打开前端: {start_url}")
            else:
                logger.info(f"[√] 前端页面已在 Edge 中打开")
            return True
        except Exception as e:
            logger.warning(f"[!] 无法在现有 Edge 中打开前端，请手动访问: {start_url}")
            return True

    # 启动新的 Edge 实例，直接打开前端UI
    try:
        subprocess.Popen([
            str(edge),
            f"--remote-debugging-port={CDP_PORT}",
            f"--user-data-dir={EDGE_PROFILE_DIR}",
            "--no-first-run",
            "--no-default-browser-check",
            "--new-window",
            start_url,
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        logger.info(f"[√] 已启动 Edge 并打开前端: {start_url}")
        time.sleep(2)
        return True
    except Exception as e:
        logger.error(f"[×] 启动 Edge 失败: {e}")
        return False


def load_backend_app():
    """加载后端 FastAPI 应用"""
    sys.path.insert(0, str(APP_DIR))
    spec = importlib.util.spec_from_file_location("scrapling_webui_backend", BACKEND)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    from fastapi.middleware.cors import CORSMiddleware
    # 统一 CORS 配置
    module.app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            f"http://127.0.0.1:{FRONTEND_PORT}",
            f"http://localhost:{FRONTEND_PORT}",
            f"http://127.0.0.1:{CDP_PORT}",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    return module.app


class ServerManager:
    """服务管理器"""
    def __init__(self):
        self.backend_server = None
        self.frontend_server = None
        self._stop_event = threading.Event()

    def run_backend(self):
        try:
            import uvicorn
            app = load_backend_app()
            config = uvicorn.Config(
                app,
                host="127.0.0.1",
                port=BACKEND_PORT,
                log_level="warning",
                access_log=False,
            )
            self.backend_server = uvicorn.Server(config)
            self.backend_server.run()
        except Exception as e:
            logger.error(f"后端服务异常: {e}")
            self._stop_event.set()

    def run_frontend(self):
        try:
            handler = partial(SimpleHTTPRequestHandler, directory=str(DIST_DIR))
            self.frontend_server = ThreadingHTTPServer(("127.0.0.1", FRONTEND_PORT), handler)
            self.frontend_server.serve_forever()
        except Exception as e:
            logger.error(f"前端服务异常: {e}")
            self._stop_event.set()

    def shutdown(self):
        logger.info("正在关闭服务...")
        if self.frontend_server:
            self.frontend_server.shutdown()
        if self.backend_server:
            self.backend_server.should_exit = True
        self._stop_event.set()

    def wait(self):
        try:
            while not self._stop_event.is_set():
                time.sleep(0.5)
        except KeyboardInterrupt:
            pass


def main():
    print()
    print("=" * 60)
    print("       Scrapling UI - 多平台采集助手")
    print("=" * 60)
    print()

    if not BACKEND.exists():
        logger.error(f"后端文件不存在: {BACKEND}")
        sys.exit(1)

    if not (DIST_DIR / "index.html").exists():
        logger.error(f"前端构建文件不存在: {DIST_DIR}")
        logger.error("请先在 frontend 目录运行 npm run build")
        sys.exit(1)

    logger.info(f"[√] 项目目录: {APP_DIR}")

    if is_port_in_use(BACKEND_PORT):
        logger.warning(f"[!] 端口 {BACKEND_PORT} 已被占用，后端可能已在运行")
    if is_port_in_use(FRONTEND_PORT):
        logger.warning(f"[!] 端口 {FRONTEND_PORT} 已被占用，前端可能已在运行")

    print()
    logger.info(f"后端接口: http://127.0.0.1:{BACKEND_PORT}")
    logger.info(f"前端页面: {FRONTEND_URL}")
    logger.info(f"Edge CDP:  http://127.0.0.1:{CDP_PORT}")
    print()

    server_mgr = ServerManager()

    def signal_handler(sig, frame):
        print()
        server_mgr.shutdown()

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    backend_thread = threading.Thread(target=server_mgr.run_backend, daemon=True)
    frontend_thread = threading.Thread(target=server_mgr.run_frontend, daemon=True)
    backend_thread.start()
    frontend_thread.start()

    logger.info("正在启动服务...")
    backend_ok = wait_for_port(BACKEND_PORT, timeout=15)
    frontend_ok = wait_for_port(FRONTEND_PORT, timeout=10)

    if backend_ok:
        logger.info("[√] 后端服务已启动")
    else:
        logger.warning("[!] 后端服务启动超时")
    if frontend_ok:
        logger.info("[√] 前端服务已启动")
    else:
        logger.warning("[!] 前端服务启动超时")

    # 关键：用 CDP Edge 直接打开前端，不再用 webbrowser 开系统默认浏览器
    time.sleep(1)
    open_edge_with_ui(FRONTEND_URL)

    print()
    logger.info("=" * 60)
    logger.info("服务已启动！")
    logger.info("提示：需要登录的网站请直接在当前 Edge 窗口中登录")
    logger.info("      采集时会自动在后台新建标签页，不影响你浏览")
    logger.info("按 Ctrl+C 关闭服务")
    logger.info("=" * 60)
    print()

    try:
        server_mgr.wait()
    except KeyboardInterrupt:
        pass
    finally:
        server_mgr.shutdown()
        logger.info("服务已停止")
        time.sleep(0.5)


@atexit.register
def cleanup():
    try:
        from scrapling.fetchers import StealthyFetcher
        StealthyFetcher.cleanup()
    except Exception:
        pass


if __name__ == "__main__":
    main()
