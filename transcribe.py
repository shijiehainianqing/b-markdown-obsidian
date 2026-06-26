"""
faster-whisper转录脚本 - 设置CUDA库路径后运行
"""
import os, ssl, time, subprocess, sys

# 添加nvidia CUDA库路径到PATH
nvidia_base = r"c:\users\acer\appdata\roaming\trae solo cn\modulardata\ai-agent\vm\tools\python\Lib\site-packages\nvidia"
for subdir in ['cublas\\bin', 'cudnn\\bin', 'cuda_runtime\\bin', 'cublas\\lib']:
    p = os.path.join(nvidia_base, subdir)
    if os.path.isdir(p) and p not in os.environ['PATH']:
        os.environ['PATH'] = p + os.pathsep + os.environ['PATH']
        print(f"Added to PATH: {p}", flush=True)

ssl._create_default_https_context = ssl._create_unverified_context

FFMPEG = r"D:\zidonghua\ffmpeg-n8.1-latest-win64-gpl-8.1\bin\ffmpeg.exe"
VIDEO = r"C:\temp_audio\p1.mp4"
OUT = r"d:\traew bow"
AUDIO = os.path.join(OUT, "p1_audio.mp3")
TXT = os.path.join(OUT, "full_transcript.txt")
SRT = os.path.join(OUT, "full_transcript.srt")

def extract_audio():
    if os.path.exists(AUDIO) and os.path.getsize(AUDIO) > 1_000_000:
        print(f"[INFO] 音频已存在 ({os.path.getsize(AUDIO)/1024/1024:.1f} MB)", flush=True)
        return True
    print("[INFO] 用ffmpeg提取音频...", flush=True)
    r = subprocess.run([FFMPEG,'-i',VIDEO,'-vn','-acodec','libmp3lame','-ab','64k','-ar','16000','-ac','1','-y',AUDIO],
                       capture_output=True, text=True, encoding='utf-8', errors='ignore')
    if r.returncode == 0:
        print(f"[OK] 音频提取完成 ({os.path.getsize(AUDIO)/1024/1024:.1f} MB)", flush=True)
        return True
    print(f"[ERROR] ffmpeg失败", flush=True)
    return False

def ts(sec):
    h,m,s = int(sec//3600), int((sec%3600)//60), int(sec%60)
    ms = int((sec%1)*1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def main():
    os.makedirs(OUT, exist_ok=True)
    if not extract_audio(): return
    
    from faster_whisper import WhisperModel
    
    print("[INFO] 加载faster-whisper small模型 (GPU/float16)...", flush=True)
    t0 = time.time()
    model = WhisperModel("small", device="cuda", compute_type="float16")
    print(f"[OK] 模型加载完成 ({time.time()-t0:.1f}s)", flush=True)
    
    print("[INFO] 开始转录...", flush=True)
    t0 = time.time()
    segs, info = model.transcribe(
        AUDIO, language="zh", beam_size=5,
        vad_filter=True, vad_parameters=dict(min_silence_duration_ms=500)
    )
    dur = info.duration
    print(f"[INFO] 语言:{info.language} 时长:{dur/60:.1f}分钟", flush=True)
    
    texts, srts, idx, lp = [], [], 0, 0
    for seg in segs:
        idx += 1
        t = seg.text.strip()
        if not t: continue
        texts.append(t)
        srts.append(f"{idx}\n{ts(seg.start)} --> {ts(seg.end)}\n{t}\n")
        pct = int(seg.end/dur*100) if dur>0 else 0
        if pct-lp >= 5:
            lp = pct
            el = time.time()-t0
            eta = el/(pct/100)-el if pct>0 else 0
            print(f"\r  进度: {pct}% ({seg.start:.0f}s/{dur:.0f}s) 剩余约{eta/60:.0f}分钟 - {t[:40]}", end='', flush=True)
    
    total_min = (time.time()-t0)/60
    print(f"\n[OK] 转录完成! 耗时{total_min:.1f}分钟, {idx}段", flush=True)
    
    full = "\n".join(texts)
    with open(TXT,'w',encoding='utf-8') as f: f.write(full)
    with open(SRT,'w',encoding='utf-8') as f: f.write("\n".join(srts))
    print(f"[OK] 保存:", flush=True)
    print(f"  文本: {TXT} ({len(full)}字)", flush=True)
    print(f"  字幕: {SRT}", flush=True)
    
    print(f"\n{'='*60}")
    print("转录预览（前3000字）:")
    print(f"{'='*60}")
    print(full[:3000])

if __name__ == "__main__":
    main()
