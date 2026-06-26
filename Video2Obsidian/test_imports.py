import sys, os
sys.path.insert(0, os.path.dirname(__file__))
os.environ['HF_HUB_DISABLE_SSL_VERIFY'] = '1'

import json
with open(os.path.join(os.path.dirname(__file__), 'config.json'), 'r', encoding='utf-8') as f:
    cfg = json.load(f)
print('配置加载成功:', list(cfg.keys()))

nvidia_base = cfg.get('nvidia_cuda_path', '')
for subdir in ['cublas\\bin', 'cudnn\\bin', 'cuda_runtime\\bin']:
    p = os.path.join(nvidia_base, subdir)
    ok = "OK" if os.path.isdir(p) else "MISSING"
    print(f'  CUDA路径 {subdir}: {ok}')
    if os.path.isdir(p):
        os.environ['PATH'] = p + os.pathsep + os.environ['PATH']

from faster_whisper import WhisperModel
print('faster_whisper OK')

import yt_dlp
print('yt_dlp OK')

import keyboard
print('keyboard OK')

import pystray
print('pystray OK')

from PIL import Image
print('PIL OK')

import tkinter
print('tkinter OK')

print('\n所有依赖导入成功！')
