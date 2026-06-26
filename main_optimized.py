#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Scrapling Web UI Backend - v2 修复版
关键修复：
1. CDP 抓取时自动新建标签页，抓完关闭，不影响前端UI页面
2. 正确的CORS配置
3. 更好的错误处理和等待逻辑
4. 修复BOM、裸except等代码问题
5. 连接复用但页面隔离
"""

import atexit
import json
import logging
import os
import re
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from urllib.parse import urljoin

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s: %(message)s',
    datefmt='%H:%M:%S'
)
logger = logging.getLogger(__name__)

# ========== 配置 ==========
VERSION = "0.2.7"
CDP_URL = "http://localhost:9222"
CDP_TIMEOUT = 45000
DEFAULT_TIMEOUT = 30000
MAX_HTML_FIELD_LENGTH = 10000
MAX_TEXT_FIELD_LENGTH = 5000

CDP_DOMAINS = {
    "douyin.com", "x.com", "twitter.com", "youtube.com", "zhihu.com",
    "taobao.com", "pinduoduo.com", "yangkeduo.com", "jd.com", "bilibili.com",
    "xvideos.com", "pornhub.com", "goofish.com", "2.taobao.com"
}

SITE_WAIT_SELECTORS = {
    "douyin.com": (".search-result-card", 10000),
    "youtube.com": ("ytd-video-renderer, #video-title", 10000),
    "bilibili.com": (".bili-video-card__wrap", 10000),
    "xvideos.com": (".thumb-block", 10000),
    "pornhub.com": (".pcVideoListItem", 10000),
    "taobao.com": ('[class*="doubleCardWrapper"]', 15000),
    "goofish.com": ('[class*="feeds-item-wrap--"]', 15000),
    "zhihu.com": (".List-item", 10000),
    "x.com": ('article[data-testid="tweet"]', 10000),
    "twitter.com": ('article[data-testid="tweet"]', 10000),
}

DY_COOKIE_PATHS = [
    Path(r"D:\Scrapling\dytcookies.json"),
    Path.home() / "Scrapling" / "dytcookies.json",
    Path(__file__).parent / "dytcookies.json",
]

DOWNLOAD_DIR = Path(__file__).parent / "downloads"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)


# ========== Pydantic 模型 ==========
class FetchRequest(BaseModel):
    url: str
    fetcher: str = "stealthy"
    options: Optional[Dict] = {}


class ExtractRequest(BaseModel):
    content: str
    selector: str
    fields: Dict[str, str]
    base_url: Optional[str] = None


class DownloadRequest(BaseModel):
    url: str
    filename: Optional[str] = None


# ========== CDP 浏览器管理（连接复用 + 新标签页抓取） ==========
class CDPBrowserManager:
    """
    CDP 浏览器管理器：
    - 复用 Playwright 和浏览器连接
    - 每次抓取在后台新建标签页
    - 抓完自动关闭标签页，不影响用户正在浏览的页面（包括前端UI）
    """
    _instance = None
    _playwright = None
    _browser = None
    _context = None
    _lock = None

    def __new__(cls):
        if cls._instance is None:
            import asyncio
            cls._instance = super().__new__(cls)
            cls._lock = asyncio.Lock()
        return cls._instance

    async def _ensure_connected(self):
        """确保浏览器连接已建立"""
        from playwright.async_api import async_playwright

        if self._browser and self._browser.is_connected():
            return

        if self._playwright:
            try:
                await self._playwright.stop()
            except Exception:
                pass

        self._playwright = await async_playwright().start()
        try:
            self._browser = await self._playwright.chromium.connect_over_cdp(CDP_URL)
        except Exception as exc:
            if self._playwright:
                await self._playwright.stop()
                self._playwright = None
            raise RuntimeError(
                f"无法连接到 Edge 调试端口 (9222)。\n"
                "请确认：\n"
                "1. 已通过启动脚本打开 Scrapling UI\n"
                "2. Edge 窗口已打开且未关闭\n"
                "3. 如果需要登录，请先在 Edge 中登录对应网站"
            ) from exc

        self._context = self._browser.contexts[0] if self._browser.contexts else await self._browser.new_context()

    async def fetch_in_new_tab(self, url: str):
        """在新标签页中抓取页面，抓完关闭标签页"""
        import asyncio

        async with self._lock:
            await self._ensure_connected()

            page = None
            try:
                # 在后台新建标签页（不激活，不影响用户当前浏览）
                page = await self._context.new_page()

                # 导航到目标页面
                await page.goto(url, timeout=CDP_TIMEOUT, wait_until="domcontentloaded")
                await asyncio.sleep(1.5)

                # 滚动触发懒加载
                try:
                    await page.evaluate("""
                        () => {
                            window.scrollTo(0, document.body.scrollHeight / 3);
                        }
                    """)
                    await asyncio.sleep(0.3)
                    await page.evaluate("""
                        () => {
                            window.scrollTo(0, document.body.scrollHeight * 2 / 3);
                        }
                    """)
                    await asyncio.sleep(0.3)
                    await page.evaluate("""
                        () => {
                            window.scrollTo(0, document.body.scrollHeight);
                        }
                    """)
                    await asyncio.sleep(0.5)
                    # 滚回顶部
                    await page.evaluate("window.scrollTo(0, 0)")
                    await asyncio.sleep(0.2)
                except Exception as e:
                    logger.debug(f"滚动页面失败: {e}")

                # 等待特定选择器
                wait_config = self._get_site_wait_config(url)
                if wait_config:
                    selector, timeout = wait_config
                    try:
                        await page.wait_for_selector(selector, timeout=timeout)
                        await asyncio.sleep(0.8)
                    except Exception:
                        logger.debug(f"等待选择器超时: {selector}，继续提取已有内容")

                # 获取页面内容
                html = await page.content()
                final_url = page.url

                class FetchResult:
                    pass
                result = FetchResult()
                result.html_content = html
                result.url = final_url
                result.status = 200
                result.text = ""
                return result

            finally:
                # 无论成功失败，都关闭这个临时标签页
                if page:
                    try:
                        await page.close()
                    except Exception:
                        pass

    def _get_site_wait_config(self, url: str) -> Optional[Tuple[str, int]]:
        for domain, config in SITE_WAIT_SELECTORS.items():
            if domain in url:
                return config
        return None

    async def close(self):
        try:
            if self._playwright:
                await self._playwright.stop()
        except Exception:
            pass
        self._playwright = None
        self._browser = None
        self._context = None


cdp_manager = CDPBrowserManager()


# ========== 工具函数 ==========
def _normalize_selector(selector: str) -> Tuple[str, bool]:
    selector = selector.strip()
    if selector.endswith("::text"):
        return selector[:-6].strip(), True
    return selector, False


def _fix_url(val: str, base_url: Optional[str] = None) -> str:
    if not val:
        return ""
    val = str(val).strip()
    if val.startswith(("http://", "https://")):
        return val
    if val.startswith("//"):
        return "https:" + val
    if val.startswith("/") and base_url:
        return urljoin(base_url, val)
    return val


def _is_cdp_url(url: str) -> bool:
    return any(domain in url for domain in CDP_DOMAINS)


def _load_douyin_cookies() -> Optional[List[Dict]]:
    for cookie_path in DY_COOKIE_PATHS:
        if cookie_path.exists():
            try:
                with open(cookie_path, "r", encoding="utf-8") as f:
                    raw = json.load(f)
                return [
                    {
                        "name": c["name"],
                        "value": c["value"],
                        "domain": c.get("domain", ".douyin.com"),
                        "path": c.get("path", "/")
                    }
                    for c in raw
                ]
            except (json.JSONDecodeError, KeyError, IOError) as e:
                logger.warning(f"读取抖音 cookies 失败 ({cookie_path}): {e}")
    return None


def _safe_str(val, max_len: int = MAX_TEXT_FIELD_LENGTH) -> str:
    if val is None:
        return ""
    try:
        return str(val).strip()[:max_len]
    except Exception:
        return ""


# ========== FastAPI 应用 ==========
@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Scrapling Web UI v{VERSION} 启动中...")
    yield
    await cdp_manager.close()
    logger.info("服务已关闭")


app = FastAPI(title="Scrapling Web UI", version=VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 本地应用，允许所有来源
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

FETCHER_MAP = None


def _get_fetcher_map():
    global FETCHER_MAP
    if FETCHER_MAP is None:
        from scrapling.fetchers import Fetcher, StealthyFetcher, DynamicFetcher
        FETCHER_MAP = {
            "fetcher": Fetcher,
            "stealthy": StealthyFetcher,
            "dynamic": DynamicFetcher,
        }
    return FETCHER_MAP


# ========== API 路由 ==========
@app.get("/api/health")
async def health():
    cdp_ok = False
    try:
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            s.connect(("127.0.0.1", 9222))
            cdp_ok = True
    except Exception:
        pass
    return {"status": "ok", "version": VERSION, "cdp_available": cdp_ok}


@app.post("/api/fetch")
async def fetch_page(req: FetchRequest):
    fetcher_map = _get_fetcher_map()
    fetcher_class = fetcher_map.get(req.fetcher)
    if not fetcher_class:
        raise HTTPException(400, f"未知的 fetcher 类型: {req.fetcher}")

    opts = req.options or {}
    cookies = None
    is_cdp = _is_cdp_url(req.url)

    if is_cdp and "douyin.com" in req.url:
        cookies = _load_douyin_cookies()

    try:
        if req.fetcher == "fetcher":
            fetcher = fetcher_class()
            page = await asyncio.to_thread(lambda: fetcher.get(req.url))
        elif is_cdp:
            # 使用CDP，在新标签页抓取
            logger.info(f"CDP 抓取: {req.url[:80]}...")
            page = await cdp_manager.fetch_in_new_tab(req.url)
        else:
            fetcher = fetcher_class()
            page = await asyncio.to_thread(
                lambda: fetcher.fetch(
                    req.url,
                    headless=opts.get("headless", True),
                    network_idle=opts.get("network_idle", True),
                    timeout=opts.get("timeout", DEFAULT_TIMEOUT),
                    cookies=cookies,
                )
            )

        logger.info(f"抓取成功: {req.url[:60]}... (CDP={is_cdp})")
        return {
            "success": True,
            "url": page.url,
            "content": page.html_content,
            "text": _safe_str(getattr(page, 'text', '')),
            "status_code": page.status,
            "fetcher_used": req.fetcher,
            "cdp": is_cdp,
        }
    except HTTPException:
        raise
    except RuntimeError as e:
        # CDP 连接错误，直接返回给前端
        raise HTTPException(500, str(e))
    except Exception as e:
        logger.error(f"抓取失败: {e}", exc_info=True)
        raise HTTPException(500, f"抓取失败: {str(e)}")


@app.post("/api/extract")
async def extract_data(req: ExtractRequest):
    from scrapling.parser import Adaptor

    try:
        is_youtube = (req.base_url and "youtube.com" in req.base_url) or "ytInitialData" in req.content[:3000]
        if is_youtube:
            yt_data = _extract_youtube(req.content)
            if yt_data:
                fields = list(yt_data[0].keys()) if yt_data else []
                return {
                    "success": True,
                    "count": len(yt_data),
                    "data": yt_data,
                    "selector": req.selector,
                    "fields": fields,
                }

        dy_ids = []
        if req.base_url and "douyin.com" in req.base_url:
            dy_ids = re.findall(r'waterfall_item_(\d+)', req.content)

        page = Adaptor(req.content)
        elements = page.css(req.selector)
        results = []

        for i, el in enumerate(elements):
            row = {}
            for field_name, field_selector in req.fields.items():
                row[field_name] = await _extract_field(el, field_selector, req.base_url)
            if dy_ids and i < len(dy_ids):
                row["link"] = f"https://www.douyin.com/video/{dy_ids[i]}"
            results.append(row)

        fields = list(req.fields.keys())
        if dy_ids:
            fields.append("link")

        return {
            "success": True,
            "count": len(results),
            "data": results,
            "selector": req.selector,
            "fields": fields,
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"数据提取失败: {e}", exc_info=True)
        raise HTTPException(500, f"数据提取失败: {str(e)}")


def _extract_youtube(html: str) -> Optional[List[Dict]]:
    try:
        idx = html.find("ytInitialData")
        if idx < 0:
            return None
        start = html.find("{", idx)
        depth = 0
        end = start
        for i in range(start, len(html)):
            if html[i] == "{":
                depth += 1
            elif html[i] == "}":
                depth -= 1
            if depth == 0:
                end = i + 1
                break
        data = json.loads(html[start:end])
        sections = data["contents"]["twoColumnSearchResultsRenderer"]["primaryContents"]["sectionListRenderer"]["contents"]
        results = []
        for section in sections:
            if "itemSectionRenderer" not in section:
                continue
            for item in section["itemSectionRenderer"]["contents"]:
                video_data = None
                for renderer_type in ["videoRenderer", "compactVideoRenderer"]:
                    if renderer_type in item:
                        video_data = item[renderer_type]
                        break
                if not video_data:
                    continue
                vid = video_data.get("videoId", "")
                title_parts = video_data.get("title", {}).get("runs", [])
                title = "".join(r.get("text", "") for r in title_parts)
                if not title:
                    title = video_data.get("headline", {}).get("simpleText", "")
                channel_parts = video_data.get("ownerText", {}).get("runs", [])
                channel = "".join(r.get("text", "") for r in channel_parts)
                if not channel:
                    channel_parts = video_data.get("shortBylineText", {}).get("runs", [])
                    channel = "".join(r.get("text", "") for r in channel_parts)
                views = (
                    video_data.get("shortViewCountText", {}).get("simpleText", "")
                    or video_data.get("viewCountText", {}).get("simpleText", "")
                )
                duration = video_data.get("lengthText", {}).get("simpleText", "")
                thumbs = video_data.get("thumbnail", {}).get("thumbnails", [])
                thumb = thumbs[-1].get("url", "") if thumbs else ""
                results.append({
                    "title": title,
                    "link": f"https://www.youtube.com/watch?v={vid}" if vid else "",
                    "duration": duration,
                    "channel": channel,
                    "views": views,
                    "cover": thumb,
                })
        return results if results else None
    except (json.JSONDecodeError, KeyError, IndexError) as e:
        logger.debug(f"YouTube 数据提取失败: {e}")
        return None


def _json_path(data, path: str) -> str:
    try:
        for key in path.split("."):
            if key.isdigit():
                data = data[int(key)]
            else:
                data = data.get(key, {})
        if isinstance(data, str):
            return _safe_str(data)
        if isinstance(data, dict):
            if "simpleText" in data:
                return _safe_str(data["simpleText"])
            if "runs" in data and data["runs"]:
                return _safe_str(data["runs"][0].get("text", ""))
        return _safe_str(data)
    except (KeyError, IndexError, TypeError, ValueError):
        return ""


async def _extract_field(element, field_selector: str, base_url: Optional[str] = None) -> str:
    field_selector, force_text = _normalize_selector(field_selector)

    if field_selector.startswith("~") and field_selector.endswith("~"):
        pattern = field_selector[1:-1]
        try:
            match = re.search(pattern, str(element))
            if match:
                if match.lastindex and match.lastindex >= 1:
                    return _safe_str(match.group(1))
                return _safe_str(match.group(0))
        except re.error:
            pass
        return ""

    if field_selector.startswith("@json:"):
        try:
            element_str = str(element)
            idx = element_str.find("ytInitialData")
            if idx > 0:
                start = element_str.find("{", idx)
                depth = 0
                end = start
                for i in range(start, len(element_str)):
                    if element_str[i] == "{":
                        depth += 1
                    elif element_str[i] == "}":
                        depth -= 1
                    if depth == 0:
                        end = i + 1
                        break
                data = json.loads(element_str[start:end])
                return _json_path(data, field_selector[6:])
        except (json.JSONDecodeError, IndexError):
            pass
        return ""

    if force_text and field_selector:
        try:
            elements = list(element.css(field_selector))
            if elements:
                el = elements[0]
                for method in [
                    lambda: _safe_str(el.get_all_text(strip=True)),
                    lambda: _safe_str(el.text).strip() if el.text else "",
                    lambda: _safe_str(el).strip(),
                ]:
                    try:
                        result = method()
                        if result:
                            return result
                    except Exception:
                        continue
        except Exception:
            pass
        return ""

    m_html = re.match(r'^(.+?)@html$', field_selector)
    if m_html:
        try:
            elements = list(element.css(m_html.group(1)))
            if elements:
                return _safe_str(str(elements[0]), MAX_HTML_FIELD_LENGTH)
        except Exception:
            pass
        return ""

    m_attr = re.match(r'^(.+?)@(\w+)$', field_selector)
    if m_attr:
        base_sel, attr = m_attr.group(1), m_attr.group(2)
        try:
            elements = list(element.css(base_sel))
            if elements:
                el = elements[0]
                if hasattr(el, 'attrib') and attr in el.attrib:
                    return _fix_url(el.attrib[attr], base_url)
                raw_html = str(el)
                attr_match = re.search(rf'{attr}=["\x27]([^"\x27]+)["\x27]', raw_html)
                if attr_match:
                    return _fix_url(attr_match.group(1), base_url)
        except Exception:
            pass
        return ""

    try:
        elements = list(element.css(field_selector))
        if elements:
            el = elements[0]
            for method in [
                lambda: _safe_str(el.get_all_text(strip=True)),
                lambda: _safe_str(el.text).strip() if el.text else "",
                lambda: _safe_str(el.get()).strip() if hasattr(el, 'get') else "",
            ]:
                try:
                    result = method()
                    if result:
                        return result
                except Exception:
                    continue
    except Exception:
        pass
    return ""


@app.post("/api/download")
async def download_page(req: DownloadRequest):
    fetcher_map = _get_fetcher_map()
    try:
        fetcher = fetcher_map["stealthy"]()
        page = await asyncio.to_thread(
            lambda: fetcher.fetch(
                req.url,
                headless=True,
                network_idle=True,
                timeout=DEFAULT_TIMEOUT
            )
        )
        filename = req.filename or f"page_{int(time.time())}.html"
        filepath = DOWNLOAD_DIR / filename
        raw_content = page.html_content
        bv_links = list({
            _fix_url(f"//www.bilibili.com/video/{bv}")
            for bv in set(re.findall(r'/video/(BV[\w]+)', raw_content))
        })
        img_urls = [
            _fix_url(src)
            for src in re.findall(r'<img[^>]+src=["\x27]([^"\x27]+)["\x27]', raw_content)[:30]
        ]
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"<!-- URL: {page.url} -->\n")
            f.write(f"<!-- Date: {time.strftime('%Y-%m-%d %H:%M:%S')} -->\n")
            f.write(raw_content)
        return {
            "success": True,
            "filename": filename,
            "filepath": str(filepath),
            "url": page.url,
            "size": len(raw_content),
            "media_found": {"video_links": len(bv_links), "images": len(img_urls)},
            "media_urls": {"video_links": bv_links, "images": img_urls},
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"下载失败: {e}", exc_info=True)
        raise HTTPException(500, f"下载失败: {str(e)}")


@app.get("/api/download/{filename}")
async def serve_download(filename: str):
    safe_filename = os.path.basename(filename)
    filepath = DOWNLOAD_DIR / safe_filename
    if not filepath.exists():
        raise HTTPException(404, "文件不存在")
    return FileResponse(filepath, filename=safe_filename)


@app.get("/api/status")
async def status():
    cdp_available = False
    try:
        import socket
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.settimeout(1)
            s.connect(("127.0.0.1", 9222))
            cdp_available = True
    except Exception:
        pass
    return {
        "version": VERSION,
        "cdp_available": cdp_available,
        "download_dir": str(DOWNLOAD_DIR),
    }


def _cleanup():
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            loop.create_task(cdp_manager.close())
    except Exception:
        pass
    try:
        from scrapling.fetchers import StealthyFetcher
        StealthyFetcher.cleanup()
    except Exception:
        pass


atexit.register(_cleanup)

import asyncio

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="info")
