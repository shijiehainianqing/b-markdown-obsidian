# Windows 效率工具集

两个 Windows 桌面小工具，使用全局热键快速呼出，置顶显示。

## 📦 工具列表

### 🎬 Video2Obsidian
B站视频自动转录工具，使用 faster-whisper 将视频音频转为文字，并自动生成 Obsidian 格式的笔记。
- **热键**: `Ctrl+Q` 呼出/隐藏窗口
- **功能**: 粘贴B站链接 → 自动下载音频 → 语音转文字 → 生成Markdown笔记到Obsidian仓库
- **特性**: Edge App模式窗口、开机自启、后台隐藏运行、窗口置顶

### 📋 ClipboardHistory
剪贴板历史记录工具，自动记录复制过的文本，支持搜索、固定、快速复制。
- **热键**: `Ctrl+B` 呼出/隐藏窗口
- **功能**: 自动监听剪贴板、搜索过滤、固定常用项、一键复制
- **特性**: PyQt6桌面窗口、开机自启、置顶显示、Win32原生热键

## 🔧 技术栈
- Python 3
- Win32 API (RegisterHotKey 全局热键，无键盘钩子冲突)
- faster-whisper (本地语音识别)
- PyQt6 (剪贴板工具UI)
- Edge App模式 (Video2Obsidian窗口)

## 🚀 快速开始
1. 安装依赖: `pip install faster-whisper PyQt6 pywin32 pystray Pillow`
2. 运行 Video2Obsidian: `python Video2Obsidian/video2obsidian.py`
3. 运行 ClipboardHistory: `python clipboard_history.py`
4. 按 `Ctrl+Q` / `Ctrl+B` 呼出窗口

## ⚙️ 配置
- Video2Obsidian: 修改 `Video2Obsidian/config.json` 设置Obsidian仓库路径、模型大小等
- 开机自启: 在程序界面中设置，或运行对应的start.bat

## 📝 注意事项
- 两个工具使用独立的Win32消息循环，互不干扰
- 热键使用RegisterHotKey注册，不会像keyboard库那样使用全局钩子
- 如热键被占用，程序会自动尝试备用热键
