#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""esim_monitor.py — پایش بخش رایگان esimplus.me/temporary-numbers (نسخهٔ GitHub Actions).

هر اجرا: ۲ صفحهٔ لیست را با مرورگر واقعی (زیر Xvfb) می‌خواند؛ شماره‌های «واقعاً جدید»
(افزوده‌شده در ۳ روز اخیر + صندوق کم‌پیام) را با همان فرمت و دکمه‌ها به گروه تلگرام
می‌فرستد. وضعیت در esim_state.json (کامیت‌شده در ریپو) می‌ماند. برای جلوگیری از تکرار
با مانیتور اصلی (Railway)، از /api/sms-seen هم استعلام می‌گیرد.

پیام‌های ::error:: / ::warning:: / ::notice:: در بخش «Annotations» صفحه‌ی اجرای GitHub
ظاهر می‌شوند — حتی بدون ورود به حساب قابل خواندن‌اند.

Env:
  TELEGRAM_BOT_TOKEN  توکن ربات (@Relod_RoBot)
  TELEGRAM_GROUP_ID   آیدی گروه (مثل -1003959406350)
  SMS_SYNC_URL        نشانی سرویس همگام‌سازی (پیش‌فرض https://my-premium.loc.cc/api/sms-seen)
  SMS_SYNC_TOKEN      توکن همگام‌سازی (همان SMS_SYNC_TOKEN روی Railway)
  SMS_MAX_AGE_DAYS    حداکثر سن «added» (پیش‌فرض 3)
  SMS_MAX_MESSAGES    حداکثر پیام صندوق برای جدید بودن (پیش‌فرض 5)
  ESIM_DRY            1 = فقط چاپ، بدون تلگرام
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '').strip()
TELEGRAM_GROUP_ID = os.environ.get('TELEGRAM_GROUP_ID', '').strip()
SMS_SYNC_URL = os.environ.get('SMS_SYNC_URL', 'https://my-premium.loc.cc/api/sms-seen').strip()
SMS_SYNC_TOKEN = os.environ.get('SMS_SYNC_TOKEN', '').strip()
SMS_MENTIONS = os.environ.get('SMS_MENTIONS', '@BiEtelai @s1i9a @EnemyPOV @R5chan').strip()
MAX_AGE = float(os.environ.get('SMS_MAX_AGE_DAYS', '3'))
MAX_MSGS = int(os.environ.get('SMS_MAX_MESSAGES', '5'))
DRY = os.environ.get('ESIM_DRY', '') == '1'
STATE_PATH = Path(os.environ.get('ESIM_STATE', 'esim_state.json'))
PAGES = ['https://esimplus.me/temporary-numbers', 'https://esimplus.me/temporary-numbers/2']

NAME2CC = {
    'usa': 'US', 'united states': 'US', 'canada': 'CA', 'puerto rico': 'PR',
    'united kingdom': 'GB', 'uk': 'GB', 'australia': 'AU', 'new zealand': 'NZ',
    'netherlands': 'NL', 'poland': 'PL', 'finland': 'FI', 'sweden': 'SE',
    'norway': 'NO', 'denmark': 'DK', 'germany': 'DE', 'france': 'FR', 'spain': 'ES',
    'italy': 'IT', 'portugal': 'PT', 'belgium': 'BE', 'austria': 'AT', 'switzerland': 'CH',
    'ireland': 'IE', 'mexico': 'MX', 'brazil': 'BR', 'argentina': 'AR', 'chile': 'CL',
    'colombia': 'CO', 'peru': 'PE', 'india': 'IN', 'pakistan': 'PK', 'bangladesh': 'BD',
    'indonesia': 'ID', 'malaysia': 'MY', 'philippines': 'PH', 'singapore': 'SG',
    'hong kong': 'HK', 'china': 'CN', 'japan': 'JP', 'south korea': 'KR', 'korea': 'KR',
    'vietnam': 'VN', 'thailand': 'TH', 'turkey': 'TR', 'russia': 'RU', 'ukraine': 'UA',
    'czech': 'CZ', 'czechia': 'CZ', 'czech republic': 'CZ', 'hungary': 'HU', 'romania': 'RO',
    'greece': 'GR', 'israel': 'IL', 'uae': 'AE', 'united arab emirates': 'AE',
    'saudi arabia': 'SA', 'south africa': 'ZA', 'nigeria': 'NG', 'egypt': 'EG', 'iran': 'IR',
}
FA = {
    'US': 'آمریکا', 'CA': 'کانادا', 'PR': 'پورتوریکو', 'GB': 'انگلیس', 'AU': 'استرالیا',
    'NZ': 'نیوزیلند', 'NL': 'هلند', 'PL': 'لهستان', 'FI': 'فنلاند', 'SE': 'سوئد',
    'NO': 'نروژ', 'DK': 'دانمارک', 'DE': 'آلمان', 'FR': 'فرانسه', 'ES': 'اسپانیا',
    'IT': 'ایتالیا', 'PT': 'پرتغال', 'BE': 'بلژیک', 'AT': 'اتریش', 'CH': 'سوئیس',
    'IE': 'ایرلند', 'MX': 'مکزیک', 'BR': 'برزیل', 'AR': 'آرژانتین', 'CL': 'شیلی',
    'CO': 'کلمبیا', 'PE': 'پرو', 'IN': 'هند', 'PK': 'پاکستان', 'BD': 'بنگلادش',
    'ID': 'اندونزی', 'MY': 'مالزی', 'PH': 'فیلیپین', 'SG': 'سنگاپور', 'HK': 'هنگ‌کنگ',
    'CN': 'چین', 'JP': 'ژاپن', 'KR': 'کره جنوبی', 'VN': 'ویتنام', 'TH': 'تایلند',
    'TR': 'ترکیه', 'RU': 'روسیه', 'UA': 'اوکراین', 'CZ': 'چک', 'HU': 'مجارستان',
    'RO': 'رومانی', 'GR': 'یونان', 'IL': 'اسرائیل', 'AE': 'امارات', 'SA': 'عربستان',
    'ZA': 'آفریقای جنوبی', 'NG': 'نیجریه', 'EG': 'مصر', 'IR': 'ایران',
}
SLUG2CC = {
    'united-states': 'US', 'usa': 'US', 'canada': 'CA', 'puerto-rico': 'PR',
    'united-kingdom': 'GB', 'uk': 'GB', 'australia': 'AU', 'new-zealand': 'NZ',
    'netherlands': 'NL', 'poland': 'PL', 'finland': 'FI', 'sweden': 'SE', 'norway': 'NO',
    'denmark': 'DK', 'germany': 'DE', 'france': 'FR', 'spain': 'ES', 'italy': 'IT',
    'portugal': 'PT', 'belgium': 'BE', 'austria': 'AT', 'switzerland': 'CH', 'ireland': 'IE',
    'mexico': 'MX', 'brazil': 'BR', 'argentina': 'AR', 'chile': 'CL', 'colombia': 'CO',
    'peru': 'PE', 'india': 'IN', 'pakistan': 'PK', 'bangladesh': 'BD', 'indonesia': 'ID',
    'malaysia': 'MY', 'philippines': 'PH', 'singapore': 'SG', 'hong-kong': 'HK',
    'china': 'CN', 'japan': 'JP', 'south-korea': 'KR', 'korea': 'KR', 'vietnam': 'VN',
    'thailand': 'TH', 'turkey': 'TR', 'russia': 'RU', 'ukraine': 'UA', 'czech-republic': 'CZ',
    'czechia': 'CZ', 'hungary': 'HU', 'romania': 'RO', 'greece': 'GR', 'israel': 'IL',
    'united-arab-emirates': 'AE', 'uae': 'AE', 'saudi-arabia': 'SA', 'south-africa': 'ZA',
    'nigeria': 'NG', 'egypt': 'EG', 'iran': 'IR',
}


def log(msg):
    print(f'[esim] {msg}', flush=True)


def ann(kind, msg):
    """گزارش در Annotations صفحهٔ اجرای GitHub (برای همه قابل خواندن)."""
    print(f'::{kind}::{msg}', flush=True)
    log(msg)


def flag_emoji(cc):
    if not cc or len(cc) != 2:
        return '🌐'
    return ''.join(chr(0x1F1E6 + ord(c) - 65) for c in cc.upper())


# ---------------------------------------------------------------- state
def load_state():
    try:
        st = json.loads(STATE_PATH.read_text(encoding='utf-8'))
        st.setdefault('seeded', False)
        st.setdefault('seen', {})
        return st
    except Exception:
        return {'seeded': False, 'seen': {}}


def save_state(st):
    now = time.time()
    st['seen'] = {k: v for k, v in st['seen'].items() if now - v < 14 * 86400}
    STATE_PATH.write_text(json.dumps(st, ensure_ascii=False), encoding='utf-8')


# ---------------------------------------------------------------- telegram
def tg_send(text, buttons):
    payload = {
        'chat_id': TELEGRAM_GROUP_ID, 'text': text, 'parse_mode': 'Markdown',
        'reply_markup': json.dumps(buttons, ensure_ascii=False),
    }
    data = json.dumps(payload).encode('utf-8')
    req = urllib.request.Request(
        f'https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage',
        data=data, headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read().decode()).get('ok', False)
    except Exception as ex:
        ann('error', f'telegram error: {ex}')
        return False


def build_message(num, cc, inbox_state, inbox_count):
    flag = flag_emoji(cc)
    name = FA.get((cc or '').upper(), 'نامشخص')
    if inbox_state == 'empty':
        line = 'هنگام بررسی خالی بود'
    elif inbox_state == 'count':
        line = f'هنگام بررسی {inbox_count} پیام موجود بود'
    elif inbox_state == 'has':
        line = 'هنگام بررسی پیام داشت'
    else:
        line = 'قابل بررسی نبود'
    return (
        '🎯 شماره جدید پیدا شد!\n\n'
        f'{flag} **کشور:** {name}\n'
        f'📱 **شماره:** `{num}`\n'
        f'📭 **پیام‌ها:** {line}\n\n'
        '*🌐 شماره عمومیه؛ ممکنه سریع استفاده بشه.*\n\n'
        f'{SMS_MENTIONS}'
    )


def build_buttons(num, box_url):
    return {'inline_keyboard': [[
        {'text': '🔗 لینک مستقیم باکس شماره', 'url': box_url},
        {'text': '📋 کپی شماره', 'copy_text': {'text': num}},
    ]]}


# ---------------------------------------------------------------- sync (ضد تکرار با Railway)
def sync_seen(num):
    if not SMS_SYNC_TOKEN:
        return False
    q = urllib.parse.urlencode({'num': num, 'token': SMS_SYNC_TOKEN})
    try:
        with urllib.request.urlopen(f'{SMS_SYNC_URL}?{q}', timeout=15) as r:
            return json.loads(r.read().decode()).get('seen', False)
    except Exception:
        return False


def sync_mark(num):
    if not SMS_SYNC_TOKEN:
        return
    data = json.dumps({'num': num, 'token': SMS_SYNC_TOKEN}).encode()
    req = urllib.request.Request(SMS_SYNC_URL, data=data,
                                 headers={'Content-Type': 'application/json'})
    try:
        urllib.request.urlopen(req, timeout=15).read()
    except Exception:
        pass


# ---------------------------------------------------------------- browser
def _chrome_args():
    return ['--no-sandbox', '--disable-dev-shm-usage', '--disable-gpu',
            '--window-size=1366,900', '--lang=en-US']


def open_browser():
    """مرورگر واقعی؛ اول undetected-chromedriver، در صورت شکست selenium معمولی."""
    last_err = None
    try:
        import undetected_chromedriver as uc
        opts = uc.ChromeOptions()
        for a in _chrome_args():
            opts.add_argument(a)
        d = uc.Chrome(options=opts, headless=False, use_subprocess=False)
        ann('notice', 'browser: undetected-chromedriver ok')
        return d
    except Exception as ex:
        last_err = ex
        ann('warning', f'undetected-chromedriver failed: {ex}')
    try:
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        opts = Options()
        for a in _chrome_args():
            opts.add_argument(a)
        opts.add_experimental_option('excludeSwitches', ['enable-automation'])
        d = webdriver.Chrome(options=opts)
        ann('notice', 'browser: selenium ok')
        return d
    except Exception as ex:
        ann('error', f'browser failed — uc: {last_err} | selenium: {ex}')
        raise


def _cf_blocked(driver, src):
    """آیا چالش Cloudflare هنوز فعال است؟ (بر اساس عنوان صفحه، نه متن خام HTML)"""
    t = (driver.title or '').strip().lower()
    return (not src) or t.startswith('just a moment') or t.startswith('attention required')


def _try_cf_click(driver):
    """یک بار تلاش برای کلیک چک‌باکس چالش Cloudflare (اگر iframe‌اش باشد)."""
    try:
        frames = driver.find_elements('css selector',
                                      'iframe[src*="challenges.cloudflare.com"]')
        if not frames:
            return
        driver.switch_to.frame(frames[0])
        try:
            cb = driver.find_element('css selector', 'input[type="checkbox"]')
            cb.click()
        finally:
            driver.switch_to.default_content()
    except Exception:
        try:
            driver.switch_to.default_content()
        except Exception:
            pass


def fetch(driver, url, wait=150, need_pat=r'\badded\b'):
    """رفتن به صفحه و صبر تا چالش Cloudflare باز شود."""
    driver.get(url)
    deadline = time.time() + wait
    next_click = time.time() + 20
    clicks = 0
    while time.time() < deadline:
        src = driver.page_source or ''
        if not _cf_blocked(driver, src) and re.search(need_pat, src, re.I):
            return src
        if clicks < 4 and time.time() >= next_click:
            if _try_cf_click(driver):
                clicks += 1
                log(f'cf-checkbox click #{clicks}')
            next_click = time.time() + 30
        time.sleep(2)
    return driver.page_source or ''


# ---------------------------------------------------------------- parse
AGE_RE = re.compile(r'added\s*(just now|yesterday|\d+\s*(?:minute|hour|day)s?\s+ago)',
                    re.I)
CARD_RE = re.compile(
    r'added\s*(just now|yesterday|\d+\s*(?:minute|hour|day)s?\s+ago)\s*'
    r'([A-Za-z][A-Za-z .]{2,30}?)\s*'
    r'(\+\d[\d\s()-]{6,20})', re.I)
HREF_RE = re.compile(r'href="(/temporary-numbers/([a-z-]+)/(\d{7,15}))"')


def age_to_days(txt):
    t = txt.lower().strip()
    if t == 'just now':
        return 0.0
    if t == 'yesterday':
        return 1.0
    m = re.match(r'(\d+)\s*(minute|hour|day)', t)
    if not m:
        return 999.0
    n, unit = int(m.group(1)), m.group(2)
    return n / 1440 if unit == 'minute' else n / 24 if unit == 'hour' else float(n)


def parse(html):
    """کارت‌ها: «added X ago | کشور | +شماره | Open → /temporary-numbers/<slug>/<digits>»"""
    flat = re.sub(r'<script[\s\S]*?</script>|<style[\s\S]*?</style>', ' ', html or '')
    flat = re.sub(r'<[^>]+>', ' ', flat)
    flat = re.sub(r'\s+', ' ', flat)
    cards = CARD_RE.findall(flat)
    hrefs = HREF_RE.findall(html or '')
    out = []
    for i, h in enumerate(hrefs):
        path, slug, digits = h
        num = '+' + digits
        age, country = 999.0, ''
        if i < len(cards):
            age = age_to_days(cards[i][0])
            country = cards[i][1].strip()
        cc = SLUG2CC.get(slug) or NAME2CC.get(country.lower(), '')
        out.append({
            'num': num, 'cc': cc, 'country': country, 'age': age,
            'box': 'https://esimplus.me' + path,
        })
    seen, uniq = set(), []
    for e in out:
        if e['num'] not in seen:
            seen.add(e['num'])
            uniq.append(e)
    return uniq


def probe_inbox(driver, box_url):
    """شمارش پیام‌های صندوق از صفحه‌ی باکس."""
    try:
        src = fetch(driver, box_url, wait=90, need_pat=r'message')
        t = re.sub(r'<[^>]+>', ' ', re.sub(r'<script[\s\S]*?</script>', ' ', src))
        t = re.sub(r'\s+', ' ', t)
        if re.search(r'no messages yet', t, re.I):
            return 'empty', 0
        n = len(re.findall(r'\b\d+\s*(?:seconds?|minutes?|hours?|days?)\s+ago', t, re.I))
        if n:
            return 'count', n
        return 'has', None
    except Exception:
        return 'unknown', None


# ---------------------------------------------------------------- main
def main():
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_GROUP_ID:
        ann('error', 'TELEGRAM_BOT_TOKEN / TELEGRAM_GROUP_ID تنظیم نشده (Secrets را چک کن)')
        return 1
    if not SMS_SYNC_TOKEN:
        ann('warning', 'SMS_SYNC_TOKEN تنظیم نشده — ضد تکرار با Railway کار نمی‌کند')
    state = load_state()
    save_state(state)  # فایل وضعیت از همین ابتدا وجود داشته باشد
    first = not state['seeded'] or not state['seen']  # seen خالی = هنوز خط پایه واقعی نداریم
    try:
        driver = open_browser()
    except Exception as ex:
        ann('error', f'مرورگر باز نشد: {ex}')
        return 1
    announced = 0
    try:
        for page in PAGES:
            html = fetch(driver, page)
            if _cf_blocked(driver, html):
                log(f'retry {page}')
                time.sleep(3)
                html = fetch(driver, page, wait=90)
            if _cf_blocked(driver, html):
                ann('warning', f'چالش Cloudflare حل نشد: {page} | title={driver.title!r} | url={driver.current_url}')
                continue
            entries = parse(html)
            log(f'{page}: {len(entries)} شماره در لیست')
            for e in entries:
                if e['num'] in state['seen']:
                    continue
                if first:
                    state['seen'][e['num']] = time.time()  # خط پایه — بی‌صدا
                    continue
                if sync_seen(e['num']):
                    state['seen'][e['num']] = time.time()
                    continue
                if e['age'] > MAX_AGE:
                    state['seen'][e['num']] = time.time()
                    continue
                istate, icount = probe_inbox(driver, e['box'])
                if isinstance(icount, int) and icount > MAX_MSGS:
                    state['seen'][e['num']] = time.time()
                    sync_mark(e['num'])
                    continue
                text = build_message(e['num'], e['cc'], istate, icount)
                if DRY:
                    ann('notice', f'DRY: would send {e["num"]} ({e["cc"]})')
                    log('پیام:\n' + text)
                    log('دکمه‌ها: ' + json.dumps(build_buttons(e['num'], e['box']), ensure_ascii=False))
                else:
                    ok = tg_send(text, build_buttons(e['num'], e['box']))
                    if not ok:
                        ann('error', f'ارسال تلگرام نشد: {e["num"]}')
                        continue
                    ann('notice', f'sent {e["num"]} ({e["cc"]})')
                    announced += 1
                    time.sleep(1.2)
                state['seen'][e['num']] = time.time()
                sync_mark(e['num'])
            save_state(state)
        if first:
            state['seeded'] = True
            save_state(state)
            ann('notice', f'خط پایه ثبت شد: {len(state["seen"])} شماره (بی‌صدا)')
        ann('notice', f'پایان اجرا — اعلام‌ها: {announced}')
    finally:
        try:
            driver.quit()
        except Exception:
            pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
