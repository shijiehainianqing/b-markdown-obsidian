#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
剪贴板历史记录工具 - PyQt6桌面窗口版
快捷键: Ctrl+B 调出/隐藏历史记录窗口
功能:
- 自动记录剪贴板文本内容
- 可自由调整窗口大小
- 点击历史项快速复制回剪贴板
- 支持搜索过滤
- 支持固定常用项
- 支持删除单项和清空历史
"""

import sys
import win32clipboard
import win32con
import threading
import time
import json
import os
import winreg
import ctypes
from datetime import datetime
from collections import OrderedDict

from ctypes import wintypes

# ============ Win32 API 热键支持 ============
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

# 句柄类型
HWND = ctypes.c_void_p
HINSTANCE = ctypes.c_void_p
HICON = ctypes.c_void_p
HCURSOR = ctypes.c_void_p
HBRUSH = ctypes.c_void_p
HMENU = ctypes.c_void_p
HMODULE = ctypes.c_void_p
ATOM = ctypes.c_ushort
WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_long, HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM)

# 函数原型
class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", ctypes.c_uint), ("style", ctypes.c_uint), ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int), ("hInstance", HINSTANCE),
        ("hIcon", HICON), ("hCursor", HCURSOR), ("hbrBackground", HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR), ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", HICON),
    ]

class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", HWND), ("message", ctypes.c_uint), ("wParam", wintypes.WPARAM),
        ("lParam", wintypes.LPARAM), ("time", wintypes.DWORD), ("pt", wintypes.POINT),
    ]

user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.RegisterClassExW.restype = ATOM
user32.UnregisterClassW.argtypes = [wintypes.LPCWSTR, HINSTANCE]
user32.UnregisterClassW.restype = wintypes.BOOL
user32.CreateWindowExW.argtypes = [
    ctypes.c_ulong, wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_ulong,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    HWND, HMENU, HINSTANCE, ctypes.c_void_p
]
user32.CreateWindowExW.restype = HWND
user32.RegisterHotKey.argtypes = [HWND, ctypes.c_int, ctypes.c_uint, ctypes.c_uint]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.DestroyWindow.argtypes = [HWND]
user32.DestroyWindow.restype = wintypes.BOOL
user32.DefWindowProcW.argtypes = [HWND, ctypes.c_uint, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = ctypes.c_long
user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), HWND, ctypes.c_uint, ctypes.c_uint]
user32.GetMessageW.restype = wintypes.BOOL
user32.TranslateMessage.argtypes = [ctypes.POINTER(MSG)]
user32.TranslateMessage.restype = wintypes.BOOL
user32.DispatchMessageW.argtypes = [ctypes.POINTER(MSG)]
user32.DispatchMessageW.restype = ctypes.c_long
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.PostQuitMessage.restype = None
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = HMODULE
kernel32.GetLastError.argtypes = []
kernel32.GetLastError.restype = ctypes.c_ulong

WM_HOTKEY = 0x0312
HWND_MESSAGE = -3
MOD_NOREPEAT = 0x4000

# 虚拟键码和修饰键
VK_KEY_MAP = {
    '0':0x30,'1':0x31,'2':0x32,'3':0x33,'4':0x34,'5':0x35,'6':0x36,'7':0x37,'8':0x38,'9':0x39,
    'a':0x41,'b':0x42,'c':0x43,'d':0x44,'e':0x45,'f':0x46,'g':0x47,'h':0x48,'i':0x49,'j':0x4A,
    'k':0x4B,'l':0x4C,'m':0x4D,'n':0x4E,'o':0x4F,'p':0x50,'q':0x51,'r':0x52,'s':0x53,'t':0x54,
    'u':0x55,'v':0x56,'w':0x57,'x':0x58,'y':0x59,'z':0x5A,
    'f1':0x70,'f2':0x71,'f3':0x72,'f4':0x73,'f5':0x74,'f6':0x75,'f7':0x76,'f8':0x77,'f9':0x78,'f10':0x79,
    'f11':0x7A,'f12':0x7B,
    'space':0x20,'enter':0x0D,'tab':0x09,'esc':0x1B,
}
MOD_MAP = {
    'ctrl': win32con.MOD_CONTROL, 'control': win32con.MOD_CONTROL,
    'alt': win32con.MOD_ALT, 'shift': win32con.MOD_SHIFT,
    'win': win32con.MOD_WIN, 'super': win32con.MOD_WIN,
}

def parse_hotkey(hotkey_str):
    parts = hotkey_str.lower().split('+')
    mod = 0
    vk = 0
    for p in parts:
        p = p.strip()
        if p in MOD_MAP:
            mod |= MOD_MAP[p]
        elif p in VK_KEY_MAP:
            vk = VK_KEY_MAP[p]
    return mod, vk

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLineEdit, QPushButton, QLabel, QScrollArea, QFrame, QMessageBox,
    QSizePolicy, QToolTip
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QPoint, QSize, QObject
from PyQt6.QtGui import QFont, QColor, QPalette, QCursor, QIcon, QKeySequence, QShortcut


class HotkeySignal(QObject):
    """用于跨线程安全发射热键信号"""
    triggered = pyqtSignal()

_hotkey_signal = HotkeySignal()


# 全局样式
STYLESHEET = """
QMainWindow {
    background-color: #f0f2f5;
}

#HeaderFrame {
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                                stop:0 #667eea, stop:1 #764ba2);
    border-radius: 0px;
    padding: 15px;
}

#TitleLabel {
    color: white;
    font-size: 20px;
    font-weight: bold;
}

#SearchBox {
    padding: 10px 15px;
    border: none;
    border-radius: 8px;
    font-size: 14px;
    background: rgba(255, 255, 255, 0.95);
    selection-background-color: #667eea;
}

#SearchBox:focus {
    background: white;
}

#ClearBtn {
    padding: 10px 20px;
    border: none;
    border-radius: 8px;
    background: rgba(255, 255, 255, 0.2);
    color: white;
    font-size: 13px;
    font-weight: bold;
}

#ClearBtn:hover {
    background: rgba(255, 255, 255, 0.3);
}

#ClearBtn:pressed {
    background: rgba(255, 255, 255, 0.1);
}

#TipsFrame {
    background: #e8f0fe;
    border-bottom: 1px solid #d0e0ff;
    padding: 8px 15px;
}

#TipsLabel {
    color: #5f6368;
    font-size: 12px;
}

#ScrollArea {
    border: none;
    background: transparent;
}

#ScrollArea > QWidget > QWidget {
    background: transparent;
}

QScrollBar:vertical {
    border: none;
    background: #f0f2f5;
    width: 10px;
    margin: 0px;
}

QScrollBar::handle:vertical {
    background: #c1c1c1;
    border-radius: 5px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background: #a8a8a8;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}

#ClipItem {
    background: white;
    border-radius: 10px;
    border: 2px solid transparent;
    padding: 0px;
    margin: 5px 10px;
}

#ClipItem:hover {
    border-color: #667eea;
}

#ClipItem[pinned="true"] {
    border-color: #ffc107;
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1,
                                stop:0 #fffde7, stop:1 #ffffff);
}

#ClipContent {
    color: #333333;
    font-size: 13px;
    padding: 12px 15px 5px 15px;
}

#ClipMeta {
    padding: 8px 15px 12px 15px;
}

#ClipTime {
    color: #999999;
    font-size: 11px;
}

#ActionBtn {
    padding: 5px 12px;
    border: none;
    border-radius: 5px;
    font-size: 11px;
    font-weight: 500;
}

#PinBtn {
    background: #fff3cd;
    color: #856404;
}

#PinBtn:hover {
    background: #ffeaa7;
}

#DeleteBtn {
    background: #fee;
    color: #c33;
}

#DeleteBtn:hover {
    background: #fdd;
}

#CopyBtn {
    background: #e8f5e9;
    color: #2e7d32;
}

#CopyBtn:hover {
    background: #c8e6c9;
}

#EmptyWidget {
    background: transparent;
}

#EmptyIcon {
    font-size: 48px;
    color: #cccccc;
}

#EmptyText {
    color: #999999;
    font-size: 14px;
}

#AutoStartBtn {
    padding: 5px 12px;
    border: none;
    border-radius: 6px;
    font-size: 11px;
    font-weight: 500;
}

#AutoStartBtn[active="true"] {
    background: #4caf50;
    color: white;
}

#AutoStartBtn[active="true"]:hover {
    background: #43a047;
}

#AutoStartBtn[active="false"] {
    background: #e0e0e0;
    color: #666666;
}

#AutoStartBtn[active="false"]:hover {
    background: #d0d0d0;
}
"""


class ClipItemWidget(QFrame):
    """单条剪贴板记录的Widget"""
    
    copy_clicked = pyqtSignal(str)
    pin_clicked = pyqtSignal(str)
    delete_clicked = pyqtSignal(str)
    
    def __init__(self, content, time_str, pinned=False, parent=None):
        super().__init__(parent)
        self.content = content
        self.pinned = pinned
        
        self.setObjectName("ClipItem")
        self.setProperty("pinned", "true" if pinned else "false")
        self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Minimum)
        
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        
        # 内容预览
        preview = content[:300].replace('\n', ' ')
        if len(content) > 300:
            preview += "..."
        
        content_label = QLabel(preview)
        content_label.setObjectName("ClipContent")
        content_label.setWordWrap(True)
        content_label.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)
        layout.addWidget(content_label)
        
        # 底部元信息和按钮
        meta_frame = QFrame()
        meta_frame.setObjectName("ClipMeta")
        meta_layout = QHBoxLayout(meta_frame)
        meta_layout.setContentsMargins(0, 0, 0, 0)
        
        pin_text = "📌 " if pinned else ""
        time_label = QLabel(f"{pin_text}{time_str}")
        time_label.setObjectName("ClipTime")
        meta_layout.addWidget(time_label)
        meta_layout.addStretch()
        
        # 按钮
        copy_btn = QPushButton("复制")
        copy_btn.setObjectName("CopyBtn")
        copy_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        copy_btn.clicked.connect(lambda: self.copy_clicked.emit(self.content))
        meta_layout.addWidget(copy_btn)
        
        pin_btn = QPushButton("取消固定" if pinned else "📌 固定")
        pin_btn.setObjectName("PinBtn")
        pin_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        pin_btn.clicked.connect(lambda: self.pin_clicked.emit(self.content))
        meta_layout.addWidget(pin_btn)
        
        delete_btn = QPushButton("删除")
        delete_btn.setObjectName("DeleteBtn")
        delete_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        delete_btn.clicked.connect(lambda: self.delete_clicked.emit(self.content))
        meta_layout.addWidget(delete_btn)
        
        layout.addWidget(meta_frame)
    
    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.copy_clicked.emit(self.content)
        super().mousePressEvent(event)
    
    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.pin_clicked.emit(self.content)
        super().mouseDoubleClickEvent(event)


class ClipboardHistoryWindow(QMainWindow):
    """主窗口"""
    
    def __init__(self, clipboard_app):
        super().__init__()
        self.app = clipboard_app
        self.all_items = []
        self.filtered_items = []
        
        self.init_ui()
        
        # 定时器刷新数据
        self.refresh_timer = QTimer(self)
        self.refresh_timer.timeout.connect(self.refresh_history)
        self.refresh_timer.start(1000)  # 每秒刷新
        
        # ESC快捷键关闭窗口
        self.esc_shortcut = QShortcut(QKeySequence(Qt.Key.Key_Escape), self)
        self.esc_shortcut.activated.connect(self.hide)
    
    def init_ui(self):
        self.setWindowTitle("📋 剪贴板历史记录")
        self.setMinimumSize(500, 400)
        self.resize(650, 600)
        
        # 设置窗口始终置顶 - 显示在所有窗口之上
        self.setWindowFlags(
            Qt.WindowType.Window |
            Qt.WindowType.WindowStaysOnTopHint |
            Qt.WindowType.WindowCloseButtonHint |
            Qt.WindowType.WindowMinMaxButtonsHint
        )
        
        # 窗口居中
        self.center_window()
        
        # 主Widget
        central_widget = QWidget()
        self.setCentralWidget(central_widget)
        main_layout = QVBoxLayout(central_widget)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        
        # 顶部Header
        header_frame = QFrame()
        header_frame.setObjectName("HeaderFrame")
        header_layout = QVBoxLayout(header_frame)
        header_layout.setContentsMargins(15, 15, 15, 15)
        
        title_label = QLabel("📋 剪贴板历史记录")
        title_label.setObjectName("TitleLabel")
        header_layout.addWidget(title_label)
        
        # 搜索栏
        search_layout = QHBoxLayout()
        search_layout.setSpacing(10)
        
        self.search_input = QLineEdit()
        self.search_input.setObjectName("SearchBox")
        self.search_input.setPlaceholderText("🔍 搜索历史记录...")
        self.search_input.textChanged.connect(self.filter_history)
        search_layout.addWidget(self.search_input)
        
        clear_btn = QPushButton("清空历史")
        clear_btn.setObjectName("ClearBtn")
        clear_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        clear_btn.clicked.connect(self.clear_history)
        search_layout.addWidget(clear_btn)
        
        header_layout.addLayout(search_layout)
        main_layout.addWidget(header_frame)
        
        # 提示栏
        tips_frame = QFrame()
        tips_frame.setObjectName("TipsFrame")
        tips_layout = QHBoxLayout(tips_frame)
        tips_layout.setContentsMargins(15, 8, 15, 8)
        
        tips_label = QLabel("💡 点击复制 | 双击固定 | Ctrl+B 调出/隐藏 | Esc 关闭")
        tips_label.setObjectName("TipsLabel")
        self.tips_label = tips_label  # 保存引用以便后续更新
        tips_layout.addWidget(tips_label)
        tips_layout.addStretch()
        
        # 开机自启动按钮
        self.autostart_btn = QPushButton()
        self.autostart_btn.setObjectName("AutoStartBtn")
        self.autostart_btn.setCursor(QCursor(Qt.CursorShape.PointingHandCursor))
        self.autostart_btn.clicked.connect(self.toggle_autostart)
        self.update_autostart_btn()
        tips_layout.addWidget(self.autostart_btn)
        
        main_layout.addWidget(tips_frame)
        
        # 滚动区域
        self.scroll_area = QScrollArea()
        self.scroll_area.setObjectName("ScrollArea")
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        self.scroll_content = QWidget()
        self.scroll_layout = QVBoxLayout(self.scroll_content)
        self.scroll_layout.setContentsMargins(0, 10, 0, 10)
        self.scroll_layout.setSpacing(0)
        self.scroll_layout.addStretch()
        
        self.scroll_area.setWidget(self.scroll_content)
        main_layout.addWidget(self.scroll_area)
        
        # 初始加载
        self.refresh_history()
    
    def center_window(self):
        screen = QApplication.primaryScreen().availableGeometry()
        window = self.geometry()
        x = (screen.width() - window.width()) // 2
        y = (screen.height() - window.height()) // 2
        self.move(x, y)
    
    def refresh_history(self):
        """刷新历史记录"""
        self.all_items = self.app.get_history_data()
        self.filter_history()
    
    def filter_history(self):
        """根据搜索过滤"""
        search_text = self.search_input.text().lower()
        
        if search_text:
            self.filtered_items = [
                item for item in self.all_items
                if search_text in item["content"].lower()
            ]
        else:
            self.filtered_items = self.all_items
        
        self.render_items()
    
    def render_items(self):
        """渲染列表"""
        # 清除现有项（保留stretch）
        while self.scroll_layout.count() > 1:
            item = self.scroll_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        
        if not self.filtered_items:
            # 空状态
            empty_widget = QWidget()
            empty_widget.setObjectName("EmptyWidget")
            empty_layout = QVBoxLayout(empty_widget)
            empty_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
            
            icon_label = QLabel("📭")
            icon_label.setObjectName("EmptyIcon")
            icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_layout.addWidget(icon_label)
            
            text_label = QLabel("暂无历史记录\n复制一些文本后按 Ctrl+B 查看")
            text_label.setObjectName("EmptyText")
            text_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            empty_layout.addWidget(text_label)
            
            self.scroll_layout.insertWidget(0, empty_widget)
            return
        
        # 添加历史项（filtered_items顺序：最新固定→最早固定→最新普通→最早普通，直接追加即可）
        for item in self.filtered_items:
            widget = ClipItemWidget(
                item["content"],
                item["time"],
                item["pinned"]
            )
            widget.copy_clicked.connect(self.copy_item)
            widget.pin_clicked.connect(self.toggle_pin)
            widget.delete_clicked.connect(self.delete_item)
            self.scroll_layout.insertWidget(self.scroll_layout.count() - 1, widget)
    
    def copy_item(self, content):
        """复制到剪贴板"""
        self.app.set_clipboard_text(content)
        self.hide()
    
    def toggle_pin(self, content):
        """切换固定状态"""
        self.app.toggle_pin(content)
        self.refresh_history()
    
    def delete_item(self, content):
        """删除项"""
        self.app.delete_item(content)
        self.refresh_history()
    
    def clear_history(self):
        """清空历史"""
        reply = QMessageBox.question(
            self, "确认", "确定要清空所有非固定的历史记录吗？",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.app.clear_history()
            self.refresh_history()
    
    def toggle_autostart(self):
        """切换开机自启动"""
        if self.app.is_autostart_enabled():
            self.app.disable_autostart()
        else:
            self.app.enable_autostart()
        self.update_autostart_btn()
    
    def update_autostart_btn(self):
        """更新自启动按钮状态"""
        enabled = self.app.is_autostart_enabled()
        self.autostart_btn.setProperty("active", "true" if enabled else "false")
        self.autostart_btn.setText("✅ 开机自启" if enabled else "⚪ 开机自启")
        # 刷新样式
        self.autostart_btn.style().unpolish(self.autostart_btn)
        self.autostart_btn.style().polish(self.autostart_btn)
    
    def force_topmost(self):
        """使用Windows API强制窗口置顶到最顶层"""
        try:
            hwnd = int(self.winId())
            # HWND_TOPMOST = -1, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW = 0x43
            ctypes.windll.user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x43)
        except:
            pass
    
    def update_hotkey_tip(self, hotkey):
        """更新界面上显示的快捷键提示"""
        hotkey_display = hotkey.replace("+", " + ").title()
        self.tips_label.setText(f"💡 点击复制 | 双击固定 | {hotkey_display} 调出/隐藏 | Esc 关闭")
    
    def toggle_visibility(self):
        """切换显示/隐藏"""
        if self.isVisible():
            self.hide()
        else:
            self.show()
            self.activateWindow()
            self.raise_()
            self.force_topmost()  # 强制置顶到所有窗口之上
            self.search_input.setFocus()
            self.search_input.selectAll()


class ClipboardApp:
    """剪贴板应用核心逻辑"""
    
    def __init__(self):
        self.history = OrderedDict()
        self.pinned = set()
        self.max_history = 200
        self.config_file = os.path.join(os.path.expanduser("~"), ".clipboard_history.json")
        self.python_path = ""
        self.running = True
        self.last_content = ""
        self.window = None
        self.app = None
        self.current_hotkey = "ctrl+b"
        self.hotkey_registered = False
        self._hotkey_hwnd = None
        self._wnd_proc_ref = None
        self._hotkey_id = 2  # 使用ID=2，和Video2Obsidian的ID=1区分（虽然不同进程不冲突，但保持不同）
        self._qt_hwnd = None  # Qt窗口的HWND
        self._window_visible = False
        
        self.load_history()
        
        detected = self.find_pythonw()
        if detected and detected != self.python_path:
            self.python_path = detected
            self.save_history()
        
        if self.is_autostart_enabled():
            self.enable_autostart()
        
        self.listener_thread = threading.Thread(target=self.listen_clipboard, daemon=True)
        self.listener_thread.start()
    
    def _toggle_window(self):
        """在热键线程中直接用Win32 API切换窗口（和Video2Obsidian相同方式）"""
        hwnd = self._qt_hwnd
        
        if not hwnd or not user32.IsWindow(hwnd):
            # HWND无效，尝试从window对象重新获取
            if self.window:
                try:
                    hwnd = int(self.window.winId())
                    self._qt_hwnd = hwnd
                except:
                    return
            if not hwnd or not user32.IsWindow(hwnd):
                return
        
        is_visible = bool(user32.IsWindowVisible(hwnd))
        
        if is_visible:
            user32.ShowWindow(hwnd, 0)  # SW_HIDE
            self._window_visible = False
        else:
            user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            user32.SetForegroundWindow(hwnd)
            user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0002 | 0x0001)  # TOPMOST
            self._window_visible = True
    
    def register_hotkey(self):
        """使用Win32 RegisterHotKey注册全局热键（不使用keyboard库，不干扰其他程序）"""
        
        def log(msg):
            print(msg, flush=True)
        
        def hotkey_thread():
            try:
                import time as _t
                _t.sleep(2)
                
                hInst = kernel32.GetModuleHandleW(None)
                log(f"[热键] 开始注册, hInst={hInst}")
                
                # 清理旧的
                if self._hotkey_hwnd:
                    try:
                        user32.UnregisterHotKey(self._hotkey_hwnd, self._hotkey_id)
                        user32.DestroyWindow(self._hotkey_hwnd)
                    except Exception as e:
                        log(f"[热键] 清理旧窗口失败: {e}")
                user32.UnregisterClassW("ClipHistHotkeyCls", hInst)
                
                # 窗口过程
                @WNDPROC
                def wnd_proc(hwnd, msg, wparam, lparam):
                    if msg == WM_HOTKEY:
                        if int(wparam) == self._hotkey_id:
                            self._toggle_window()
                        return 0
                    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
                
                self._wnd_proc_ref = wnd_proc
                
                # 注册窗口类
                wc = WNDCLASSEXW()
                wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
                wc.lpfnWndProc = wnd_proc
                wc.lpszClassName = "ClipHistHotkeyCls"
                wc.hInstance = hInst
                
                atom = user32.RegisterClassExW(ctypes.byref(wc))
                err = kernel32.GetLastError()
                log(f"[热键] RegisterClassEx: atom={atom}, err={err}")
                if not atom:
                    return
                
                # 创建message-only窗口
                hwnd = user32.CreateWindowExW(
                    0, "ClipHistHotkeyCls", "ClipHistHotkey", 0,
                    0, 0, 0, 0, HWND_MESSAGE, 0, hInst, None
                )
                err = kernel32.GetLastError()
                log(f"[热键] CreateWindowEx: hwnd={hwnd}, err={err}")
                if not hwnd:
                    return
                
                self._hotkey_hwnd = hwnd
                
                # 候选热键列表，按优先级尝试
                hotkey_candidates = [
                    ("ctrl+b", win32con.MOD_CONTROL, VK_KEY_MAP['b']),
                    ("ctrl+shift+b", win32con.MOD_CONTROL | win32con.MOD_SHIFT, VK_KEY_MAP['b']),
                    ("alt+b", win32con.MOD_ALT, VK_KEY_MAP['b']),
                    ("ctrl+alt+b", win32con.MOD_CONTROL | win32con.MOD_ALT, VK_KEY_MAP['b']),
                ]
                
                registered = False
                for hotkey_name, mod, vk in hotkey_candidates:
                    ok = user32.RegisterHotKey(hwnd, self._hotkey_id, mod | MOD_NOREPEAT, vk)
                    err = kernel32.GetLastError()
                    log(f"[热键] 尝试 {hotkey_name}: ok={ok}, err={err}")
                    if ok:
                        self.current_hotkey = hotkey_name
                        self.hotkey_registered = True
                        registered = True
                        log(f"[热键] ✅ 热键 {hotkey_name} 已注册!")
                        break
                
                if not registered:
                    log("[热键] ❌ 所有热键都被占用")
                    return
                
                # 消息循环
                msg = MSG()
                log("[热键] 进入消息循环...")
                while self.running:
                    bRet = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                    if bRet <= 0:
                        log(f"[热键] GetMessage返回{bRet}，退出循环")
                        break
                    user32.TranslateMessage(ctypes.byref(msg))
                    user32.DispatchMessageW(ctypes.byref(msg))
                
                # 清理
                try:
                    user32.UnregisterHotKey(hwnd, self._hotkey_id)
                    user32.DestroyWindow(hwnd)
                    user32.UnregisterClassW("ClipHistHotkeyCls", hInst)
                except:
                    pass
                log("[热键] 已退出")
            except Exception as e:
                log(f"[热键] 异常: {e}")
                import traceback
                traceback.print_exc()
        
        t = threading.Thread(target=hotkey_thread, daemon=True)
        t.start()
        
        # 等待热键注册完成
        import time as _t
        for _ in range(50):
            _t.sleep(0.2)
            if self.hotkey_registered:
                break
        
        return self.hotkey_registered
    
    def get_clipboard_text(self):
        try:
            win32clipboard.OpenClipboard()
            if win32clipboard.IsClipboardFormatAvailable(win32con.CF_UNICODETEXT):
                data = win32clipboard.GetClipboardData(win32con.CF_UNICODETEXT)
                win32clipboard.CloseClipboard()
                return data
            win32clipboard.CloseClipboard()
        except:
            try:
                win32clipboard.CloseClipboard()
            except:
                pass
        return None
    
    def set_clipboard_text(self, text):
        try:
            win32clipboard.OpenClipboard()
            win32clipboard.EmptyClipboard()
            win32clipboard.SetClipboardText(text, win32con.CF_UNICODETEXT)
            win32clipboard.CloseClipboard()
            self.last_content = text
            return True
        except:
            try:
                win32clipboard.CloseClipboard()
            except:
                pass
        return False
    
    def listen_clipboard(self):
        self.last_content = self.get_clipboard_text() or ""
        while self.running:
            try:
                current = self.get_clipboard_text()
                if current and current != self.last_content and current.strip():
                    self.last_content = current
                    self.add_to_history(current)
                time.sleep(0.3)
            except:
                time.sleep(1)
    
    def add_to_history(self, content):
        if content in self.history:
            del self.history[content]
        
        self.history[content] = {
            "time": datetime.now().strftime("%H:%M:%S"),
            "full_time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "pinned": content in self.pinned
        }
        
        while len(self.history) > self.max_history:
            for key in list(self.history.keys()):
                if key not in self.pinned:
                    del self.history[key]
                    break
            else:
                if self.history:
                    del self.history[list(self.history.keys())[-1]]
                break
        
        self.save_history()
    
    def load_history(self):
        try:
            if os.path.exists(self.config_file):
                with open(self.config_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.pinned = set(data.get("pinned", []))
                    self.python_path = data.get("python_path", "")
                    for item in data.get("history", []):
                        content = item["content"]
                        self.history[content] = {
                            "time": item.get("time", ""),
                            "full_time": item.get("full_time", ""),
                            "pinned": content in self.pinned
                        }
        except Exception as e:
            print(f"加载历史记录失败: {e}")
    
    def save_history(self):
        try:
            data = {
                "pinned": list(self.pinned),
                "python_path": self.python_path,
                "history": [
                    {"content": c, "time": i["time"], "full_time": i["full_time"]}
                    for c, i in self.history.items()
                ]
            }
            with open(self.config_file, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except:
            pass
    
    def get_history_data(self):
        items = []
        pinned_list = [(c, i) for c, i in self.history.items() if c in self.pinned]
        normal_list = [(c, i) for c, i in self.history.items() if c not in self.pinned]
        
        # 固定的在前面，然后按时间倒序
        for content, info in reversed(pinned_list):
            items.append({
                "content": content,
                "time": info["time"],
                "full_time": info["full_time"],
                "pinned": True
            })
        
        for content, info in reversed(normal_list):
            items.append({
                "content": content,
                "time": info["time"],
                "full_time": info["full_time"],
                "pinned": False
            })
        
        return items
    
    def toggle_pin(self, content):
        if content in self.pinned:
            self.pinned.remove(content)
        else:
            self.pinned.add(content)
        if content in self.history:
            self.history[content]["pinned"] = content in self.pinned
        self.save_history()
    
    def delete_item(self, content):
        if content in self.history:
            del self.history[content]
        if content in self.pinned:
            self.pinned.remove(content)
        self.save_history()
    
    def clear_history(self):
        self.history = OrderedDict(
            (c, i) for c, i in self.history.items() if c in self.pinned
        )
        self.save_history()
    
    def find_pythonw(self):
        """查找pythonw.exe的路径（优先找用户系统安装的Python）"""
        username = os.environ.get("USERNAME", "")
        local_appdata = os.environ.get("LOCALAPPDATA", "")
        
        # 1. 优先检查用户本地安装的Python（最常见位置）
        for ver in ["314", "313", "312", "311", "310", "39"]:
            candidate = os.path.join(local_appdata, "Programs", "Python", f"Python{ver}", "pythonw.exe")
            if os.path.exists(candidate):
                return candidate
        
        # 2. 检查C盘根目录的Python
        for ver in ["314", "313", "312", "311", "310", "39"]:
            candidate = rf"C:\Python{ver}\pythonw.exe"
            if os.path.exists(candidate):
                return candidate
        
        # 3. 从当前sys.executable推导
        exe = sys.executable
        if exe.endswith("python.exe"):
            pythonw = exe[:-10] + "pythonw.exe"
            if os.path.exists(pythonw):
                return pythonw
        
        # 4. 检查同目录
        exe_dir = os.path.dirname(exe)
        candidate = os.path.join(exe_dir, "pythonw.exe")
        if os.path.exists(candidate):
            return candidate
        
        # 5. 回退到python.exe
        return exe
    
    def get_autostart_command(self):
        """获取自启动命令（直接用pythonw，更可靠）"""
        script_dir = os.path.dirname(os.path.abspath(sys.argv[0]))
        py_script = os.path.join(script_dir, "clipboard_history.py")
        
        # 优先使用已保存并验证存在的路径
        if self.python_path and os.path.exists(self.python_path):
            pythonw = self.python_path
        else:
            pythonw = self.find_pythonw()
            self.python_path = pythonw
            self.save_history()
        
        return f'"{pythonw}" "{py_script}" --hidden'
    
    def is_autostart_enabled(self):
        """检查是否已设置开机自启动"""
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_READ
            )
            try:
                value, _ = winreg.QueryValueEx(key, "ClipboardHistory")
                winreg.CloseKey(key)
                return True
            except:
                winreg.CloseKey(key)
                return False
        except:
            return False
    
    def enable_autostart(self):
        """启用开机自启动"""
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_SET_VALUE
            )
            command = self.get_autostart_command()
            winreg.SetValueEx(key, "ClipboardHistory", 0, winreg.REG_SZ, command)
            winreg.CloseKey(key)
            return True
        except Exception as e:
            print(f"设置自启动失败: {e}")
            return False
    
    def disable_autostart(self):
        """禁用开机自启动"""
        try:
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0,
                winreg.KEY_SET_VALUE
            )
            try:
                winreg.DeleteValue(key, "ClipboardHistory")
            except:
                pass
            winreg.CloseKey(key)
            return True
        except Exception as e:
            print(f"取消自启动失败: {e}")
            return False
    
    def toggle_window(self):
        """切换窗口显示/隐藏（主线程调用，用于初始化时显示）"""
        if self.window:
            self.window.toggle_visibility()
            self._qt_hwnd = int(self.window.winId())
            self._window_visible = self.window.isVisible()
    
    def _show_window_main_thread(self):
        """在主线程中显示窗口（由信号触发）"""
        if self.window and not self.window.isVisible():
            self.window.show()
            self.window.activateWindow()
            self.window.raise_()
            self.window.force_topmost()
            self.window.search_input.setFocus()
            self.window.search_input.selectAll()
            self._qt_hwnd = int(self.window.winId())
            self._window_visible = True
    
    def run(self):
        print("=" * 60)
        print("  📋 剪贴板历史记录工具已启动！")
        print("=" * 60)
        
        start_hidden = "--hidden" in sys.argv
        
        self.app = QApplication(sys.argv)
        self.app.setStyleSheet(STYLESHEET)
        self.app.setQuitOnLastWindowClosed(False)
        
        font = QFont("Microsoft YaHei", 9)
        self.app.setFont(font)
        
        self.window = ClipboardHistoryWindow(self)
        
        # 连接热键信号（用于窗口尚未创建时的首次显示）
        _hotkey_signal.triggered.connect(self._show_window_main_thread)
        
        self.register_hotkey()
        hotkey_display = self.current_hotkey.replace("+", " + ").title()
        if self.hotkey_registered:
            print(f"  ⌨️  快捷键: {hotkey_display} - 调出/隐藏窗口")
            self.window.update_hotkey_tip(self.current_hotkey)
        else:
            print("  ⚠️  警告: 所有快捷键都被占用了")
        
        print("  ❌ 关闭命令行窗口退出程序")
        print("=" * 60)
        
        if start_hidden:
            print(f"  🤫 后台运行中，按 {hotkey_display} 调出窗口...")
            # 创建窗口但不显示，获取HWND
            self.window.show()
            self._qt_hwnd = int(self.window.winId())
            # 立即隐藏
            user32.ShowWindow(self._qt_hwnd, 0)
            self._window_visible = False
        else:
            self.window.show()
            self._qt_hwnd = int(self.window.winId())
            self.window.force_topmost()
            self._window_visible = True
        
        sys.exit(self.app.exec())


def main():
    try:
        app = ClipboardApp()
        app.run()
    except ImportError as e:
        if "PyQt6" in str(e):
            print("错误: 缺少 PyQt6 库")
            print("请运行: pip install PyQt6")
            input("按回车键退出...")
        elif "win32clipboard" in str(e) or "keyboard" in str(e):
            print("错误: 缺少必要的库")
            print("请运行: pip install pywin32 keyboard PyQt6")
            input("按回车键退出...")
        else:
            raise
    except Exception as e:
        print(f"程序错误: {e}")
        import traceback
        traceback.print_exc()
        input("按回车键退出...")


if __name__ == "__main__":
    main()
