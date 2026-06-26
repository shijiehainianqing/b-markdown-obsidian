"""
Video2Obsidian - B站视频自动转录并生成Obsidian笔记
使用Edge App模式创建本地窗口，Ctrl+Q 呼出/隐藏，置顶显示
"""
import os
import sys

# ============ 禁用SSL验证（必须在所有网络库导入之前设置）============
os.environ['HF_HUB_DISABLE_SSL_VERIFY'] = '1'
os.environ['PYTHONHTTPSVERIFY'] = '0'
os.environ['CURL_CA_BUNDLE'] = ''
os.environ['REQUESTS_CA_BUNDLE'] = ''
os.environ['SSL_CERT_FILE'] = ''
os.environ['SSL_CERT_DIR'] = ''

import ssl
ssl._create_default_https_context = ssl._create_unverified_context

# 禁用urllib3的SSL警告
try:
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
except:
    pass

# 禁用requests的SSL验证
try:
    import requests
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry
    # 后续创建session时会设置verify=False
except:
    pass

# ============ 常规导入 ============
import json
import re
import time
import ctypes
import threading
import subprocess
import tempfile
import webbrowser
import shutil
from datetime import datetime
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
import urllib.parse

# ============ Win32 API ============
import win32api
import win32con
import win32gui

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# 定义函数原型
from ctypes import wintypes

# 通用句柄类型
HWND = ctypes.c_void_p
HINSTANCE = ctypes.c_void_p
HICON = ctypes.c_void_p
HCURSOR = ctypes.c_void_p
HBRUSH = ctypes.c_void_p
HMENU = ctypes.c_void_p
HMODULE = ctypes.c_void_p
ATOM = ctypes.c_ushort
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_long, HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM)

# RegisterHotKey
user32.RegisterHotKey.argtypes = [HWND, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
user32.RegisterHotKey.restype = wintypes.BOOL
# UnregisterHotKey
user32.UnregisterHotKey.argtypes = [HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
# RegisterClassExW
class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint),
        ("style", ctypes.c_uint),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", HINSTANCE),
        ("hIcon", HICON),
        ("hCursor", HCURSOR),
        ("hbrBackground", HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
        ("hIconSm", HICON),
    ]
user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.RegisterClassExW.restype = ATOM
# UnregisterClassW
user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, HINSTANCE]
user32.UnregisterClassW.restype = wintypes.BOOL
# CreateWindowExW
user32.CreateWindowExW.argtypes = [
    ctypes.c_ulong, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_ulong,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    HWND, HMENU, HINSTANCE, ctypes.c_void_p
]
user32.CreateWindowExW.restype = HWND
# DefWindowProcW
user32.DefWindowProcW.argtypes = [HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = ctypes.c_long
# GetMessageW
class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", HWND),
        ("message", ctypes.c_uint),
        ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM),
        ("time", wintypes.DWORD),
        ("pt", wintypes.POINT),
    ]
user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), HWND, ctypes.c_uint, ctypes.c_uint]
user32.GetMessageW.restype = wintypes.BOOL
# TranslateMessage / DispatchMessageW
user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
user32.TranslateMessage.restype = wintypes.BOOL
user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
user32.DispatchMessageW.restype = ctypes.c_long
# PostQuitMessage
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.PostQuitMessage.restype = None
# GetModuleHandleW
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = HMODULE
# GetLastError
kernel32.GetLastError.argtypes = []
kernel32.GetLastError.restype = ctypes.c_ulong

# Window functions
user32.ShowWindow.argtypes = [HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = [HWND, HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint]
user32.SetWindowPos.restype = wintypes.BOOL
user32.IsWindow.argtypes = [HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.GetWindowTextLengthW.argtypes = [HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
# EnumWindows
user32.EnumWindows.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
user32.EnumWindows.restype = wintypes.BOOL
# DestroyWindow
user32.DestroyWindow.argtypes = [HWND]
user32.DestroyWindow.restype = wintypes.BOOL

SW_HIDE = 0
SW_SHOW = 5
SW_RESTORE = 9
HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
SWP_NOMOVE = 0x0002
SWP_NOSIZE = 0x0001
SWP_NOACTIVATE = 0x0010
SWP_SHOWWINDOW = 0x0040

WM_HOTKEY = 0x0312
WM_DESTROY = 0x0002
WM_CLOSE = 0x0010

# 虚拟键码
VK_KEY_MAP = {
    '0': 0x30, '1': 0x31, '2': 0x32, '3': 0x33, '4': 0x34,
    '5': 0x35, '6': 0x36, '7': 0x37, '8': 0x38, '9': 0x39,
    'a': 0x41, 'b': 0x42, 'c': 0x43, 'd': 0x44, 'e': 0x45,
    'f': 0x46, 'g': 0x47, 'h': 0x48, 'i': 0x49, 'j': 0x4A,
    'k': 0x4B, 'l': 0x4C, 'm': 0x4D, 'n': 0x4E, 'o': 0x4F,
    'p': 0x50, 'q': 0x51, 'r': 0x52, 's': 0x53, 't': 0x54,
    'u': 0x55, 'v': 0x56, 'w': 0x57, 'x': 0x58, 'y': 0x59,
    'z': 0x5A,
    'f1': 0x70, 'f2': 0x71, 'f3': 0x72, 'f4': 0x73, 'f5': 0x74,
    'f6': 0x75, 'f7': 0x76, 'f8': 0x77, 'f9': 0x78, 'f10': 0x79,
    'f11': 0x7A, 'f12': 0x7B,
    'space': 0x20, 'enter': 0x0D, 'tab': 0x09, 'esc': 0x1B,
}

MOD_MAP = {
    'ctrl': win32con.MOD_CONTROL,
    'control': win32con.MOD_CONTROL,
    'alt': win32con.MOD_ALT,
    'shift': win32con.MOD_SHIFT,
    'win': win32con.MOD_WIN,
    'super': win32con.MOD_WIN,
    'cmd': win32con.MOD_WIN,
}

_hotkey_id = 1
EDGE_HWND = None  # 保存Edge窗口句柄

def parse_hotkey(hotkey_str):
    """解析热键字符串为(modifiers, vk)元组"""
    parts = hotkey_str.lower().split('+')
    mod = 0
    vk = 0
    for p in parts:
        p = p.strip()
        if p in MOD_MAP:
            mod |= MOD_MAP[p]
        elif p in VK_KEY_MAP:
            vk = VK_KEY_MAP[p]
    mod |= win32con.MOD_NOREPEAT
    return mod, vk

def find_window_by_title_part(partial_titles):
    """查找包含指定标题的窗口句柄（包括隐藏窗口，枚举所有顶级窗口）"""
    if isinstance(partial_titles, str):
        partial_titles = [partial_titles]
    result = []
    def callback(hwnd, _):
        # 枚举所有顶级窗口，不管是否可见（隐藏窗口也要能找到）
        if not user32.IsWindow(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length > 0:
            buf = ctypes.create_unicode_buffer(length + 1)
            user32.GetWindowTextW(hwnd, buf, length + 1)
            title = buf.value
            if title:
                for pt in partial_titles:
                    if pt.lower() in title.lower():
                        result.append(hwnd)
                        break
        return True
    EnumWindowsProc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    user32.EnumWindows(EnumWindowsProc(callback), None)
    return result

def set_window_topmost(hwnd):
    """设置窗口置顶"""
    user32.SetWindowPos(hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE)

def show_window(hwnd):
    """显示窗口并置顶"""
    user32.ShowWindow(hwnd, SW_RESTORE)
    user32.SetForegroundWindow(hwnd)
    set_window_topmost(hwnd)

def hide_window(hwnd):
    """隐藏窗口"""
    user32.ShowWindow(hwnd, SW_HIDE)

# ============ 路径与配置 ============
APP_DIR = Path(__file__).parent.resolve()
CONFIG_PATH = APP_DIR / "config.json"
LOG_LOCK = threading.Lock()
LOGS = []
STATUS = {"state": "idle", "message": "就绪", "progress": 0}

def load_config():
    with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
        return json.load(f)

def save_config(cfg):
    with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
        json.dump(cfg, f, ensure_ascii=False, indent=4)

def setup_cuda(cfg):
    nvidia_base = cfg.get('nvidia_cuda_path', '')
    if nvidia_base and os.path.isdir(nvidia_base):
        for subdir in ['cublas\\bin', 'cudnn\\bin', 'cuda_runtime\\bin', 'cublas\\lib']:
            p = os.path.join(nvidia_base, subdir)
            if os.path.isdir(p) and p not in os.environ['PATH']:
                os.environ['PATH'] = p + os.pathsep + os.environ['PATH']
    ffmpeg_path = cfg.get('ffmpeg_path', '')
    if ffmpeg_path:
        ffmpeg_dir = os.path.dirname(ffmpeg_path)
        if os.path.isdir(ffmpeg_dir) and ffmpeg_dir not in os.environ['PATH']:
            os.environ['PATH'] = ffmpeg_dir + os.pathsep + os.environ['PATH']

def setup_ssl():
    ssl._create_default_https_context = ssl._create_unverified_context

def add_log(msg):
    with LOG_LOCK:
        ts = datetime.now().strftime('%H:%M:%S')
        LOGS.append(f"[{ts}] {msg}")
        if len(LOGS) > 500:
            LOGS.pop(0)
    print(f"[V2O] {msg}", flush=True)

def set_status(state, message="", progress=0):
    STATUS["state"] = state
    STATUS["message"] = message or state
    STATUS["progress"] = progress
    add_log(f"[{state}] {message}")

# ============ 开机自启 ============
def set_autostart(enable=True):
    """设置/取消开机自启"""
    import sys
    startup_folder = os.path.join(os.environ['APPDATA'], r'Microsoft\Windows\Start Menu\Programs\Startup')
    shortcut_path = os.path.join(startup_folder, 'Video2Obsidian.lnk')
    vbs_path = APP_DIR / "silent_start.vbs"
    bat_path = APP_DIR / "start.bat"
    
    if enable:
        # 创建VBS静默启动脚本（使用英文路径，避免中文问题）
        vbs_content = f'''Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = "{APP_DIR}"
WshShell.Run chr(34) & "{bat_path}" & chr(34), 0, False
'''
        with open(vbs_path, 'w', encoding='utf-8') as f:
            f.write(vbs_content)
        
        # 创建bat启动脚本
        bat_content = f'''@echo off
chcp 65001 >nul
cd /d "{APP_DIR}"
set NVIDIA_BASE=c:\\users\\acer\\appdata\\roaming\\trae solo cn\\modulardata\\ai-agent\\vm\\tools\\python\\Lib\\site-packages\\nvidia
set PATH=%NVIDIA_BASE%\\cublas\\bin;%NVIDIA_BASE%\\cudnn\\bin;%NVIDIA_BASE%\\cuda_runtime\\bin;%PATH%
set HF_HUB_DISABLE_SSL_VERIFY=1
set PYTHONHTTPSVERIFY=0
"{sys.executable}" "{APP_DIR}\\video2obsidian.py" --hidden
'''
        with open(bat_path, 'w', encoding='utf-8') as f:
            f.write(bat_content)
        
        # 创建快捷方式到启动文件夹
        try:
            import pythoncom
            from win32com.client import Dispatch
            shell = Dispatch('WScript.Shell')
            shortcut = shell.CreateShortCut(shortcut_path)
            shortcut.TargetPath = str(vbs_path)
            shortcut.WorkingDirectory = str(APP_DIR)
            shortcut.WindowStyle = 7
            shortcut.Save()
            add_log(f"开机自启已设置: {shortcut_path}")
        except:
            # 备用：直接复制vbs到启动文件夹
            try:
                shutil.copy2(vbs_path, os.path.join(startup_folder, 'Video2Obsidian.vbs'))
                add_log(f"开机自启已设置(VBS方式)")
            except Exception as e:
                add_log(f"设置开机自启失败: {e}")
    else:
        # 删除自启（包括旧的中文文件名）
        old_vbs = APP_DIR / "静默启动.vbs"
        old_bat = APP_DIR / "启动Video2Obsidian.bat"
        for p in [shortcut_path, os.path.join(startup_folder, 'Video2Obsidian.vbs'),
                  str(vbs_path), str(bat_path), str(old_vbs), str(old_bat)]:
            try:
                if os.path.exists(p): os.remove(p)
            except: pass
        add_log("开机自启已取消")

# ============ 音频下载 ============
def is_bilibili_url(url):
    return 'bilibili.com' in url or 'b23.tv' in url

def extract_bvid(url):
    m = re.search(r'(BV[a-zA-Z0-9]+)', url)
    return m.group(1) if m else None

# ============ 转录模块 ============
def transcribe_audio(audio_path, cfg):
    from faster_whisper import WhisperModel
    
    model_size = cfg.get('whisper_model', 'small')
    device = cfg.get('device', 'cuda')
    compute_type = cfg.get('compute_type', 'float16')
    language = cfg.get('language', 'zh')
    
    set_status("loading", f"加载faster-whisper {model_size}模型...", 35)
    add_log(f"加载模型: {model_size} ({device}/{compute_type})")
    t_load = time.time()
    
    model = None
    # 优先使用本地模型（避免SSL问题）
    try:
        model = WhisperModel(model_size, device=device, compute_type=compute_type, local_files_only=True)
        add_log("使用本地缓存模型加载成功")
    except Exception as e1:
        add_log(f"本地模型加载失败({str(e1)[:60]})，尝试下载...")
        try:
            model = WhisperModel(model_size, device=device, compute_type=compute_type)
        except Exception as e2:
            add_log(f"GPU模式加载失败({str(e2)[:80]})，切换到CPU模式...")
            set_status("loading", "加载模型(CPU模式)...", 35)
            try:
                model = WhisperModel(model_size, device='cpu', compute_type='int8', local_files_only=True)
            except:
                model = WhisperModel(model_size, device='cpu', compute_type='int8')
    
    add_log(f"模型加载完成 ({time.time()-t_load:.1f}s)")
    set_status("transcribing", "开始转录...", 40)
    
    t0 = time.time()
    segments, info = model.transcribe(
        audio_path, language=language, beam_size=5,
        vad_filter=True, vad_parameters=dict(min_silence_duration_ms=500)
    )
    
    duration = info.duration
    add_log(f"语言: {info.language}, 时长: {duration/60:.1f}分钟")
    
    texts = []
    srts = []
    idx = 0
    last_pct = -1
    
    for seg in segments:
        idx += 1
        t = seg.text.strip()
        if not t:
            continue
        texts.append(t)
        srts.append(f"{idx}\n{ts_format(seg.start)} --> {ts_format(seg.end)}\n{t}\n")
        pct = int(seg.end / duration * 100) if duration > 0 else 0
        if pct != last_pct and pct % 3 == 0:
            last_pct = pct
            el = time.time() - t0
            eta = el / (pct / 100) - el if pct > 0 else 0
            set_status("transcribing", 
                      f"转录进度: {pct}% ({seg.start:.0f}s/{duration:.0f}s) 剩余约{eta/60:.0f}分钟", 
                      40 + pct*0.55)
    
    total_min = (time.time() - t0) / 60
    add_log(f"转录完成! 耗时{total_min:.1f}分钟，共{idx}段")
    
    return "\n".join(texts), "\n".join(srts), duration/60

def ts_format(sec):
    h, m, s = int(sec//3600), int((sec%3600)//60), int(sec%60)
    ms = int((sec%1)*1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

# ============ 文本修正 ============
def correct_text(text):
    corrections = {
        '柄类': '丙类', '柯拉夫': '克拉泼', '希勒': '西勒',
        '所向环': '锁相环', '向为': '相位', '政府': '振幅',
        '协证': '谐振', '病联': '并联', '组抗': '阻抗',
        '点路': '电路', '震荡': '振荡', '震荡器': '振荡器',
        '启震': '起振', '调服': '调幅', '调质': '调制',
        '节调': '解调', '剪播': '检波', '万双功': '半双工',
        '双功': '全双工', '单功': '单工',
        '新道': '信道', '信速': '信宿', 'C代': '基带',
        '温频': '混频', '电泥层': '电离层', '泥子': '离子',
        '超外插': '超外差', '管充': '缓冲', '被屏': '倍频',
        '扫制': '调制', '一条信号': '已调信号',
        'AIMO': 'AM', 'FIMO': 'FM', 'PIMO': 'PM', 'DSK': 'PSK',
        'G2过敷': '基尔霍夫', '第一件过敷': '第一定律', '第二件过敷': '第二定律',
        '摄频': '射频', '设品': '射频', 'GGHz': 'GHz',
        '绕车': '绕射', '第波': '地波', '天播': '天波',
        '平代': '频带', '行率': '频率', '平段': '频段',
        '读的姿势': '的知识点', '立体': '例题', '大高': '大纲',
        '气件': '器件', '元气变': '元器件', '重新系统': '通信系统',
        '速度变换器': '输入变换器', '正义': '增益',
        '服': '伏', '好服': '毫伏', '好玩': '毫瓦',
        '三层房': '三次方', '对付': '对数', '为敌': '为底',
        '输写': '书写', '正前波': '正弦波', '便品': '变频',
        '混凭': '混频', '经贴馆': '晶体管', '镜不': '并不',
        '不字的': '数字的', '方方图': '方框图', '调平': '调频',
        '绿波器': '滤波器', '协评': '选频', '协证回录': '谐振回路',
        '节挑': '解调', 'SARS': '上面', '逆上': '实际上',
        '可报性': '可靠性', '8比': '比', '辅度': '幅度',
        '进步': '键控', '平移键控': '频移键控', '向移键控': '相移键控',
        '验络': '网络', '机误': '奇偶', '教验': '校验',
        '竹针区': '主振器', '竹针': '主振',
        '风': '空', '风中': '空中',
    }
    for wrong, right in corrections.items():
        text = text.replace(wrong, right)
    return text

# ============ Obsidian笔记生成 ============
def generate_obsidian_note(title, file_id, transcript_text, duration_min, url=""):
    today = datetime.now().strftime('%Y-%m-%d')
    cleaned = correct_text(transcript_text)
    
    first_lines = [l.strip() for l in cleaned.split('\n') if l.strip()][:5]
    summary_hint = '\n> '.join(first_lines[:3])
    
    note = f"""---
title: {title}
tags:
  - B站转录
  - 视频笔记
source: {url}
bvid: {file_id}
date: {today}
duration: {duration_min:.0f}分钟
status: 待整理
---

# {title}

> 来源：B站 | 时长：约{duration_min:.0f}分钟 | 转录日期：{today}
> 内容开头：
> {summary_hint}

> [!info] 说明
> 本笔记由Video2Obsidian自动转录生成，请人工校对后整理重点。

## 📌 内容概要

（请在此处添加内容概要）

---

## 📝 完整转录

{cleaned}

---

## 🔑 重点整理

（请在此处整理重点内容）

## ❓ 疑问与待查

- 

## 🔗 相关链接

- [原视频]({url})
"""
    return note, cleaned

# ============ 处理流程 ============
processor_lock = threading.Lock()

def process_url(url):
    if not processor_lock.acquire(blocking=False):
        add_log("已有任务在运行中")
        return
    
    def _run():
        try:
            cfg = load_config()
            setup_cuda(cfg)
            setup_ssl()
            
            vault = cfg['obsidian_vault']
            os.makedirs(vault, exist_ok=True)
            temp_dir = cfg.get('temp_dir', os.path.join(tempfile.gettempdir(), 'v2o'))
            os.makedirs(temp_dir, exist_ok=True)
            
            audio_path = None
            file_id = f"video_{int(time.time())}"
            note_title = ""
            
            if os.path.isfile(url):
                add_log(f"使用本地文件: {url}")
                audio_path = url
                original_stem = Path(url).stem
                file_id = re.sub(r'[^\x00-\x7F]+', '', original_stem).strip() or f"local_{int(time.time())}"
                file_id = re.sub(r'[<>:"/\\|?*\s]+', '_', file_id)
                note_title = original_stem
                set_status("transcribing", "准备转录...", 35)
            elif is_bilibili_url(url):
                set_status("downloading", "正在从B站获取音频...", 5)
                add_log(f"B站视频: {url}")
                sys.path.insert(0, str(APP_DIR))
                from bili_downloader import download_bilibili_audio
                
                ffmpeg = cfg.get('ffmpeg_path', 'ffmpeg')
                
                def on_bili_progress(pct, msg=""):
                    if msg:
                        set_status("downloading", msg, min(pct, 35))
                
                audio_path, file_id, note_title = download_bilibili_audio(
                    url, temp_dir, 
                    progress_callback=on_bili_progress,
                    ffmpeg_path=ffmpeg if os.path.exists(ffmpeg) else None
                )
                add_log(f"音频就绪: {os.path.basename(audio_path)}")
                add_log(f"视频标题: {note_title}")
            elif url.startswith('http'):
                add_log(f"尝试下载通用URL: {url}")
                parsed = urllib.parse.urlparse(url)
                path_name = os.path.basename(parsed.path) or f"web_{int(time.time())}"
                out_id = re.sub(r'[^\x00-\x7F]+', '', path_name).strip() or f"web_{int(time.time())}"
                out_id = re.sub(r'[<>:"/\\|?*\s.]+', '_', out_id)[:50]
                out_template = os.path.join(temp_dir, f"{out_id}.%(ext)s")
                cmd = [sys.executable, '-m', 'yt_dlp', '-x', '--audio-format', 'mp3',
                       '--audio-quality', '64K', '-o', out_template, '--no-playlist', url]
                set_status("downloading", "下载中...", 10)
                r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='ignore')
                if r.returncode != 0:
                    raise Exception("下载失败")
                for f in os.listdir(temp_dir):
                    if f.startswith(out_id) and f.endswith('.mp3'):
                        audio_path = os.path.join(temp_dir, f)
                        file_id = f.replace('.mp3','')
                        note_title = file_id
                        break
            else:
                raise Exception("无法识别的输入，请输入B站链接或本地文件路径")
            
            if not audio_path or not os.path.exists(audio_path):
                raise Exception("音频文件获取失败")
            
            text, srt, dur = transcribe_audio(audio_path, cfg)
            
            set_status("generating", "生成Obsidian笔记...", 96)
            title_for_note = note_title or file_id
            note_content, cleaned_text = generate_obsidian_note(title_for_note, file_id, text, dur, url)
            
            safe_filename = re.sub(r'[<>:"/\\|?*\s]+', '_', file_id).strip('_') or f"note_{int(time.time())}"
            md_path = os.path.join(vault, f"{safe_filename}.md")
            txt_path = os.path.join(vault, f"{safe_filename}_transcript.txt")
            srt_path = os.path.join(vault, f"{safe_filename}.srt")
            
            with open(md_path, 'w', encoding='utf-8') as f:
                f.write(note_content)
            with open(txt_path, 'w', encoding='utf-8') as f:
                f.write(cleaned_text)
            with open(srt_path, 'w', encoding='utf-8') as f:
                f.write(srt)
            
            set_status("done", f"完成! 笔记: {safe_filename}.md", 100)
            add_log(f"✅ 笔记已保存到Obsidian仓库")
            add_log(f"   📄 {safe_filename}.md (标题: {title_for_note})")
            add_log(f"   📝 {safe_filename}_transcript.txt")
            add_log(f"   💬 {safe_filename}.srt")
            
            if audio_path and temp_dir in str(audio_path):
                try: os.remove(audio_path)
                except: pass
            
            try:
                os.startfile(md_path)
            except:
                pass
            
        except Exception as e:
            set_status("error", f"错误: {str(e)[:100]}", 0)
            add_log(f"❌ 错误: {e}")
            import traceback
            traceback.print_exc()
        finally:
            processor_lock.release()
    
    threading.Thread(target=_run, daemon=True).start()

# ============ Web界面 ============
HTML_PAGE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Video2Obsidian</title>
<style>
* { margin:0; padding:0; box-sizing:border-box; }
body { font-family: -apple-system, 'Microsoft YaHei UI', 'Segoe UI', sans-serif; 
       background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); 
       min-height: 100vh; padding: 12px; overflow: hidden;}
.container { background: white; border-radius: 14px; box-shadow: 0 10px 40px rgba(0,0,0,0.2);
             padding: 20px; height: calc(100vh - 24px); display: flex; flex-direction: column;}
.header { display:flex; align-items:center; gap:8px; margin-bottom:6px; }
h1 { color: #333; font-size: 20px; display: flex; align-items: center; gap: 8px; }
h1 span { font-size: 22px; }
.subtitle { color: #888; font-size: 11px; margin-bottom: 12px; }
.input-group { display: flex; gap: 6px; margin-bottom: 10px; }
input[type=text] { flex:1; padding: 10px 12px; border: 2px solid #e0e0e0; border-radius: 8px;
                   font-size: 13px; outline:none; transition: border-color 0.3s; font-family:inherit;}
input[type=text]:focus { border-color: #667eea; }
button { padding: 10px 16px; border: none; border-radius: 8px; font-size: 12px; font-weight: 600;
         cursor: pointer; transition: all 0.2s; white-space: nowrap; font-family:inherit;}
.btn-primary { background: linear-gradient(135deg, #667eea, #764ba2); color: white; }
.btn-primary:hover { transform: translateY(-1px); box-shadow: 0 3px 10px rgba(102,126,234,0.4); }
.btn-primary:disabled { opacity:0.6; cursor:not-allowed; transform:none; }
.btn-secondary { background: #f0f0f0; color: #333; }
.btn-secondary:hover { background: #e0e0e0; }
.btn-row { display: flex; gap: 6px; margin-bottom: 10px; }
.btn-row button { flex:1; font-size:11px; padding:8px;}
.status-card { background:#f8f9fa; border-radius:10px; padding:10px 12px; margin-bottom:10px; flex-shrink:0;}
.status-bar { height:6px; background:#e0e0e0; border-radius:3px; overflow:hidden; margin:6px 0; }
.status-fill { height:100%; background: linear-gradient(90deg, #667eea, #764ba2); border-radius:3px;
               transition:width 0.5s; width:0%; }
.status-text { font-size:12px; color:#555; }
.status-idle .status-text { color:#28a745; }
.status-error .status-text { color:#dc3545; }
.status-done .status-text { color:#28a745; font-weight:600; }
.log-box { background:#1e1e1e; color:#d4d4d4; border-radius:10px; padding:10px 12px;
           flex:1; overflow-y:auto; font-family:'Consolas','Courier New',monospace;
           font-size:11px; line-height:1.5; min-height:0;}
.log-box .log-error { color:#f44747; }
.log-box .log-done { color:#6a9955; }
.hint { font-size:10px; color:#aaa; text-align:center; margin-top:6px; flex-shrink:0; }
.shortcut { display:inline-block; background:#667eea; color:white; padding:1px 6px; border-radius:3px;
            font-family:monospace; font-size:10px; font-weight:600; }
</style>
</head>
<body>
<div class="container">
  <div class="header"><h1><span>🎬</span> Video2Obsidian</h1></div>
  <p class="subtitle">B站→Obsidian笔记 | <span class="shortcut">Ctrl+Q</span> 显示/隐藏 | 窗口始终置顶</p>
  
  <div class="input-group">
    <input type="text" id="urlInput" placeholder="粘贴B站链接..." />
    <button class="btn-primary" id="startBtn" onclick="startTranscribe()">▶ 开始</button>
  </div>
  
  <div class="btn-row">
    <button class="btn-secondary" onclick="openVault()">📁 打开仓库</button>
    <button class="btn-secondary" onclick="pasteClipboard()">📋 粘贴</button>
    <button class="btn-secondary" onclick="hideWindow()">🙈 隐藏</button>
  </div>
  
  <div class="status-card" id="statusCard">
    <div class="status-text" id="statusText">就绪</div>
    <div class="status-bar"><div class="status-fill" id="statusFill"></div></div>
  </div>
  
  <div class="log-box" id="logBox"></div>
  <p class="hint">关闭窗口即隐藏到后台 | 按 <span class="shortcut">Ctrl+Q</span> 呼出 | 完成自动打开笔记</p>
</div>

<script>
const urlInput = document.getElementById('urlInput');
const startBtn = document.getElementById('startBtn');
const statusText = document.getElementById('statusText');
const statusFill = document.getElementById('statusFill');
const statusCard = document.getElementById('statusCard');
const logBox = document.getElementById('logBox');

urlInput.addEventListener('keydown', e => { if(e.key==='Enter') startTranscribe(); });

// 自动读取剪贴板
navigator.clipboard?.readText().then(t => {
  if(t && (t.includes('bilibili.com') || t.includes('b23.tv'))) urlInput.value = t;
}).catch(()=>{});

function addLog(msg, type='') {
  const div = document.createElement('div');
  div.textContent = msg;
  if(type) div.className = 'log-'+type;
  logBox.appendChild(div);
  logBox.scrollTop = logBox.scrollHeight;
}

function pasteClipboard() {
  navigator.clipboard?.readText().then(t => { urlInput.value = t; urlInput.focus(); });
}

function hideWindow() {
  fetch('/api/hide');
}

function openVault() { window.open('/api/openvault'); }

setInterval(() => {
  fetch('/api/status').then(r=>r.json()).then(d => {
    statusText.textContent = d.message || d.state;
    statusFill.style.width = (d.progress||0) + '%';
    statusCard.className = 'status-card status-' + d.state;
    startBtn.disabled = (d.state!=='idle' && d.state!=='done' && d.state!=='error');
    fetch('/api/logs').then(r=>r.json()).then(logs => {
      logBox.innerHTML = '';
      logs.forEach(l => {
        const div = document.createElement('div');
        div.textContent = l;
        if(l.includes('❌')) div.className='log-error';
        else if(l.includes('✅')) div.className='log-done';
        logBox.appendChild(div);
      });
      logBox.scrollTop = logBox.scrollHeight;
    });
  });
}, 1200);

function startTranscribe() {
  const url = urlInput.value.trim();
  if(!url) { addLog('请输入链接'); return; }
  fetch('/api/start?url=' + encodeURIComponent(url));
  addLog('提交任务: ' + url);
}
</script>
</body>
</html>
"""

class V2OHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass
    
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        
        if path == '/' or path == '/index.html':
            self.send_response(200)
            self.send_header('Content-Type', 'text/html; charset=utf-8')
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode('utf-8'))
        elif path == '/api/status':
            self.send_json(STATUS)
        elif path == '/api/logs':
            with LOG_LOCK:
                self.send_json(LOGS[-200:])
        elif path == '/api/start':
            qs = parse_qs(parsed.query)
            url = qs.get('url', [''])[0]
            if url:
                add_log(f"用户提交: {url}")
                process_url(url)
            self.send_json({"ok": True})
        elif path == '/api/openvault':
            cfg = load_config()
            vault = cfg['obsidian_vault']
            os.makedirs(vault, exist_ok=True)
            os.startfile(vault)
            self.send_json({"ok": True})
        elif path == '/api/clearlog':
            with LOG_LOCK:
                LOGS.clear()
            self.send_json({"ok": True})
        elif path == '/api/hide':
            toggle_window(force_hide=True)
            self.send_json({"ok": True})
        elif path == '/api/quit':
            add_log("正在退出...")
            self.send_json({"ok": True})
            threading.Timer(0.5, lambda: os._exit(0)).start()
        else:
            self.send_response(404)
            self.end_headers()
    
    def send_json(self, data):
        self.send_response(200)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

# ============ 窗口管理 ============
EDGE_HWND = None
WINDOW_VISIBLE = False

def open_edge_window(port, width=520, height=550, hidden=False):
    """用Edge App模式打开窗口"""
    global EDGE_HWND, WINDOW_VISIBLE
    
    edge_paths = [
        os.path.join(os.environ.get('PROGRAMFILES(X86)', ''), 'Microsoft/Edge/Application/msedge.exe'),
        os.path.join(os.environ.get('PROGRAMFILES', ''), 'Microsoft/Edge/Application/msedge.exe'),
        os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Microsoft/Edge/Application/msedge.exe'),
    ]
    
    edge_exe = None
    for p in edge_paths:
        if os.path.exists(p):
            edge_exe = p
            break
    
    url = f'http://127.0.0.1:{port}'
    
    if not edge_exe:
        add_log("未找到Edge，使用默认浏览器打开")
        webbrowser.open(url)
        WINDOW_VISIBLE = True
        return
    
    # 使用独立的用户数据目录，避免影响用户正常的Edge（包括插件、Cookie等）
    edge_profile_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'edge_profile')
    os.makedirs(edge_profile_dir, exist_ok=True)
    
    cmd = [edge_exe, f'--app={url}', f'--window-size={width},{height}',
           '--no-first-run', '--no-default-browser-check',
           f'--user-data-dir={edge_profile_dir}',
           '--new-window']
    
    add_log(f"启动Edge窗口: {url}")
    subprocess.Popen(cmd)
    
    # 等待窗口出现并记录句柄
    def find_and_setup():
        global EDGE_HWND, WINDOW_VISIBLE
        import time as _t
        found = False
        # 延长等待时间到60秒（开机时Edge可能启动较慢）
        for attempt in range(120):
            _t.sleep(0.5)
            hwnds = find_window_by_title_part(['Video2Obsidian', '127.0.0.1', 'localhost'])
            if hwnds:
                best_hwnd = None
                for hwnd in hwnds:
                    length = user32.GetWindowTextLengthW(hwnd)
                    if length > 0:
                        buf = ctypes.create_unicode_buffer(length + 1)
                        user32.GetWindowTextW(hwnd, buf, length + 1)
                        title = buf.value
                        if 'Video2Obsidian' in title:
                            best_hwnd = hwnd
                            break
                if not best_hwnd and hwnds:
                    best_hwnd = hwnds[0]
                
                if best_hwnd:
                    EDGE_HWND = best_hwnd
                    if hidden:
                        hide_window(best_hwnd)
                        WINDOW_VISIBLE = False
                        add_log("✅ 窗口已启动并隐藏，按Ctrl+Q呼出")
                    else:
                        show_window(best_hwnd)
                        WINDOW_VISIBLE = True
                        add_log("✅ 窗口已打开（置顶）")
                    found = True
                    break
        if not found:
            add_log("⚠️ 未找到Edge窗口（可能还在启动中），按Ctrl+Q会重试")
    
    threading.Thread(target=find_and_setup, daemon=True).start()

def toggle_window(force_hide=False, force_show=False):
    """切换窗口显示/隐藏 - 使用状态标志位跟踪，避免IsWindowVisible判断不准"""
    global EDGE_HWND, WINDOW_VISIBLE
    
    add_log(f"[窗口] 热键触发, 当前状态: WINDOW_VISIBLE={WINDOW_VISIBLE}, EDGE_HWND={EDGE_HWND}")
    
    # 验证当前HWND是否有效
    hwnd_valid = EDGE_HWND and user32.IsWindow(EDGE_HWND)
    
    if not hwnd_valid:
        # HWND无效，重新查找
        add_log("[窗口] 句柄无效，重新查找窗口...")
        hwnds = find_window_by_title_part(['Video2Obsidian', '127.0.0.1', 'localhost'])
        add_log(f"[窗口] 找到 {len(hwnds)} 个候选窗口")
        
        if hwnds:
            # 优先选择标题包含Video2Obsidian的窗口
            best = None
            for h in hwnds:
                length = user32.GetWindowTextLengthW(h)
                if length > 0:
                    buf = ctypes.create_unicode_buffer(length + 1)
                    user32.GetWindowTextW(h, buf, length + 1)
                    if 'Video2Obsidian' in buf.value:
                        best = h
                        break
            if not best:
                best = hwnds[0]
            EDGE_HWND = best
            hwnd_valid = True
            add_log(f"[窗口] 找到窗口 hwnd={best}")
    
    if not hwnd_valid:
        # 窗口不存在，重新打开
        cfg = load_config()
        port = cfg.get('port', 17890)
        add_log(f"[窗口] 窗口不存在，重新打开...")
        WINDOW_VISIBLE = True
        open_edge_window(port, 
                        cfg.get('window_width', 520), 
                        cfg.get('window_height', 550),
                        hidden=False)
        return
    
    # 根据状态标志位切换（WINDOW_VISIBLE由我们自己维护，更可靠）
    should_show = force_show or (not WINDOW_VISIBLE and not force_hide)
    
    if should_show:
        add_log(f"[窗口] 显示窗口并置顶 hwnd={EDGE_HWND}")
        user32.ShowWindow(EDGE_HWND, SW_RESTORE)
        user32.SetForegroundWindow(EDGE_HWND)
        user32.SetWindowPos(EDGE_HWND, HWND_TOPMOST, 0, 0, 0, 0, 
                           SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)
        WINDOW_VISIBLE = True
    else:
        add_log(f"[窗口] 隐藏窗口 hwnd={EDGE_HWND}")
        user32.ShowWindow(EDGE_HWND, SW_HIDE)
        WINDOW_VISIBLE = False

# ============ 托盘 ============
def setup_tray():
    try:
        import pystray
        from PIL import Image, ImageDraw
        
        icon_size = 64
        img = Image.new('RGB', (icon_size, icon_size), color='#4A90D9')
        draw = ImageDraw.Draw(img)
        draw.rectangle([8, 8, 56, 56], fill='white')
        draw.text((14, 22), "V2O", fill='#4A90D9')
        
        def on_show(icon=None, item=None):
            toggle_window(force_show=True)
        def on_open_vault(icon=None, item=None):
            cfg = load_config()
            os.makedirs(cfg['obsidian_vault'], exist_ok=True)
            os.startfile(cfg['obsidian_vault'])
        def on_quit(icon, item):
            add_log("退出程序")
            icon.stop()
            os._exit(0)
        
        menu = pystray.Menu(
            pystray.MenuItem("🎬 显示/隐藏 (Ctrl+Q)", on_show, default=True),
            pystray.MenuItem("📁 打开笔记文件夹", on_open_vault),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("❌ 退出", on_quit)
        )
        
        icon = pystray.Icon("Video2Obsidian", img, "Video2Obsidian", menu)
        threading.Thread(target=icon.run, daemon=True).start()
        return icon
    except Exception as e:
        print(f"托盘启动失败: {e}")
        return None

_hotkey_hwnd = None
_wnd_proc_ref = None
_hotkey_event = threading.Event()  # 热键触发事件

def setup_hotkey():
    """使用Win32 API注册全局热键 - 简洁稳定版"""
    global _hotkey_hwnd, _wnd_proc_ref
    
    cfg = load_config()
    hotkey_str = cfg.get('hotkey', 'ctrl+q')
    mod, vk = parse_hotkey(hotkey_str)
    
    if vk == 0:
        add_log(f"热键解析失败: {hotkey_str}")
        return False
    
    HWND_MESSAGE = -3
    WM_HOTKEY_VAL = 0x0312
    MOD_NOREPEAT = 0x4000
    
    def hotkey_thread():
        global _hotkey_hwnd, _wnd_proc_ref
        try:
            import time as _t
            _t.sleep(2)
            
            hInstance = kernel32.GetModuleHandleW(None)
            add_log(f"[热键] 开始注册, hInstance={hInstance}")
            
            # 清理旧的
            try:
                if _hotkey_hwnd:
                    user32.UnregisterHotKey(_hotkey_hwnd, _hotkey_id)
                    user32.DestroyWindow(_hotkey_hwnd)
            except Exception as e:
                add_log(f"[热键] 清理旧窗口: {e}")
            user32.UnregisterClassW("V2OHotkeyCls", hInstance)
            
            # 窗口过程 - 必须保持引用
            @WNDPROC
            def wnd_proc(hwnd, msg, wparam, lparam):
                if msg == WM_HOTKEY_VAL:
                    if int(wparam) == _hotkey_id:
                        _hotkey_event.set()
                    return 0
                return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
            
            _wnd_proc_ref = wnd_proc
            
            # 注册窗口类
            wc = WNDCLASSEXW()
            wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
            wc.lpfnWndProc = wnd_proc
            wc.lpszClassName = "V2OHotkeyCls"
            wc.hInstance = hInstance
            
            atom = user32.RegisterClassExW(ctypes.byref(wc))
            err = kernel32.GetLastError()
            add_log(f"[热键] RegisterClassEx: atom={atom}, err={err}")
            if not atom:
                add_log(f"窗口类注册失败({err})")
                return False
            
            # 创建message-only窗口
            hwnd = user32.CreateWindowExW(
                0, "V2OHotkeyCls", "V2OHotkey", 0,
                0, 0, 0, 0,
                HWND_MESSAGE, 0, hInstance, None
            )
            err = kernel32.GetLastError()
            add_log(f"[热键] CreateWindowEx: hwnd={hwnd}, err={err}")
            
            if not hwnd:
                add_log(f"创建热键窗口失败({err})")
                return False
            
            _hotkey_hwnd = hwnd
            
            # 候选热键列表
            hotkey_candidates = [
                (hotkey_str, mod, vk),
                ("ctrl+alt+q", win32con.MOD_CONTROL | win32con.MOD_ALT, VK_KEY_MAP['q']),
                ("ctrl+shift+q", win32con.MOD_CONTROL | win32con.MOD_SHIFT, VK_KEY_MAP['q']),
            ]
            
            registered = False
            for hk_name, hk_mod, hk_vk in hotkey_candidates:
                ok = user32.RegisterHotKey(hwnd, _hotkey_id, hk_mod | MOD_NOREPEAT, hk_vk)
                err = kernel32.GetLastError()
                add_log(f"[热键] 尝试 {hk_name}: ok={ok}, err={err}")
                if ok:
                    add_log(f"✅ 热键 {hk_name} 已注册")
                    registered = True
                    break
            
            if not registered:
                add_log(f"❌ 所有热键都被占用")
                return False
            
            # 消息循环
            add_log(f"[热键] 进入消息循环...")
            msg = MSG()
            while True:
                bRet = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if bRet <= 0:
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as e:
            add_log(f"热键错误: {e}")
            import traceback
            traceback.print_exc()
    
    t = threading.Thread(target=hotkey_thread, daemon=True)
    t.start()
    return True

# ============ 入口 ============
def find_free_port(start=17890):
    import socket
    for port in range(start, start+100):
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.bind(('127.0.0.1', port))
            s.close()
            return port
        except:
            continue
    return start

def main():
    global WINDOW_VISIBLE
    
    # 解析启动参数
    start_hidden = '--hidden' in sys.argv
    
    cfg = load_config()
    setup_cuda(cfg)
    setup_ssl()
    
    # 创建目标文件夹
    vault = cfg['obsidian_vault']
    os.makedirs(vault, exist_ok=True)
    
    port = cfg.get('port', 17890)
    # 检查端口是否已被占用（避免重复启动）
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(('127.0.0.1', port))
        s.close()
    except:
        add_log(f"端口{port}已被占用，程序可能已在运行。呼出窗口...")
        toggle_window(force_show=True)
        return
    
    server = HTTPServer(('127.0.0.1', port), V2OHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    
    add_log(f"Video2Obsidian 已启动! http://127.0.0.1:{port}")
    add_log(f"笔记保存到: {vault}")
    
    setup_tray()
    setup_hotkey()
    
    # 自动设置开机自启
    if cfg.get('autostart', False):
        set_autostart(True)
    
    # 打开窗口
    if start_hidden or cfg.get('start_hidden', False):
        open_edge_window(port, cfg.get('window_width',520), cfg.get('window_height',550), hidden=True)
        WINDOW_VISIBLE = False
        add_log("后台启动完成，按Ctrl+Q呼出窗口")
    else:
        open_edge_window(port, cfg.get('window_width',520), cfg.get('window_height',550), hidden=False)
        WINDOW_VISIBLE = True
    
    try:
        while True:
            time.sleep(0.05)  # 50ms轮询一次
            if _hotkey_event.is_set():
                _hotkey_event.clear()
                toggle_window()
    except KeyboardInterrupt:
        pass

if __name__ == '__main__':
    main()
