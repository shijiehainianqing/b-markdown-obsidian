"""
B站音频下载器 - 直接调用B站API
"""
import os
import re
import sys
import json
import time
import struct
import hashlib
import requests
import tempfile
import shutil
import subprocess
from urllib.parse import urlparse, parse_qs

# B站API
BILI_API = "https://api.bilibili.com"

def get_bvid_and_page(url):
    """从URL提取BV号和分P"""
    bv_match = re.search(r'(BV[a-zA-Z0-9]+)', url)
    bvid = bv_match.group(1) if bv_match else None
    p_match = re.search(r'[?&]p=(\d+)', url)
    page = int(p_match.group(1)) if p_match else 1
    return bvid, page

def get_cookies_from_browser():
    """尝试从浏览器获取B站cookies"""
    cookies = {}
    # 先尝试browser_cookie3
    try:
        import browser_cookie3
        for browser_fn in [browser_cookie3.edge, browser_cookie3.chrome, browser_cookie3.firefox]:
            try:
                cj = browser_fn(domain_name='bilibili.com')
                for c in cj:
                    cookies[c.name] = c.value
                if cookies.get('SESSDATA'):
                    print(f"[BiliDownload] 从{browser_fn.__name__}获取到cookies")
                    return cookies
            except Exception as e:
                continue
    except ImportError:
        pass
    
    # 备用：从cookie文件读取
    cookie_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'bilibili_cookies.txt')
    if os.path.exists(cookie_file):
        with open(cookie_file, 'r') as f:
            for line in f:
                if line.startswith('#') or not line.strip():
                    continue
                parts = line.strip().split('\t')
                if len(parts) >= 7:
                    cookies[parts[5]] = parts[6]
        if cookies:
            print(f"[BiliDownload] 从cookies.txt读取到{len(cookies)}个cookies")
            return cookies
    
    return cookies

def get_visitor_cookies(session):
    """通过访问B站首页获取游客cookie（buvid3等）"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
    }
    # 访问首页获取cookie
    r = session.get('https://www.bilibili.com/', headers=headers, timeout=15)
    # 再访问api获取buvid3
    r2 = session.get('https://api.bilibili.com/x/frontend/finger/spi', headers=headers, timeout=15)
    try:
        data = r2.json()
        if data['code'] == 0:
            session.cookies.set('buvid3', data['data']['b_3'], domain='.bilibili.com')
            session.cookies.set('buvid4', data['data']['b_4'], domain='.bilibili.com')
    except:
        pass
    return dict(session.cookies)

def get_wbi_keys(cookies, session):
    """获取WBI签名密钥（游客模式也可获取）"""
    url = f"{BILI_API}/x/web-interface/nav"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'Referer': 'https://www.bilibili.com/',
        'Origin': 'https://www.bilibili.com',
    }
    r = session.get(url, headers=headers, cookies=cookies, timeout=15)
    data = r.json()
    # code=-101表示未登录，但wbi_img仍然返回，可以用
    if data.get('data', {}).get('wbi_img'):
        wbi_img = data['data']['wbi_img']
        img_url = wbi_img['img_url']
        sub_url = wbi_img['sub_url']
        img_key = img_url.split('/')[-1].split('.')[0]
        sub_key = sub_url.split('/')[-1].split('.')[0]
        is_login = data['data'].get('isLogin', False)
        print(f"[BiliDownload] WBI密钥获取成功 (登录状态: {is_login})")
        return img_key + sub_key
    raise Exception(f"获取WBI密钥失败: code={data.get('code')}, msg={data.get('message')}")

def get_mixin_key(orig):
    """WBI签名用的mixin key"""
    MIXIN_KEY_ENC_TAB = [
        46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
        27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
        37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
        22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52
    ]
    return ''.join([orig[i] for i in MIXIN_KEY_ENC_TAB])[:32]

def sign_wbi(params, img_key_sub):
    """WBI签名"""
    mixin_key = get_mixin_key(img_key_sub)
    params['wts'] = int(time.time())
    params = dict(sorted(params.items()))
    # 过滤特殊字符
    query = '&'.join([f'{k}={v}' for k, v in params.items()])
    query = re.sub(r"[!'()*]", '', query)
    wbi_sign = hashlib.md5((query + mixin_key).encode()).hexdigest()
    params['w_rid'] = wbi_sign
    return params

def get_video_info(bvid, page, cookies, session):
    """获取视频cid和信息"""
    # 先获取aid和cid
    url = f"{BILI_API}/x/web-interface/view"
    params = {'bvid': bvid}
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'Referer': 'https://www.bilibili.com/',
    }
    r = session.get(url, params=params, headers=headers, cookies=cookies, timeout=15)
    data = r.json()
    if data['code'] != 0:
        raise Exception(f"获取视频信息失败: {data.get('message', 'unknown')}")
    
    video_data = data['data']
    original_title = video_data['title']
    cid = video_data['pages'][page-1]['cid'] if page <= len(video_data['pages']) else video_data['cid']
    part_title = video_data['pages'][page-1]['part'] if page <= len(video_data['pages']) else original_title
    duration = video_data['pages'][page-1].get('duration', 0)
    
    # 文件名使用BV号格式（不含中文）
    file_id = f"{bvid}_P{page}" if page > 1 else bvid
    # 完整显示标题（中文，用于笔记内容）
    display_title = original_title
    if page > 1:
        display_title = f"{original_title} - P{page} {part_title}"
    
    return {
        'bvid': bvid,
        'cid': cid,
        'title': file_id,           # 文件名用（无中文）
        'display_title': display_title,  # 笔记标题用（有中文）
        'original_title': original_title,
        'part_title': part_title,
        'duration': duration,
        'aid': video_data['aid'],
        'page': page,
    }

def get_audio_url(video_info, cookies, session, img_key_sub):
    """获取音频流URL"""
    params = {
        'avid': video_info['aid'],
        'bvid': video_info['bvid'],
        'cid': video_info['cid'],
        'qn': '64',  # 最低画质，我们只需要音频
        'fnval': '16',  # dash格式
        'fourk': '0',
        'platform': 'pc',
    }
    
    params = sign_wbi(params, img_key_sub)
    url = f"{BILI_API}/x/player/wbi/playurl"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'Referer': f'https://www.bilibili.com/video/{video_info["bvid"]}',
    }
    
    r = session.get(url, params=params, headers=headers, cookies=cookies, timeout=15)
    data = r.json()
    if data['code'] != 0:
        raise Exception(f"获取播放地址失败: {data.get('message', 'unknown')} (code={data['code']})")
    
    dash = data['data'].get('dash')
    if not dash:
        raise Exception("未获取到DASH格式数据")
    
    # 获取最好的音频流
    audios = dash.get('audio', [])
    if not audios:
        # 尝试dolby音频
        dolby = dash.get('dolby', {})
        audios = dolby.get('audio', [])
    if not audios:
        # 尝试flac
        flac = dash.get('flac', {})
        if flac and flac.get('audio'):
            audios = [flac['audio']]
    
    if not audios:
        raise Exception("未找到音频流")
    
    # 选最高码率的音频
    audios.sort(key=lambda x: x.get('bandwidth', 0), reverse=True)
    audio_url = audios[0]['baseUrl']
    
    return audio_url, audios[0].get('bandwidth', 0)

def download_file(url, output_path, cookies, progress_callback=None):
    """下载文件"""
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36',
        'Referer': 'https://www.bilibili.com/',
    }
    
    session = requests.Session()
    r = session.get(url, headers=headers, cookies=cookies, stream=True, timeout=30)
    
    # 处理302重定向
    if r.status_code in [301, 302, 303, 307, 308]:
        redirect_url = r.headers['Location']
        r = session.get(redirect_url, headers=headers, stream=True, timeout=30)
    
    r.raise_for_status()
    
    total = int(r.headers.get('content-length', 0))
    downloaded = 0
    
    with open(output_path, 'wb') as f:
        for chunk in r.iter_content(chunk_size=1024*256):
            if chunk:
                f.write(chunk)
                downloaded += len(chunk)
                if progress_callback and total > 0:
                    pct = downloaded / total * 100
                    progress_callback(pct)
    
    return output_path

def download_bilibili_audio(url, output_dir, progress_callback=None, ffmpeg_path=None):
    """主函数：下载B站视频音频为mp3"""
    session = requests.Session()
    cookies = get_cookies_from_browser()
    
    # 如果没有登录cookies，获取游客cookies
    if not cookies.get('SESSDATA'):
        print("[BiliDownload] 未找到登录cookies，使用游客模式...")
        cookies = get_visitor_cookies(session)
    
    bvid, page = get_bvid_and_page(url)
    
    if not bvid:
        raise Exception("无法提取BV号")
    
    print(f"[BiliDownload] BV={bvid}, P={page}")
    
    # 获取WBI密钥
    img_key_sub = get_wbi_keys(cookies, session)
    
    # 获取视频信息
    video_info = get_video_info(bvid, page, cookies, session)
    print(f"[BiliDownload] 标题: {video_info['display_title']}, 时长: {video_info['duration']}s")
    
    if progress_callback:
        progress_callback(5, f"获取到视频: {video_info['bvid']} P{page}...")
    
    # 获取音频URL
    audio_url, bandwidth = get_audio_url(video_info, cookies, session, img_key_sub)
    print(f"[BiliDownload] 音频流带宽: {bandwidth}")
    
    if progress_callback:
        progress_callback(10, "开始下载音频...")
    
    # 下载音频（m4s格式）- 文件名用file_id（无中文）
    file_id = video_info['title']
    m4s_path = os.path.join(output_dir, f"{file_id}.m4s")
    
    def dl_callback(pct):
        if progress_callback:
            progress_callback(10 + pct*0.5, f"下载音频... {pct:.0f}%")
    
    download_file(audio_url, m4s_path, cookies, dl_callback)
    print(f"[BiliDownload] 音频下载完成: {os.path.basename(m4s_path)} ({os.path.getsize(m4s_path)/1024/1024:.1f}MB)")
    
    # 用ffmpeg转码为mp3
    mp3_path = os.path.join(output_dir, f"{file_id}.mp3")
    if ffmpeg_path and os.path.exists(ffmpeg_path):
        if progress_callback:
            progress_callback(65, "转码为MP3...")
        print("[BiliDownload] 转码为MP3...")
        r = subprocess.run(
            [ffmpeg_path, '-i', m4s_path, '-vn', '-acodec', 'libmp3lame',
             '-ab', '64k', '-ar', '16000', '-ac', '1', '-y', mp3_path],
            capture_output=True, text=True, encoding='utf-8', errors='ignore'
        )
        if r.returncode == 0 and os.path.exists(mp3_path):
            try: os.remove(m4s_path)
            except: pass
            print(f"[BiliDownload] MP3转码完成: {os.path.basename(mp3_path)}")
            if progress_callback:
                progress_callback(95, "转码完成!")
            return mp3_path, file_id, video_info['display_title']
        else:
            print(f"[BiliDownload] ffmpeg转码失败: {r.stderr[:200]}")
            return m4s_path, file_id, video_info['display_title']
    else:
        return m4s_path, file_id, video_info['display_title']

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("用法: python bili_downloader.py <B站URL> [输出目录]")
        sys.exit(1)
    
    url = sys.argv[1]
    out_dir = sys.argv[2] if len(sys.argv) > 2 else '.'
    
    def on_progress(pct, msg=""):
        print(f"\r  {msg} {pct:.0f}%", end='', flush=True)
    
    try:
        result = download_bilibili_audio(url, out_dir, on_progress)
        path = result[0]
        print(f"\n成功! 文件: {path}")
    except Exception as e:
        print(f"\n错误: {e}")
        import traceback
        traceback.print_exc()
