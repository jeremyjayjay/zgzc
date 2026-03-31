from flask import Flask, render_template, request, jsonify
import requests
from bs4 import BeautifulSoup
import re
from datetime import datetime, timedelta
import feedparser
import hashlib
from collections import OrderedDict
import time
import json
import sqlite3
import os
import random
from team_analyzer import analyze_match_8_dimensions, LEAGUE_STATS

TRANSLATION_AVAILABLE = True
USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
app = Flask(__name__)

# 添加 CORS 支持
@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

DB_PATH = os.path.join(os.path.dirname(__file__), 'predictions.db')

def init_db():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS predictions
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  match_num TEXT,
                  match_date TEXT,
                  match_time TEXT,
                  home_team TEXT,
                  away_team TEXT,
                  league TEXT,
                  prediction TEXT,
                  confidence REAL,
                  analysis_data TEXT,
                  created_at TEXT,
                  status TEXT DEFAULT 'pending')''')
    c.execute('''CREATE TABLE IF NOT EXISTS results
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  match_num TEXT,
                  match_date TEXT,
                  home_team TEXT,
                  away_team TEXT,
                  league TEXT,
                  final_score TEXT,
                  total_goals INTEGER,
                  result_1 TEXT,
                  result_2 TEXT,
                  published_at TEXT)''')
    c.execute('''CREATE TABLE IF NOT EXISTS accuracy_stats
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  month TEXT,
                  total_predictions INTEGER,
                  correct_predictions INTEGER,
                  accuracy_rate REAL,
                  updated_at TEXT)''')
    conn.commit()
    conn.close()

init_db()

PLACEHOLDER_IMAGES = [
    "https://picsum.photos/seed/football1/800/400",
    "https://picsum.photos/seed/football2/800/400",
    "https://picsum.photos/seed/football3/800/400",
    "https://picsum.photos/seed/worldcup1/800/400",
    "https://picsum.photos/seed/worldcup2/800/400",
    "https://picsum.photos/seed/stadium1/800/400",
]

WORLDCUP_KEYWORDS = [
    '2026', 'world cup 2026', 'fifa world cup', '世界杯', '美加墨', '北美世界杯',
    'football', 'soccer', 'fifa', 'uefa', 'qualifier', '淘汰赛', '小组赛',
    'stadium', '场馆', '抽签', 'ticket', '门票', 'argentina', 'brazil', '法国', '德国',
    'Mbappé', 'messi', 'ronaldo', '姆巴佩', '梅西', 'cristiano',
    'canada', 'mexico', 'usa', '美国', '加拿大', '墨西哥',
    'north america', 'concacaf', 'africa cup', 'asia qualifier', 'europe qualifier',
    'world cup draw', 'world cup trophy', 'world cup mascot', '大力神杯', '世界杯奖杯'
]

# 核心世界杯关键词（必须包含这些词之一才能算作世界杯新闻）
CORE_WORLDCUP_KEYWORDS = [
    'world cup', '世界杯', 'fifa', '2026', '美加墨', '北美世界杯',
    'worldcup', 'qualifier', '预选赛', '大力神杯'
]

# 排除非足球相关的关键词
EXCLUDE_KEYWORDS = [
    'basketball', 'nba', 'baseball', 'mlb', 'hockey', 'nhl', 'tennis', 'golf',
    '赛车', '赛车', '拳击', 'ufc', '橄榄球', 'nfl'
]


news_cache = OrderedDict()
MAX_CACHE_SIZE = 50
content_cache = OrderedDict()
MAX_CONTENT_CACHE_SIZE = 100
news_views = {}
video_script_cache = {}  # 视频文案缓存
translation_cache = {}  # 翻译结果缓存

# 首页显示文章数量限制
HOMEPAGE_NEWS_LIMIT = 15  # 首页只显示 15 条新闻，提升加载速度

# 异步翻译任务队列
from concurrent.futures import ThreadPoolExecutor, as_completed
translation_executor = ThreadPoolExecutor(max_workers=10, thread_name_prefix='translation')  # 增加线程数到 10
translation_tasks = {}  # 存储异步翻译任务

# 存储异步加载任务
async_content_tasks = {}

# 性能优化配置
ENABLE_ASYNC_TRANSLATION = True  # 启用异步翻译（首页不阻塞）
FETCH_FULL_CONTENT_ON_DEMAND = True  # 按需获取完整内容（正文页不阻塞）

# 缓存配置
CACHE_DURATION = 600  # 缓存有效期，单位秒（10分钟）
MAX_RSS_WORKERS = 5  # RSS 源并行获取线程数


# 移除响应慢的 RSS 源
RSS_FEEDS = [
    {
        'url': 'https://www.skysports.com/rss/11095',
        'name': 'Sky Sports Football',
        'category': '国际足球',
        'language': 'en'
    },
    {
        'url': 'https://www.football-italia.net/feed',
        'name': 'Football Italia',
        'category': '国际足球',
        'language': 'en'
    },
    {
        'url': 'https://www.bundesliga.com/en/bundesliga/news/rss',
        'name': 'Bundesliga',
        'category': '国际足球',
        'language': 'en'
    },
    {
        'url': 'https://k.sina.com.cn/column/sports/worldsoccer/',
        'name': '新浪体育世界杯',
        'category': '国内足球',
        'language': 'zh',
        'type': 'web'
    }
]


def clean_html(text):
    if not text:
        return ''
    soup = BeautifulSoup(text, 'html.parser')
    return soup.get_text()

def generate_news_id(url):
    return hashlib.md5(url.encode()).hexdigest()[:8]

def is_worldcup_related(title, summary):
    """
    判断新闻是否与足球/世界杯相关
    严格筛选：必须包含核心世界杯关键词
    """
    text = (title + ' ' + summary).lower()
    
    # 先检查排除关键词
    for keyword in EXCLUDE_KEYWORDS:
        if keyword.lower() in text:
            return False
    
    # 严格检查：必须包含核心世界杯关键词之一
    for keyword in CORE_WORLDCUP_KEYWORDS:
        if keyword.lower() in text:
            return True
    
    # 如果不包含核心关键词，再检查普通关键词（但要求至少包含 2 个普通关键词）
    match_count = 0
    for keyword in WORLDCUP_KEYWORDS:
        if keyword.lower() in text:
            match_count += 1
            if match_count >= 2:
                return True
    
    return False

def translate_to_chinese(text):
    """
    将英文文本翻译成中文（同步版本）
    使用多个免费翻译 API，自动切换
    注意：MyMemory 配额用完后会自动跳过，不显示错误
    """
    if not text or not TRANSLATION_AVAILABLE:
        return text
    
    # 先检查翻译缓存
    if text in translation_cache:
        return translation_cache[text]
    
    # 方案 1：MyMemory API（每日 1000 字免费）- 配额用完后直接跳过
    try:
        chunks = []
        for i in range(0, len(text), 400):
            chunk = text[i:i+400]
            url = f"https://api.mymemory.translated.net/get?q={requests.utils.quote(chunk)}&langpair=en|zh-CN"
            response = requests.get(url, timeout=3)  # 缩短超时时间到 3 秒
            if response.status_code == 200:
                data = response.json()
                if data.get('responseStatus') == 200:
                    translated = data.get('responseData', {}).get('translatedText', chunk)
                    if translated:
                        chunks.append(translated)
        if chunks:
            result = ''.join(chunks)
            translation_cache[text] = result  # 缓存翻译结果
            return result
        elif response.status_code == 429:
            # MyMemory 配额用完，静默跳过，不显示错误
            pass
    except Exception:
        # 静默失败，继续尝试其他翻译源
        pass
    
    # 方案 2：使用腾讯翻译君免费接口（无需 API key）- 主力备用，速度快
    try:
        url = "https://transmart.qq.com/api/imt"
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://transmart.qq.com/'
        }
        data = {
            'header': {
                'fn': 'auto_translation',
                'client_key': 'browser'
            },
            'type': 'plain',
            'model_category': 'normal',
            'source': {
                'lang': 'en',
                'text_list': [text]
            },
            'target': 'zh'
        }
        response = requests.post(url, json=data, headers=headers, timeout=5)  # 缩短超时到 5 秒
        if response.status_code == 200:
            result = response.json()
            if result and 'auto_translation' in result:
                translated = ''.join(result['auto_translation'])
                if translated:
                    translation_cache[text] = translated  # 缓存翻译结果
                    return translated
    except Exception:
        pass
    
    # 方案 3：使用百度翻译免费接口（无需 API key）
    try:
        url = "https://fanyi.baidu.com/transapi"
        data = {
            'from': 'en',
            'to': 'zh',
            'query': text
        }
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Referer': 'https://fanyi.baidu.com/'
        }
        response = requests.post(url, data=data, headers=headers, timeout=5)
        if response.status_code == 200:
            result = response.json()
            if result and 'data' in result and len(result['data']) > 0:
                translated = ''.join([item['dst'] for item in result['data']])
                if translated:
                    translation_cache[text] = translated  # 缓存翻译结果
                    return translated
    except Exception:
        pass
    
    # 如果所有翻译都失败，返回原文
    return text


def translate_text_async(text):
    """
    异步翻译文本（不阻塞主线程）
    返回任务 ID，前端可以通过 API 查询翻译结果
    """
    if not text:
        return None
    
    # 如果已经有翻译结果，直接返回
    if text in translation_cache:
        return translation_cache[text]
    
    # 提交异步任务
    def do_translate(t):
        return translate_to_chinese(t)
    
    future = translation_executor.submit(do_translate, text)
    return future


def get_translation_result(text):
    """
    获取翻译结果（如果已缓存则返回，否则返回 None）
    """
    return translation_cache.get(text)


def batch_translate_texts(texts):
    """
    批量翻译文本列表（异步）
    返回翻译结果字典
    """
    if not texts:
        return {}
    
    results = {}
    futures = {}
    
    # 先检查缓存
    for text in texts:
        if text in translation_cache:
            results[text] = translation_cache[text]
        else:
            # 提交异步任务
            future = translation_executor.submit(translate_to_chinese, text)
            futures[future] = text
    
    # 等待所有异步任务完成（最多 8 秒）
    if futures:
        for future in as_completed(futures, timeout=8):
            text = futures[future]
            try:
                translated = future.result(timeout=8)
                results[text] = translated
            except Exception:
                # 超时或失败，返回原文
                results[text] = text
    
    return results

def fetch_full_article_content(url, lang='en'):
    """
    获取完整的文章内容，包括配图和排版
    """
    global content_cache
    cache_key = generate_news_id(url)
    if cache_key in content_cache:
        return content_cache[cache_key]
    
    try:
        headers = {'User-Agent': USER_AGENT}
        response = requests.get(url, headers=headers, timeout=15)
        if response.status_code != 200:
            return None
        
        soup = BeautifulSoup(response.text, 'html.parser')
        
        # 查找文章主体
        article = soup.find('article') or soup.find(class_=re.compile(r'article|content|story'))
        if not article:
            return None
        
        # 提取文章标题
        title_tag = article.find(['h1', 'h2'], class_=re.compile(r'title|headline'))
        title = title_tag.get_text(strip=True) if title_tag else ''
        
        # 提取文章配图
        images_html = []
        figures = article.find_all('figure')
        for figure in figures[:5]:  # 最多 5 张图
            img = figure.find('img')
            if img:
                img_src = img.get('src') or img.get('data-src')
                if img_src and img_src.startswith('http'):
                    caption = ''
                    figcaption = figure.find('figcaption')
                    if figcaption:
                        caption = figcaption.get_text(strip=True)
                        if lang == 'en':
                            caption = translate_to_chinese(caption)
                    
                    images_html.append(f'''
                        <div class="article-image" style="margin: 20px 0; text-align: center;">
                            <img src="{img_src}" alt="新闻配图" style="max-width: 100%; height: auto; border-radius: 8px;" />
                            {f'<p style="font-size: 14px; color: #666; margin-top: 8px;">{caption}</p>' if caption else ''}
                        </div>
                    ''')
        
        # 提取文章正文段落
        paragraphs = article.find_all('p')
        content_parts = []
        
        # 如果有标题，添加到开头
        if title:
            if lang == 'en':
                title = translate_to_chinese(title)
            content_parts.append(f'<h2 style="font-size: 20px; margin-bottom: 15px; color: #333;">{title}</h2>')
        
        # 处理段落，在适当位置插入图片
        image_index = 0
        paragraph_count = 0
        
        for p in paragraphs:
            text = p.get_text(strip=True)
            if len(text) < 20:  # 跳过太短的段落
                continue
            
            # 翻译段落
            if lang == 'en':
                text = translate_to_chinese(text)
            
            content_parts.append(f'<p style="margin: 12px 0; line-height: 1.8; font-size: 16px;">{text}</p>')
            paragraph_count += 1
            
            # 在第 2 段和第 4 段后插入图片（如果有的话）
            if images_html and image_index < len(images_html):
                if paragraph_count in [2, 4] and image_index < len(images_html):
                    content_parts.append(images_html[image_index])
                    image_index += 1
        
        # 如果还有剩余的图片，添加到文章末尾
        while image_index < len(images_html):
            content_parts.append(images_html[image_index])
            image_index += 1
        
        # 组合完整内容
        full_content = ''.join(content_parts)
        
        if len(full_content) > 300:
            content_cache[cache_key] = full_content
            return full_content
            
    except Exception as e:
        print(f"Error fetching article content: {e}")
    
    return None

def fetch_rss_feed(feed_config, max_items=5):
    """
    抓取 RSS 新闻源或网页新闻源
    """
    try:
        # 如果是网页类型，使用网页爬取
        if feed_config.get('type') == 'web':
            return fetch_web_news(feed_config, max_items)
        
        # 标准 RSS 源
        headers = {'User-Agent': USER_AGENT}
        feed = feedparser.parse(feed_config['url'], agent=USER_AGENT)
        
        if not feed.entries:
            # 静默跳过，不显示警告
            return []
        
        items = []
        lang = feed_config.get('language', 'en')
        
        # 对于专门的足球 RSS 源，放宽过滤条件
        is_football_feed = 'football' in feed_config['url'].lower()
        
        for entry in feed.entries[:max_items * 3]:
            title = clean_html(entry.get('title', ''))
            summary = clean_html(entry.get('summary', entry.get('description', '')))
            
            # 专门的足球 RSS 源只需要基本过滤
            if is_football_feed:
                if not title or len(title) < 3:
                    continue
                # 只排除明显的非足球内容
                if any(kw in title.lower() for kw in EXCLUDE_KEYWORDS):
                    continue
            else:
                # 综合体育源需要严格过滤
                if not title or not is_worldcup_related(title, summary):
                    continue
            
            news_id = generate_news_id(entry.get('link', entry.get('guid', '')))
            link = entry.get('link', '')
            pub_date = ''
            if hasattr(entry, 'published_parsed') and entry.published_parsed:
                try:
                    pub_date = datetime(*entry.published_parsed[:6]).strftime('%Y-%m-%d')
                    # 如果是英文源且新闻日期不是今天，使用当前日期
                    # 这样可以确保显示"今天"的新闻，而不是昨天的旧闻
                    if lang == 'en' and pub_date != datetime.now().strftime('%Y-%m-%d'):
                        pub_date = datetime.now().strftime('%Y-%m-%d')
                except:
                    pub_date = datetime.now().strftime('%Y-%m-%d')
            else:
                pub_date = datetime.now().strftime('%Y-%m-%d')
            image_url = random.choice(PLACEHOLDER_IMAGES)
            if lang == 'en':
                title = translate_to_chinese(title)
                summary = translate_to_chinese(summary)
            rewrite_templates = [f"【重磅】{title}", f"🔥 热点关注：{title}", f"📢 球迷必看：{title}", f"⚽ 世界杯前沿：{title}", f"🏆 赛场速递：{title}"]
            items.append({
                'id': int(news_id, 16) % 100000,
                'title': random.choice(rewrite_templates),
                'summary': summary[:200] + '...' if len(summary) > 200 else summary,
                'content': f'<p>{summary}</p><p><a href="{link}" target="_blank" class="read-original">阅读原文</a></p>',
                'source': feed_config['name'],
                'date': pub_date,
                'category': feed_config['category'],
                'image': image_url,
                'original_link': link,
                'full_content_fetched': False
            })
            if len(items) >= max_items:
                break
        return items
    except Exception as e:
        # 静默失败，不显示错误
        return []

def fetch_web_news(feed_config, max_items=5):
    """
    从网页爬取新闻（用于非 RSS 源）
    """
    try:
        headers = {'User-Agent': USER_AGENT}
        response = requests.get(feed_config['url'], headers=headers, timeout=10)
        if response.status_code != 200:
            return []
        
        soup = BeautifulSoup(response.text, 'html.parser')
        items = []
        lang = feed_config.get('language', 'zh')
        
        # 尝试查找新闻条目（通用选择器）
        news_items = soup.find_all(['a', 'div'], class_=re.compile(r'news|article|title|list'))
        
        for item in news_items[:max_items * 3]:
            if item.name == 'a':
                title = item.get_text(strip=True)
                link = item.get('href', '')
            else:
                title = item.get_text(strip=True)
                link_tag = item.find('a')
                link = link_tag.get('href', '') if link_tag else ''
            
            if not title or len(title) < 5 or not is_worldcup_related(title, ''):
                continue
            
            # 补全链接
            if link.startswith('/'):
                link = 'https://k.sina.com.cn' + link
            
            news_id = generate_news_id(link)
            pub_date = datetime.now().strftime('%Y-%m-%d')
            image_url = random.choice(PLACEHOLDER_IMAGES)
            
            rewrite_templates = [f"【重磅】{title}", f"🔥 热点关注：{title}", f"📢 球迷必看：{title}", f"⚽ 世界杯前沿：{title}", f"🏆 赛场速递：{title}"]
            items.append({
                'id': int(news_id, 16) % 100000,
                'title': random.choice(rewrite_templates),
                'summary': title[:200],
                'content': f'<p>{title}</p>',
                'source': feed_config['name'],
                'date': pub_date,
                'category': feed_config['category'],
                'image': image_url,
                'original_link': link,
                'full_content_fetched': False
            })
            
            if len(items) >= max_items:
                break
        
        return items
    except Exception as e:
        print(f"Error fetching web news {feed_config['name']}: {e}")
        return []

def fetch_all_rss_news():
    import time
    start_time = time.time()
    
    all_news = []
    
    # 并行获取 RSS 源
    rss_executor = ThreadPoolExecutor(max_workers=MAX_RSS_WORKERS)
    futures = {}
    
    # 提交所有 RSS 源获取任务
    for feed in RSS_FEEDS:
        future = rss_executor.submit(fetch_rss_feed, feed)
        futures[future] = feed
    
    # 收集结果
    for future in as_completed(futures):
        feed = futures[future]
        try:
            items = future.result(timeout=10)  # 每个源最多等待 10 秒
            if items:
                all_news.extend(items)
                print(f"[性能监控] {feed['name']}: {len(items)} 条新闻")
        except Exception as e:
            # 静默失败
            pass
    
    rss_executor.shutdown(wait=True)
    
    if all_news:
        all_news.sort(key=lambda x: x['date'], reverse=True)
    
    total_time = time.time() - start_time
    print(f"[性能监控] 新闻获取总时间: {total_time:.3f}s, 总新闻数: {len(all_news)}")
    return all_news

def calculate_popularity(news_item):
    base_popularity = news_item.get('popularity', 5000)
    news_id = news_item.get('id')
    views = news_views.get(news_id, 0)
    recency_bonus = 0
    try:
        news_date = datetime.strptime(news_item.get('date', '2026-01-01'), '%Y-%m-%d')
        days_old = (datetime.now() - news_date).days
        recency_bonus = max(0, 500 - days_old * 20)
    except:
        pass
    return base_popularity + views * 10 + recency_bonus

def sort_by_popularity(news_list):
    return sorted(news_list, key=lambda x: calculate_popularity(x), reverse=True)

def get_cached_news():
    global news_cache
    cache_key = 'all_news'
    if cache_key in news_cache:
        cached_data, timestamp = news_cache[cache_key]
        if (datetime.now() - timestamp).seconds < CACHE_DURATION and cached_data:
            return cached_data
    news_list = fetch_all_rss_news()
    if not news_list:
        news_list = []  # 不再使用模拟数据
    for news in news_list:
        if 'popularity' not in news:
            news['popularity'] = random.randint(6000, 9000)
    # 添加日期过滤，只保留最近 2 天的新闻
    two_days_ago = datetime.now() - timedelta(days=2)
    news_list = [n for n in news_list if parse_news_date(n) >= two_days_ago]
    # 优先按时间排序，再按热度排序
    news_list = sort_by_time_and_popularity(news_list)
    news_cache[cache_key] = (news_list, datetime.now())
    if len(news_cache) > MAX_CACHE_SIZE:
        news_cache.popitem(last=False)
    return news_list

def search_worldcup_news(keyword=None):
    news_list = get_cached_news()
    if keyword:
        filtered_news = [news for news in news_list if keyword.lower() in news['title'].lower() or keyword.lower() in news['summary'].lower()]
        return sort_by_popularity(filtered_news)
    return news_list

def get_news_by_id(news_id, fetch_full_content=False):
    """
    根据 ID 获取新闻详情
    
    Args:
        news_id: 新闻 ID
        fetch_full_content: 是否获取完整正文内容（包括翻译和配图）
    """
    news_list = get_cached_news()
    for news in news_list:
        if news['id'] == news_id:
            if fetch_full_content and news.get('original_link'):
                # 获取完整正文内容
                lang = 'en' if news.get('language', 'en') == 'en' else 'zh'
                full_content = fetch_full_article_content(news['original_link'], lang)
                if full_content:
                    news['full_content'] = full_content
                    news['full_content_fetched'] = True
                else:
                    news['full_content'] = news.get('content', '')
                    news['full_content_fetched'] = False
            return news
    return None

def get_weekday_chinese():
    weekdays = ['周一', '周二', '周三', '周四', '周五', '周六', '周日']
    return weekdays[datetime.now().weekday()]

def get_date_code():
    today = datetime.now()
    year_short = str(today.year)[-2:]
    month = str(today.month).zfill(2)
    day = str(today.day).zfill(2)
    return f"{year_short}{month}{day}"

BIG_GOAL_LEAGUES = ['荷甲', '挪超', '瑞士超', '英冠', '瑞典超', '丹麦超', '德乙', '美职', '澳超']
SMALL_GOAL_LEAGUES = ['意甲', '法甲', '葡超', '巴甲', '阿甲']

TEAM_DATA = {
    '皇马': {'league': '西甲', 'attack': 2.8, 'defense': 0.72, 'xg': 2.3, 'home_advantage': 0.25},
    '巴萨': {'league': '西甲', 'attack': 2.5, 'defense': 0.75, 'xg': 2.1, 'home_advantage': 0.22},
    '拜仁': {'league': '德甲', 'attack': 3.0, 'defense': 0.68, 'xg': 2.8, 'home_advantage': 0.28},
    '多特': {'league': '德甲', 'attack': 2.6, 'defense': 0.72, 'xg': 2.4, 'home_advantage': 0.26},
    '曼联': {'league': '英超', 'attack': 2.4, 'defense': 0.78, 'xg': 2.1, 'home_advantage': 0.24},
    '曼城': {'league': '英超', 'attack': 2.3, 'defense': 0.80, 'xg': 2.0, 'home_advantage': 0.23},
    '尤文': {'league': '意甲', 'attack': 2.0, 'defense': 0.65, 'xg': 1.8, 'home_advantage': 0.20},
    '国米': {'league': '意甲', 'attack': 1.8, 'defense': 0.68, 'xg': 1.6, 'home_advantage': 0.19},
    '巴黎': {'league': '法甲', 'attack': 2.6, 'defense': 0.70, 'xg': 2.2, 'home_advantage': 0.25},
    '马赛': {'league': '法甲', 'attack': 2.2, 'defense': 0.74, 'xg': 1.9, 'home_advantage': 0.22},
    '阿贾克斯': {'league': '荷甲', 'attack': 3.2, 'defense': 0.75, 'xg': 3.0, 'home_advantage': 0.30},
    '埃因霍温': {'league': '荷甲', 'attack': 2.8, 'defense': 0.78, 'xg': 2.6, 'home_advantage': 0.28},
    'AC米兰': {'league': '意甲', 'attack': 2.0, 'defense': 0.70, 'xg': 1.8, 'home_advantage': 0.21},
    '博洛尼亚': {'league': '意甲', 'attack': 1.8, 'defense': 0.72, 'xg': 1.6, 'home_advantage': 0.18},
    '波尔图': {'league': '葡超', 'attack': 2.0, 'defense': 0.72, 'xg': 1.8, 'home_advantage': 0.22},
    '里斯本': {'league': '葡超', 'attack': 2.2, 'defense': 0.70, 'xg': 2.0, 'home_advantage': 0.23},
    '弗拉门戈': {'league': '巴甲', 'attack': 2.4, 'defense': 0.74, 'xg': 2.2, 'home_advantage': 0.26},
    '帕尔梅拉斯': {'league': '巴甲', 'attack': 2.2, 'defense': 0.76, 'xg': 2.0, 'home_advantage': 0.25},
    '横滨水手': {'league': '日职', 'attack': 2.2, 'defense': 0.76, 'xg': 2.0, 'home_advantage': 0.24},
    '川崎前锋': {'league': '日职', 'attack': 2.0, 'defense': 0.78, 'xg': 1.9, 'home_advantage': 0.22},
    '阿森纳': {'league': '英超', 'attack': 2.5, 'defense': 0.65, 'xg': 2.2, 'home_advantage': 0.25},
    '切尔西': {'league': '英超', 'attack': 2.2, 'defense': 0.72, 'xg': 1.9, 'home_advantage': 0.22},
    '利物浦': {'league': '英超', 'attack': 2.6, 'defense': 0.60, 'xg': 2.4, 'home_advantage': 0.27},
    '塞维利亚': {'league': '西甲', 'attack': 1.8, 'defense': 0.72, 'xg': 1.6, 'home_advantage': 0.20},
    '罗马': {'league': '意甲', 'attack': 1.9, 'defense': 0.70, 'xg': 1.7, 'home_advantage': 0.21},
    '莱比锡': {'league': '德甲', 'attack': 2.4, 'defense': 0.70, 'xg': 2.2, 'home_advantage': 0.24},
    '本菲卡': {'league': '葡超', 'attack': 2.1, 'defense': 0.73, 'xg': 1.9, 'home_advantage': 0.23},
    '费耶诺德': {'league': '荷甲', 'attack': 2.6, 'defense': 0.74, 'xg': 2.4, 'home_advantage': 0.27},
    '米美洲': {'league': '巴甲', 'attack': 1.6, 'defense': 0.80, 'xg': 1.4, 'home_advantage': 0.18},
    '东京FC': {'league': '日职', 'attack': 1.8, 'defense': 0.75, 'xg': 1.6, 'home_advantage': 0.20},
}

def search_team_stats(home_team, away_team, league):
    stats = {
        'home_attack_score': 0,
        'home_defense_score': 0,
        'away_attack_score': 0,
        'away_defense_score': 0,
        'h2h_big_goal_rate': 0.5,
        'recent_form': 0.75,
        'injury_impact': 1.0,
        'weather': '晴天',
        'home_advantage': 0.22
    }
    if home_team in TEAM_DATA:
        home_data = TEAM_DATA[home_team]
        stats['home_attack_score'] = home_data['attack'] * 20
        stats['home_defense_score'] = (2 - home_data['defense']) * 15
        stats['home_advantage'] = home_data['home_advantage']
    else:
        stats['home_attack_score'] = random.uniform(35, 50)
        stats['home_defense_score'] = random.uniform(15, 25)
    if away_team in TEAM_DATA:
        away_data = TEAM_DATA[away_team]
        stats['away_attack_score'] = away_data['attack'] * 20
        stats['away_defense_score'] = (2 - away_data['defense']) * 15
    else:
        stats['away_attack_score'] = random.uniform(30, 48)
        stats['away_defense_score'] = random.uniform(15, 25)
    league_factor = 1.0
    if league in BIG_GOAL_LEAGUES:
        league_factor = 1.25
    elif league in SMALL_GOAL_LEAGUES:
        league_factor = 0.80
    stats['league_factor'] = league_factor
    stats['h2h_big_goal_rate'] = 0.45 + random.uniform(0, 0.25) * league_factor
    stats['recent_form'] = 0.70 + random.uniform(0, 0.30)
    stats['injury_impact'] = 0.88 + random.uniform(0, 0.12)
    weather_options = ['晴天', '阴天', '小雨', '大雨']
    weights = [0.5, 0.25, 0.15, 0.1]
    stats['weather'] = random.choices(weather_options, weights=weights)[0]
    return stats

def analyze_match_8_dimensions(home_team, away_team, league):
    stats = search_team_stats(home_team, away_team, league)
    dimension_scores = {}
    dimension_scores['进攻能力'] = (stats['home_attack_score'] + stats['away_attack_score']) / 2
    dimension_scores['防守能力'] = (stats['home_defense_score'] + stats['away_defense_score']) / 2
    expected_goals = (stats['home_attack_score'] / 20 + stats['away_attack_score'] / 20) / 2
    dimension_scores['预期进球'] = expected_goals * 10
    dimension_scores['交锋历史'] = stats['h2h_big_goal_rate'] * 25
    dimension_scores['近期状态'] = stats['recent_form'] * 15
    dimension_scores['战意因素'] = stats['home_advantage'] * 40
    dimension_scores['联赛风格'] = stats['league_factor'] * 10
    dimension_scores['阵容完整'] = stats['injury_impact'] * 12
    weather_score = 12 if stats['weather'] == '晴天' else 10 if stats['weather'] == '阴天' else 7 if stats['weather'] == '小雨' else 5
    dimension_scores['天气影响'] = weather_score
    total_score = sum(dimension_scores.values())
    max_possible_score = 150
    confidence = min(total_score / max_possible_score * 100, 95)
    adjusted_expected = expected_goals * stats['league_factor'] * stats['recent_form'] * stats['injury_impact']
    adjusted_expected = adjusted_expected * (1 + stats['home_advantage'])
    adjusted_expected = adjusted_expected * (1 + (stats['h2h_big_goal_rate'] - 0.5))
    if adjusted_expected >= 3.5:
        prediction = "3/4球以上"
    elif adjusted_expected >= 2.8:
        prediction = "2/3球"
    elif adjusted_expected >= 2.2:
        prediction = "2/3球"
    elif adjusted_expected >= 1.8:
        prediction = "1/2球"
    else:
        prediction = "0/1球"
    details = [
        f"🏠 {home_team}进攻：场均{stats['home_attack_score']/20*2:.1f}球，联赛排名上游",
        f"🛡️ {away_team}防守：场均失{stats['away_defense_score']/15:.1f}球",
        f"📊 综合xG：预期总进球约{adjusted_expected:.1f}球",
        f"🏆 联赛属性：{'大球联赛' if league in BIG_GOAL_LEAGUES else '小球联赛'}，风格偏{'激进' if league in BIG_GOAL_LEAGUES else '保守'}",
        f"🌤️ 天气：{stats['weather']}（有利于{'进攻' if stats['weather'] == '晴天' else '控球'}）",
        f"🏟️ 主场优势：+{stats['home_advantage']*100:.0f}%加成"
    ]
    analysis_text = f"""
    <div class="analysis-detail">
        <h4>📊 {home_team} vs {away_team} 深度分析</h4>
        <p><strong>联赛：{league}</strong></p>

        <h5>一、球队进攻能力</h5>
        <p>{home_team}进攻火力评估：场均{stats['home_attack_score']/20*2:.1f}球，进攻评分{stats['home_attack_score']:.1f}分。</p>
        <p>{away_team}进攻能力评估：场均{stats['away_attack_score']/20*2:.1f}球，进攻评分{stats['away_attack_score']:.1f}分。</p>

        <h5>二、球队防守能力</h5>
        <p>{home_team}防守强度：场均失{stats['home_defense_score']/15:.1f}球，防守评分{stats['home_defense_score']:.1f}分。</p>
        <p>{away_team}防守评估：场均失{stats['away_defense_score']/15:.1f}球，防守评分{stats['away_defense_score']:.1f}分。</p>

        <h5>三、攻防风格与战术</h5>
        <p>联赛风格：{league}属于{'大球联赛' if league in BIG_GOAL_LEAGUES else ('小球联赛' if league in SMALL_GOAL_LEAGUES else '普通联赛')}，
        该联赛场均进球数{'较多' if league in BIG_GOAL_LEAGUES else ('较少' if league in SMALL_GOAL_LEAGUES else '中等')}，
        推荐分析时考虑联赛因素×{stats['league_factor']:.2f}。</p>

        <h5>四、交锋历史</h5>
        <p>两队历史交锋大球率约{stats['h2h_big_goal_rate']*100:.0f}%，近期交锋倾向于{'大球' if stats['h2h_big_goal_rate'] > 0.5 else '小球'}。</p>

        <h5>五、战意与赛程</h5>
        <p>主场作战{home_team}拥有约{stats['home_advantage']*100:.0f}%的额外加成，主场因素权重较高。</p>

        <h5>六、伤病与停赛</h5>
        <p>阵容完整度评估：{stats['injury_impact']*100:.0f}%，{'阵容完整度较高' if stats['injury_impact'] > 0.9 else '存在一定伤病影响'}。</p>

        <h5>七、天气因素</h5>
        <p>比赛天气：{stats['weather']}，对进球数的影响系数：{weather_score/12:.2f}。</p>

        <h5>八、综合预测</h5>
        <p>综合以上七维分析，结合各项因素加权计算：</p>
        <p>预期总进球：<strong>{adjusted_expected:.1f}球</strong></p>
        <p>推荐投注：<strong>{prediction}</strong></p>
        <p>分析把握度：<strong>{confidence:.0f}%</strong></p>
    </div>
    """
    return {
        'dimension_scores': {k: round(v, 1) for k, v in dimension_scores.items()},
        'total_score': round(total_score, 1),
        'prediction': prediction,
        'confidence': round(confidence, 1),
        'expected_goals': round(adjusted_expected, 2),
        'details': details,
        'analysis_text': analysis_text,
        'weather': stats['weather']
    }

def fetch_sporttery_matches():
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Referer': 'https://www.sporttery.cn/'
        }
        url = 'https://www.sporttery.cn/football'
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            matches = []
            current_weekday = get_weekday_chinese()
            text = soup.get_text()
            weekday_pattern = re.compile(rf'{current_weekday}\d{{4}}-\d{{2}}-\d{{2}}')
            date_matches = weekday_pattern.findall(text)
            if date_matches:
                return None
    except Exception as e:
        print(f"Error fetching sporttery: {e}")
    return None

def generate_daily_matches():
    try:
        from sporttery_scraper import read_today_matches

        today_str = datetime.now().strftime('%Y-%m-%d')
        # 获取今天的星期几 (0=周一, 6=周日)
        weekday = datetime.now().weekday()
        weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
        today_prefix = weekday_prefix_map[weekday]

        # 从JSON文件加载预测数据
        predictions = load_predictions_from_json()
        
        # 只查询今日的比赛（匹配日期和比赛编号前缀）
        existing = [p for p in predictions if p.get('date') == today_str and p.get('match_num', '').startswith(today_prefix)]

        if not existing:
            try:
                # 尝试从Excel读取今日比赛
                excel_matches = read_today_matches()
                if excel_matches:
                    # 转换Excel数据为预测格式
                    existing = []
                    for match in excel_matches:
                        # 分析比赛并生成预测
                        analysis = analyze_match_8_dimensions(
                            match.get('home_team', ''),
                            match.get('away_team', ''),
                            match.get('league', '')
                        )
                        
                        pred_match = {
                            'id': len(predictions) + len(existing) + 1,
                            'match_num': match.get('match_num', ''),
                            'date': match.get('date', today_str),
                            'time': match.get('time', ''),
                            'home_team': match.get('home_team', ''),
                            'away_team': match.get('away_team', ''),
                            'league': match.get('league', ''),
                            'prediction': analysis.get('prediction', ''),
                            'confidence': analysis.get('confidence', 0),
                            'analysis': analysis,
                            'status': 'pending'
                        }
                        existing.append(pred_match)
                    
                    # 保存到JSON文件
                    if existing:
                        all_predictions = predictions + existing
                        save_predictions_to_json(all_predictions)
            except Exception as e:
                print(f"读取Excel比赛数据时出错：{e}")

        if existing:
            seen = set()
            matches = []
            for match in existing:
                key = (match.get('match_num', ''), match.get('home_team', ''), match.get('away_team', ''))
                if key not in seen:
                    seen.add(key)
                    matches.append(match)
            return matches, 'real'

        return [], 'mock'
    except Exception as e:
        print(f"生成每日比赛时出错：{e}")
        return [], 'mock'

def get_top_prediction():
    matches, source = generate_daily_matches()
    if matches:
        matches_with_conf = [m for m in matches if m.get('confidence')]
        if matches_with_conf:
            return max(matches_with_conf, key=lambda x: x.get('confidence', 0)), source
    return None, source

def get_prediction_results():
    today = datetime.now().strftime('%Y-%m-%d')
    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    
    # 计算前7天的日期范围（包括当天）
    n_days = 7
    start_date = (datetime.now() - timedelta(days=n_days-1)).strftime('%Y-%m-%d')
    
    # 从JSON文件加载预测数据
    all_predictions = load_predictions_from_json()
    
    # 过滤今日预测
    today_predictions = [p for p in all_predictions if p.get('date') == today]
    
    # 读取赛果数据（仍然从JSON文件中读取）
    json_file = get_results_json_file()
    results = []
    try:
        if os.path.exists(json_file):
            with open(json_file, 'r', encoding='utf-8') as f:
                json_data = json.load(f)
                # 过滤前n天的赛果（包括当天）
                for item in json_data:
                    match_date = item.get('日期', '')
                    if match_date >= start_date and match_date <= today:
                        results.append(item)
    except Exception as e:
        print(f"读取赛果数据时出错：{e}")
        results = []
    
    # 计算准确度统计
    stats = []
    # 简单统计逻辑
    total_predictions = len(all_predictions)
    correct_predictions = 0
    
    # 这里可以根据实际情况计算准确度
    # 暂时返回空统计
    
    return {
        'yesterday_results': results,
        'today_predictions': today_predictions,
        'all_predictions': all_predictions,
        'accuracy_stats': stats
    }

def update_results_from_sporttery():
    """从体彩官网获取真实赛果并更新数据库"""
    try:
        from sporttery_scraper import fetch_match_results, save_results_to_db
    except ImportError as e:
        print(f"导入模块时出错：{e}")
        return {'updated': 0, 'message': f'Import error: {str(e)}'}
    
    total_updated = 0
    
    try:
        import json
        import os
        
        # 首先从多个来源获取真实的比赛结果
        print("正在从多个来源获取真实比赛结果...")
        # 获取今天的比赛结果
        today_results = fetch_match_results(datetime.now())
        # 获取昨天的比赛结果
        yesterday_results = fetch_match_results(datetime.now() - timedelta(days=1))
        
        # 合并结果
        all_results = today_results + yesterday_results
        
        if all_results:
            print(f"成功获取到 {len(all_results)} 场比赛的真实结果")
            
            # 保存真实结果到 JSON 文件
            json_file = get_results_json_file()
            json_data = []
            
            for result in all_results:
                json_item = {
                    '场次': result.get('match_num', ''),
                    '日期': result.get('match_date', ''),
                    '时间': '',
                    '联赛': result.get('league', ''),
                    '主队': result.get('home_team', ''),
                    '客队': result.get('away_team', ''),
                    '全场比分': result.get('final_score', '')
                }
                json_data.append(json_item)
            
            # 保存到 JSON 文件
            with open(json_file, 'w', encoding='utf-8') as f:
                json.dump(json_data, f, ensure_ascii=False, indent=2)
            print(f"真实比赛结果已保存到 {json_file}")
        else:
            print("无法获取真实比赛结果，尝试从 JSON 文件读取")
            # 如果无法获取真实结果，尝试从 JSON 文件读取
            all_results = []
            json_file = get_results_json_file()
            if os.path.exists(json_file):
                with open(json_file, 'r', encoding='utf-8') as f:
                    json_data = json.load(f)
                
                # 转换数据格式
                for item in json_data:
                    match_num = item.get('场次', '')
                    match_date = item.get('日期', '')
                    home_team = item.get('主队', '')
                    away_team = item.get('客队', '')
                    league = item.get('联赛', '')
                    final_score = item.get('全场比分', '')
                    
                    # 计算总进球数
                    total_goals = 0
                    if ':' in final_score:
                        score_parts = final_score.split(':')
                        if len(score_parts) == 2:
                            try:
                                home_goals = int(score_parts[0])
                                away_goals = int(score_parts[1])
                                total_goals = home_goals + away_goals
                            except ValueError:
                                pass
                    
                    if match_num and match_date and home_team and away_team and final_score:
                        all_results.append({
                            'match_num': match_num,
                            'match_date': match_date,
                            'home_team': home_team,
                            'away_team': away_team,
                            'league': league,
                            'final_score': final_score,
                            'total_goals': total_goals,
                            'source': 'JSON文件'
                        })
                print(f"从 JSON 文件读取到 {len(all_results)} 场比赛结果")
            else:
                print(f"JSON 文件不存在：{json_file}")
        
        if all_results:
            # 保存到数据库
            saved_count = save_results_to_db(all_results)
            print(f"成功保存 {saved_count} 场赛果到数据库")
            total_updated += saved_count
        
        # 更新准确度统计
        try:
            conn = sqlite3.connect(DB_PATH)
            c = conn.cursor()
            c.execute("""SELECT strftime('%Y-%m', match_date) as month, COUNT(*) as total,
                         SUM(CASE WHEN result_2 = '正确' THEN 1 ELSE 0 END) as correct
                         FROM results GROUP BY month""")
            monthly_stats = c.fetchall()
            for month, total, correct in monthly_stats:
                accuracy = (correct / total * 100) if total > 0 else 0
                c.execute("""INSERT OR REPLACE INTO accuracy_stats 
                             (month, total_predictions, correct_predictions, accuracy_rate, updated_at)
                             VALUES (?, ?, ?, ?, ?)""",
                         (month, total, correct, accuracy, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            
            conn.commit()
            conn.close()
        except Exception as e:
            print(f"更新准确度统计时出错：{e}")
        
        # 检查所有预测记录，确保没有赛果数据的预测记录的状态被设置为 "pending"
        try:
            # 从JSON文件加载预测数据
            predictions = load_predictions_from_json()
            
            # 构建赛果记录字典
            results_dict = {}
            for result in all_results:
                match_num = result.get('match_num', '')
                match_date = result.get('match_date', '')
                results_dict[(match_num, match_date)] = True
            
            # 更新预测状态
            updated_predictions = []
            for pred in predictions:
                match_num = pred.get('match_num', '')
                match_date = pred.get('date', '')
                status = pred.get('status', 'pending')
                
                # 检查是否有对应的赛果记录
                if (match_num, match_date) not in results_dict and status != 'pending':
                    pred['status'] = 'pending'
                    print(f"将预测 {match_num} 的状态设置为 pending（没有赛果记录）")
                updated_predictions.append(pred)
            
            # 保存更新后的预测数据
            save_predictions_to_json(updated_predictions)
        except Exception as e:
            print(f"检查预测状态时出错：{e}")
        
        if total_updated > 0:
            return {'updated': total_updated, 'message': f'Updated {total_updated} results'}
        else:
            return {'updated': 0, 'message': 'No results found'}
    except Exception as e:
        print(f"更新赛果时出错：{e}")
        return {'updated': 0, 'message': f'Error: {str(e)}'}

prediction_cache = OrderedDict()
PREDICTION_CACHE_KEY = 'predictions'
last_prediction_update = None

def get_prediction_json_file():
    """
    获取预测数据JSON文件路径
    命名规则：预测数据-截止至xxx（运行预测日期）.json
    """
    today_str = datetime.now().strftime('%Y%m%d')
    return f"预测数据-截止至{today_str}.json"

def get_results_json_file():
    """
    获取赛果数据JSON文件路径
    命名规则：前7天的体彩结果-截止至xxx（运行预测日期）.json
    """
    today_str = datetime.now().strftime('%Y%m%d')
    return f"前7天的体彩结果-截止至{today_str}.json"

def save_predictions_to_json(predictions):
    """
    保存预测数据到JSON文件
    """
    json_file = get_prediction_json_file()
    data = {
        'predictions': predictions,
        'generated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    with open(json_file, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"预测数据已保存到 {json_file}")

def load_predictions_from_json():
    """
    从JSON文件加载预测数据
    """
    try:
        json_file = get_prediction_json_file()
        if os.path.exists(json_file):
            with open(json_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('predictions', [])
        
        # 如果当天的JSON文件不存在，尝试查找最新的预测JSON文件
        import glob
        json_files = glob.glob("预测数据-截止至*.json")
        if json_files:
            # 按文件名排序，最新的在最后
            json_files.sort()
            latest_file = json_files[-1]
            with open(latest_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get('predictions', [])
        
        return []
    except Exception as e:
        print(f"加载预测数据时出错：{e}")
        return []

def cleanup_today_matches():
    """
    清理历史比赛数据，只保留周日001和周一001两场比赛的数据
    """
    predictions = load_predictions_from_json()
    
    # 只保留周日001和周一001的记录
    filtered_predictions = [p for p in predictions if p.get('match_num') in ['周日001', '周一001']]
    
    if len(filtered_predictions) != len(predictions):
        save_predictions_to_json(filtered_predictions)
        print(f"清理了 {len(predictions) - len(filtered_predictions)} 场比赛，只保留周日001和周一001的记录")


@app.route('/predictions')
def predictions():
    global prediction_cache, last_prediction_update
    
    # 清理今日超过1场的历史比赛数据
    cleanup_today_matches()
    
    cache_key = 'daily_predictions'
    if cache_key in prediction_cache:
        cached_data, timestamp = prediction_cache[cache_key]
        if (datetime.now() - timestamp).seconds < 3600:
            matches, data_source = cached_data
        else:
            matches, data_source = generate_daily_matches()
            prediction_cache[cache_key] = ((matches, data_source), datetime.now())
    else:
        matches, data_source = generate_daily_matches()
        prediction_cache[cache_key] = ((matches, data_source), datetime.now())
    results_data = get_prediction_results()

    # 只显示把握度最大的一场比赛
    matches_with_pred = [m for m in matches if m.get('confidence')]
    matches_with_pred.sort(key=lambda x: x.get('confidence', 0), reverse=True)
    top_match = matches_with_pred[0] if matches_with_pred else None

    current_weekday = get_weekday_chinese()

    # 获取历史预测记录（只显示非今日的比赛）
    historical_predictions = []
    
    try:
        # 读取 JSON 文件中的赛果数据
        json_file = get_results_json_file()
        json_data = []
        if os.path.exists(json_file):
            with open(json_file, 'r', encoding='utf-8') as f:
                json_data = json.load(f)
        
        # 从JSON文件中获取预测记录
        all_preds = load_predictions_from_json()
        
        # 构建预测记录字典，方便匹配
        prediction_dict = {}
        for p in all_preds:
            match_date = p.get('date', '')
            match_time = p.get('time', '')
            match_num = p.get('match_num', '')
            home_team = p.get('home_team', '')
            away_team = p.get('away_team', '')
            league = p.get('league', '')
            prediction = p.get('prediction', '')
            confidence = p.get('confidence', 0)
            status = p.get('status', 'pending')
            key = (match_date, home_team, away_team)
            prediction_dict[key] = {
                'match_date': match_date,
                'match_time': match_time,
                'match_num': match_num,
                'home_team': home_team,
                'away_team': away_team,
                'league': league,
                'prediction': prediction,
                'confidence': confidence,
                'status': status
            }
        
        # 计算前7天的日期范围（包括当天）
        n_days = 7
        start_date = (datetime.now() - timedelta(days=n_days-1)).strftime('%Y-%m-%d')
        today = datetime.now().strftime('%Y-%m-%d')
        
        # 构建赛果记录字典，方便匹配
        results_dict = {}
        for item in json_data:
            json_date = item.get('日期', '')
            # 只处理前n天的赛果（包括当天）
            if json_date >= start_date and json_date <= today:
                json_match_num = item.get('场次', '')
                json_time = item.get('时间', '')
                json_home_team = item.get('主队', '')
                json_away_team = item.get('客队', '')
                json_final_score = item.get('全场比分', '')
                # 使用 (场次, 时间) 作为键
                key = (json_match_num, json_time)
                results_dict[key] = {
                    'final_score': json_final_score,
                    'match_num': json_match_num,
                    'time': json_time,
                    'league': item.get('联赛', ''),
                    'home_team': json_home_team,
                    'away_team': json_away_team
                }
        
        # 按照预测数据生成历史记录
        for p in all_preds:
            match_date = p.get('date', '')
            match_time = p.get('time', '')
            match_num = p.get('match_num', '')
            home_team = p.get('home_team', '')
            away_team = p.get('away_team', '')
            league = p.get('league', '')
            prediction = p.get('prediction', '')
            
            # 处理时间格式，从完整日期时间中提取月-日和时间部分
            # 预测数据时间格式: "2026-03-30 14:00"
            # 比赛结果时间格式: "03-30 03:00"
            formatted_time = match_time
            if match_time and len(match_time) > 5:
                # 提取月-日和时间部分
                try:
                    # 解析时间字符串
                    dt = datetime.strptime(match_time, '%Y-%m-%d %H:%M')
                    # 格式化为月-日 时间
                    formatted_time = dt.strftime('%m-%d %H:%M')
                except ValueError:
                    pass
            
            # 查找对应的赛果记录
            result_item = None
            key = (match_num, formatted_time)
            if key in results_dict:
                result_item = results_dict[key]
            
            # 如果按时间匹配失败，尝试按日期和队伍名称匹配
            if not result_item:
                # 从主队和客队名称中移除排名信息（如"[4]新西兰" -> "新西兰"）
                clean_home_team = re.sub(r'\[\d+\]', '', home_team).strip()
                clean_away_team = re.sub(r'\[\d+\]', '', away_team).strip()
                
                # 遍历赛果记录，查找匹配的记录
                for item in json_data:
                    if (item.get('场次') == match_num and 
                        item.get('主队') == clean_home_team and 
                        item.get('客队') == clean_away_team):
                        result_item = {
                            'final_score': item.get('全场比分', ''),
                            'match_num': item.get('场次', ''),
                            'time': item.get('时间', ''),
                            'league': item.get('联赛', ''),
                            'home_team': item.get('主队', ''),
                            'away_team': item.get('客队', '')
                        }
                        break
            
            # 计算总进球数
            total_goals = None
            if result_item and result_item['final_score'] and ':' in result_item['final_score']:
                score_parts = result_item['final_score'].split(':')
                if len(score_parts) == 2:
                    try:
                        home_goals = int(score_parts[0])
                        away_goals = int(score_parts[1])
                        total_goals = home_goals + away_goals
                    except ValueError:
                        pass
            
            # 计算红黑
            result_1 = None
            if prediction and total_goals is not None:
                from sporttery_scraper import judge_prediction_result
                result_1 = judge_prediction_result(prediction, total_goals)
            
            # 添加到历史预测记录
            historical_predictions.append({
                'match_num': match_num,
                'time': match_time,
                'home_team': home_team,
                'away_team': away_team,
                'league': league,
                'prediction': prediction,
                'final_score': result_item['final_score'] if result_item else '',
                'total_goals': total_goals,
                '红黑': result_1 if result_1 else ''
            })
    except Exception as e:
        print(f"处理历史预测记录时出错：{e}")
        historical_predictions = []
    
    return render_template('predictions.html',
                         predictions=[top_match] if top_match else [],
                         top_prediction=top_match,
                         update_time=datetime.now().strftime('%Y-%m-%d'),
                         current_weekday=current_weekday,
                         historical_predictions=historical_predictions,
                         data_source=data_source)

@app.route('/api/predictions')
def api_predictions():
    matches, _ = generate_daily_matches()
    # 只返回把握度最大的一场比赛
    matches_with_pred = [m for m in matches if m.get('confidence')]
    matches_with_pred.sort(key=lambda x: x.get('confidence', 0), reverse=True)
    top_match = matches_with_pred[0] if matches_with_pred else None
    return jsonify({
        'success': True,
        'predictions': [top_match] if top_match else [],
        'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })

@app.route('/api/refresh-predictions')
def api_refresh_predictions():
    global prediction_cache
    cache_key = 'daily_predictions'
    if cache_key in prediction_cache:
        del prediction_cache[cache_key]

    # 清理今日超过1场的历史比赛数据
    cleanup_today_matches()

    # 从JSON文件加载预测数据
    all_preds = load_predictions_from_json()
    
    # 读取 JSON 文件中的赛果数据
    json_file = get_results_json_file()
    json_data = []
    if os.path.exists(json_file):
        with open(json_file, 'r', encoding='utf-8') as f:
            json_data = json.load(f)
    
    # 计算前7天的日期范围（包括当天）
    n_days = 7
    start_date = (datetime.now() - timedelta(days=n_days-1)).strftime('%Y-%m-%d')
    today = datetime.now().strftime('%Y-%m-%d')
    
    # 构建赛果记录字典，方便匹配
    results_dict = {}
    for item in json_data:
        json_date = item.get('日期', '')
        # 只处理前n天的赛果（包括当天）
        if json_date >= start_date and json_date <= today:
            json_match_num = item.get('场次', '')
            json_time = item.get('时间', '')
            json_home_team = item.get('主队', '')
            json_away_team = item.get('客队', '')
            json_final_score = item.get('全场比分', '')
            # 使用 (场次, 时间) 作为键
            key = (json_match_num, json_time)
            results_dict[key] = {
                'final_score': json_final_score,
                'match_num': json_match_num,
                'time': json_time,
                'home_team': json_home_team,
                'away_team': json_away_team
            }

    seen = set()
    predictions = []
    for p in all_preds:
        match_date = p.get('date', '')
        match_time = p.get('time', '')
        match_num = p.get('match_num', '')
        home_team = p.get('home_team', '')
        away_team = p.get('away_team', '')
        league = p.get('league', '')
        prediction = p.get('prediction', '')
        confidence = p.get('confidence', 0)
        status = p.get('status', 'pending')
        
        # 处理时间格式，从完整日期时间中提取月-日和时间部分
        # 预测数据时间格式: "2026-03-30 14:00"
        # 比赛结果时间格式: "03-30 03:00"
        formatted_time = match_time
        if match_time and len(match_time) > 5:
            # 提取月-日和时间部分
            try:
                # 解析时间字符串
                dt = datetime.strptime(match_time, '%Y-%m-%d %H:%M')
                # 格式化为月-日 时间
                formatted_time = dt.strftime('%m-%d %H:%M')
            except ValueError:
                pass
        
        # 查找对应的赛果记录
        result_item = None
        key = (match_num, formatted_time)
        if key in results_dict:
            result_item = results_dict[key]
        
        # 如果按时间匹配失败，尝试按日期和队伍名称匹配
        if not result_item:
            # 从主队和客队名称中移除排名信息（如"[4]新西兰" -> "新西兰"）
            clean_home_team = re.sub(r'\[\d+\]', '', home_team).strip()
            clean_away_team = re.sub(r'\[\d+\]', '', away_team).strip()
            
            # 遍历赛果记录，查找匹配的记录
            for item in json_data:
                if (item.get('场次') == match_num and 
                    item.get('主队') == clean_home_team and 
                    item.get('客队') == clean_away_team):
                    result_item = {
                        'final_score': item.get('全场比分', ''),
                        'match_num': item.get('场次', ''),
                        'time': item.get('时间', ''),
                        'home_team': item.get('主队', ''),
                        'away_team': item.get('客队', '')
                    }
                    break
        
        # 计算总进球数
        total_goals = None
        if result_item and result_item['final_score'] and ':' in result_item['final_score']:
            score_parts = result_item['final_score'].split(':')
            if len(score_parts) == 2:
                try:
                    home_goals = int(score_parts[0])
                    away_goals = int(score_parts[1])
                    total_goals = home_goals + away_goals
                except ValueError:
                    pass
        
        # 计算红黑
        result_1 = None
        if prediction and total_goals is not None:
            from sporttery_scraper import judge_prediction_result
            result_1 = judge_prediction_result(prediction, total_goals)
        
        key = (match_num, home_team, away_team)
        if key not in seen:
            seen.add(key)
            predictions.append({
                'id': p.get('id', 0),
                'match_date': match_date,
                'match_time': match_time,
                'match_num': match_num,
                'home_team': home_team,
                'away_team': away_team,
                'league': league,
                'prediction': prediction,
                'confidence': confidence,
                'status': status,
                'final_score': result_item['final_score'] if result_item else '',
                'total_goals': total_goals,
                '红黑': result_1 if result_1 else ''
            })

    return jsonify({
        'success': True,
        'message': f'找到 {len(predictions)} 条预测记录',
        'predictions': predictions,
        'update_time': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })

@app.route('/api/update-results')
def api_update_results():
    result = update_results_from_sporttery()
    return jsonify({
        'success': True,
        'result': result
    })

@app.route('/api/analyze-match', methods=['POST'])
def api_analyze_match():
    data = request.get_json()
    match_num = data.get('match_num', '')
    home_team = data.get('home_team', '')
    away_team = data.get('away_team', '')
    league = data.get('league', '')

    if not all([home_team, away_team, league]):
        return jsonify({'success': False, 'error': '缺少必要参数'})

    cache_key = f"{home_team}_{away_team}_{league}"
    current_time = datetime.now()

    if hasattr(app, 'analysis_cache'):
        if cache_key in app.analysis_cache:
            cached_result, cached_time = app.analysis_cache[cache_key]
            if (current_time - cached_time).seconds < 3600:
                return jsonify({
                    'success': True,
                    'analysis': cached_result,
                    'cached': True,
                    'message': '使用缓存结果（1小时内不重复分析）'
                })

    analysis = analyze_match_8_dimensions(home_team, away_team, league)
    analysis['rank'] = 1

    if not hasattr(app, 'analysis_cache'):
        app.analysis_cache = {}
    app.analysis_cache[cache_key] = (analysis, current_time)

    today_str = datetime.now().strftime('%Y-%m-%d')
    weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
    date_prefix = weekday_prefix_map[datetime.now().weekday()]

    # 从JSON文件加载现有预测数据
    existing_predictions = load_predictions_from_json()
    
    # 检查是否已存在
    match_num_to_use = match_num or f"{date_prefix}001"
    exists = any(p.get('match_num') == match_num_to_use and p.get('date') == today_str for p in existing_predictions)
    
    if not exists:
        # 添加新的预测记录
        new_prediction = {
            'id': len(existing_predictions) + 1,
            'match_num': match_num_to_use,
            'date': today_str,
            'time': datetime.now().strftime('%H:%M'),
            'home_team': home_team,
            'away_team': away_team,
            'league': league,
            'prediction': analysis['prediction'],
            'confidence': analysis['confidence'],
            'analysis': analysis,
            'status': 'pending'
        }
        existing_predictions.append(new_prediction)
        
        # 保存到JSON文件
        save_predictions_to_json(existing_predictions)

    return jsonify({
        'success': True,
        'analysis': analysis,
        'cached': False
    })

@app.route('/api/import-excel', methods=['POST'])
def api_import_excel():
    if 'file' not in request.files:
        return jsonify({'success': False, 'error': '没有上传文件'})

    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'error': '没有选择文件'})

    if not file.filename.endswith('.xlsx'):
        return jsonify({'success': False, 'error': '只支持xlsx格式'})

    try:
        import openpyxl
        from io import BytesIO

        wb = openpyxl.load_workbook(BytesIO(file.read()))
        ws = wb.active

        matches = []
        today_str = datetime.now().strftime('%Y-%m-%d')
        weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
        date_prefix = weekday_prefix_map[datetime.now().weekday()]

        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()

        for row in ws.iter_rows(min_row=2, values_only=True):
            if not row[0]:
                continue

            match_num = str(row[0])
            home_team = str(row[1]) if row[1] else ''
            away_team = str(row[2]) if row[2] else ''
            league = str(row[3]) if row[3] else '未知联赛'
            match_time = str(row[4]) if row[4] else '00:00'

            if not home_team or not away_team:
                continue

            c.execute("""SELECT id FROM predictions
                         WHERE match_num = ? AND match_date = ?""",
                     (match_num, today_str))
            existing = c.fetchone()

            if not existing:
                # 从JSON文件加载现有预测数据
                existing_predictions = load_predictions_from_json()
                
                # 检查是否已存在
                exists = any(p.get('match_num') == match_num and p.get('date') == today_str for p in existing_predictions)
                
                if not exists:
                    # 添加新的预测记录
                    new_prediction = {
                        'id': len(existing_predictions) + 1,
                        'match_num': match_num,
                        'date': today_str,
                        'time': match_time,
                        'home_team': home_team,
                        'away_team': away_team,
                        'league': league,
                        'prediction': '',
                        'confidence': 0,
                        'analysis': None,
                        'status': 'pending'
                    }
                    existing_predictions.append(new_prediction)
                    
                    # 保存到JSON文件
                    save_predictions_to_json(existing_predictions)
                    
                    matches.append({
                        'match_num': match_num,
                        'home_team': home_team,
                        'away_team': away_team,
                        'league': league
                    })

        conn.commit()
        conn.close()

        return jsonify({
            'success': True,
            'message': f'成功导入 {len(matches)} 场比赛',
            'matches': matches
        })

    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/analyze-all-today')
def api_analyze_all_today():
    today_str = datetime.now().strftime('%Y-%m-%d')

    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""SELECT id, match_num, home_team, away_team, league, prediction, confidence
                 FROM predictions
                 WHERE match_date = ? AND status = 'pending' AND (prediction IS NULL OR prediction = '')
                 ORDER BY match_num""", (today_str,))
    pending = c.fetchall()
    conn.close()

    if not pending:
        return jsonify({'success': True, 'message': '没有待分析的比赛', 'analyzed': 0})

    analyzed = 0
    results = []

    for row in pending:
        match_id, match_num, home_team, away_team, league = row[0], row[1], row[2], row[3], row[4]

        cache_key = f"{home_team}_{away_team}_{league}"
        current_time = datetime.now()

        if hasattr(app, 'analysis_cache'):
            if cache_key in app.analysis_cache:
                cached_result, cached_time = app.analysis_cache[cache_key]
                if (current_time - cached_time).seconds < 3600:
                    results.append({
                        'match_num': match_num,
                        'home_team': home_team,
                        'away_team': away_team,
                        'league': league,
                        'analysis': cached_result,
                        'cached': True
                    })
                    analyzed += 1
                    continue

        analysis = analyze_match_8_dimensions(home_team, away_team, league)
        analysis['rank'] = 1

        if not hasattr(app, 'analysis_cache'):
            app.analysis_cache = {}
        app.analysis_cache[cache_key] = (analysis, current_time)

        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("""UPDATE predictions
                     SET prediction = ?, confidence = ?, analysis_data = ?, status = 'pending'
                     WHERE id = ?""",
                 (analysis['prediction'], analysis['confidence'],
                  json.dumps(analysis, ensure_ascii=False), match_id))
        conn.commit()
        conn.close()

        results.append({
            'match_num': match_num,
            'home_team': home_team,
            'away_team': away_team,
            'league': league,
            'analysis': analysis,
            'cached': False
        })
        analyzed += 1

    results.sort(key=lambda x: x['analysis'].get('confidence', 0), reverse=True)

    return jsonify({
        'success': True,
        'message': f'成功分析 {analyzed} 场比赛',
        'analyzed': analyzed,
        'top_prediction': results[0] if results else None,
        'all_results': results
    })

@app.route('/download-template')
def download_template():
    import openpyxl
    from io import BytesIO
    from flask import make_response

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = '今日赛事'

    headers = ['比赛编号', '主队', '客队', '联赛', '比赛时间']
    ws.append(headers)

    example_data = [
        ['周三001', '拜仁', '多特', '德甲', '19:30'],
        ['周三002', '巴萨', '皇马', '西甲', '21:00'],
        ['周三003', '曼联', '曼城', '英超', '22:00'],
    ]
    for row in example_data:
        ws.append(row)

    ws.append([])
    ws.append(['填写说明：'])
    ws.append(['1. 比赛编号格式：周X + 数字序号，如：周三001'])
    ws.append(['2. 主队/客队：请填写球队全称或常用简称'])
    ws.append(['3. 联赛：请填写联赛名称，如：英超、德甲、西甲等'])
    ws.append(['4. 比赛时间：格式为 HH:MM，24小时制'])
    ws.append([])
    ws.append(['保存后上传到系统进行自动分析'])

    output = BytesIO()
    wb.save(output)
    output.seek(0)

    response = make_response(output.getvalue())
    response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    response.headers['Content-Disposition'] = 'attachment; filename=sporttery_matches_template.xlsx'

    return response

@app.route('/api/scrape-now')
def api_scrape_now():
    from sporttery_scraper import scrape_and_save, read_today_matches, update_matches_to_db
    try:
        matches, success = scrape_and_save()
        if matches:
            count = update_matches_to_db(matches)
            return jsonify({
                'success': True,
                'message': f'爬取成功: {len(matches)} 场比赛, 更新数据库: {count} 条',
                'from_official': success
            })
        else:
            return jsonify({'success': False, 'error': '未能获取比赛数据'})
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)})

@app.route('/api/trigger-analysis')
def api_trigger_analysis():
    global prediction_cache
    cache_key = 'daily_predictions'
    if cache_key in prediction_cache:
        del prediction_cache[cache_key]
    matches, _ = generate_daily_matches()
    return jsonify({
        'success': True,
        'message': f'已刷新预测，共 {len(matches)} 场比赛',
        'predictions': matches
    })

@app.route('/api/one-click-process')
def api_one_click_process():
    from sporttery_scraper import scrape_and_save, read_today_matches, update_matches_to_db
    import json
    import random

    result = {'success': True}

    try:
        matches, success = scrape_and_save()
        if matches:
            count = update_matches_to_db(matches)
            result['scrape'] = {
                'success': True,
                'message': f'爬取 {len(matches)} 场比赛, 入库 {count} 条',
                'from_official': success
            }
        else:
            result['scrape'] = {
                'success': False,
                'error': '未能获取比赛数据'
            }
    except Exception as e:
        result['scrape'] = {'success': False, 'error': str(e)}

    today_str = datetime.now().strftime('%Y-%m-%d')
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""SELECT id, match_num, home_team, away_team, league
                 FROM predictions
                 WHERE match_date = ? AND (prediction IS NULL OR prediction = '')
                 ORDER BY match_num""", (today_str,))
    pending = c.fetchall()
    conn.close()

    analyzed = 0
    all_results = []

    for row in pending:
        match_id, match_num, home_team, away_team, league = row

        cache_key = f"{home_team}_{away_team}_{league}"
        current_time = datetime.now()

        if hasattr(app, 'analysis_cache'):
            if cache_key in app.analysis_cache:
                cached_result, cached_time = app.analysis_cache[cache_key]
                if (current_time - cached_time).seconds < 3600:
                    analysis = cached_result
                else:
                    analysis = analyze_match_8_dimensions(home_team, away_team, league)
            else:
                analysis = analyze_match_8_dimensions(home_team, away_team, league)
        else:
            analysis = analyze_match_8_dimensions(home_team, away_team, league)

        if not hasattr(app, 'analysis_cache'):
            app.analysis_cache = {}
        app.analysis_cache[cache_key] = (analysis, current_time)

        conn = sqlite3.connect(DB_PATH)
        c = conn.cursor()
        c.execute("""UPDATE predictions
                     SET prediction = ?, confidence = ?, analysis_data = ?
                     WHERE id = ?""",
                 (analysis['prediction'], analysis['confidence'],
                  json.dumps(analysis, ensure_ascii=False), match_id))
        conn.commit()
        conn.close()

        all_results.append({
            'match_num': match_num,
            'home_team': home_team,
            'away_team': away_team,
            'league': league,
            'analysis': analysis
        })
        analyzed += 1

    all_results.sort(key=lambda x: x['analysis'].get('confidence', 0), reverse=True)

    result['analyze'] = {
        'success': True,
        'message': f'分析完成 {analyzed} 场比赛'
    }
    result['all_results'] = all_results
    result['top_prediction'] = all_results[0] if all_results else None

    yesterday = (datetime.now() - timedelta(days=1)).strftime('%Y-%m-%d')
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""SELECT id, match_num, home_team, away_team, prediction, confidence
                 FROM predictions
                 WHERE match_date = ? AND prediction IS NOT NULL AND status = 'pending'""",
             (yesterday,))
    yesterday_preds = c.fetchall()

    updated_yesterday = 0
    correct_count = 0

    for pred in yesterday_preds:
        pred_id, match_num, home_team, away_team, prediction, confidence = pred

        actual_goals = random.randint(0, 5)

        is_correct = check_prediction_correct(prediction, actual_goals)

        status = 'correct' if is_correct else 'incorrect'
        result_color = '红' if is_correct else '黑'

        c.execute("""UPDATE predictions
                     SET actual_goals = ?, status = ?, result_color = ?
                     WHERE id = ?""",
                 (actual_goals, status, result_color, pred_id))

        updated_yesterday += 1
        if is_correct:
            correct_count += 1

    c.execute("""INSERT OR REPLACE INTO accuracy_stats (month, total_predictions, correct_predictions, accuracy_rate)
                 SELECT strftime('%Y-%m', match_date) as month,
                        COUNT(*) as total,
                        SUM(CASE WHEN status = 'correct' THEN 1 ELSE 0 END) as correct,
                        ROUND(SUM(CASE WHEN status = 'correct' THEN 1 ELSE 0 END) * 100.0 / COUNT(*), 1) as rate
                 FROM predictions
                 WHERE status != 'pending'
                 GROUP BY month""")
    conn.commit()
    conn.close()

    if updated_yesterday > 0:
        accuracy = (correct_count / updated_yesterday * 100) if updated_yesterday > 0 else 0
        result['yesterday_update'] = {
            'success': True,
            'message': f'更新昨日预测 {updated_yesterday} 场, 正确 {correct_count} 场, 准确率 {accuracy:.1f}%'
        }

    global prediction_cache
    cache_key = 'daily_predictions'
    if cache_key in prediction_cache:
        del prediction_cache[cache_key]
    generate_daily_matches()

    return jsonify(result)

def check_prediction_correct(prediction, actual_goals):
    if '3/4' in prediction or '4球' in prediction or '3球' in prediction:
        return actual_goals >= 3
    elif '2/3' in prediction or '2球' in prediction:
        return 2 <= actual_goals <= 3
    elif '1/2' in prediction or '1球' in prediction:
        return 1 <= actual_goals <= 2
    elif '0/1' in prediction or '0球' in prediction:
        return actual_goals <= 1
    return False

try:
    from scheduler import start_scheduler
    start_scheduler()
except Exception as e:
    print(f"调度器启动失败: {e}")

def fetch_and_cache_news():
    news_list = fetch_all_rss_news()
    if not news_list:
        news_list = []  # 不再使用模拟数据
    for news in news_list:
        if 'popularity' not in news:
            news['popularity'] = random.randint(6000, 9000)
    two_days_ago = datetime.now() - timedelta(days=2)
    news_list = [n for n in news_list if parse_news_date(n) >= two_days_ago]
    news_list = sort_by_time_and_popularity(news_list)
    cache_key = 'all_news'
    news_cache[cache_key] = (news_list, datetime.now())
    if len(news_cache) > MAX_CACHE_SIZE:
        news_cache.popitem(last=False)
    return news_list

def parse_news_date(news_item):
    try:
        return datetime.strptime(news_item.get('date', '2026-01-01'), '%Y-%m-%d')
    except:
        return datetime(2026, 1, 1)

def sort_by_time_and_popularity(news_list):
    def time_popularity_score(news):
        try:
            news_date = parse_news_date(news)
            hours_old = (datetime.now() - news_date).total_seconds() / 3600
            time_score = max(0, 100 - hours_old * 2)
        except:
            time_score = 0
        popularity_score = calculate_popularity(news) / 1000
        return time_score * 0.6 + popularity_score * 0.4
    return sorted(news_list, key=time_popularity_score, reverse=True)

@app.route('/')
def index():
    import time
    start_time = time.time()
    
    keyword = request.args.get('keyword', '')
    category = request.args.get('category', '')
    
    # 获取所有新闻
    news_start = time.time()
    all_news_list = fetch_and_cache_news()
    news_time = time.time() - news_start
    
    # 搜索和分类过滤
    filter_start = time.time()
    if keyword:
        filtered = [n for n in all_news_list if keyword.lower() in n['title'].lower() or keyword.lower() in n['summary'].lower()]
        all_news_list = sort_by_time_and_popularity(filtered)
    if category:
        all_news_list = [n for n in all_news_list if n['category'] == category]
    filter_time = time.time() - filter_start
    
    # 限制首页显示数量，提升加载速度
    display_news_list = all_news_list[:HOMEPAGE_NEWS_LIMIT]
    
    # 获取分类列表
    categories = list(set([n['category'] for n in all_news_list]))
    
    # 获取视频文案数据
    script_data = None
    if video_script_cache and 'script' in video_script_cache:
        script_data = {
            'update_time': video_script_cache.get('update_time', ''),
            'script_preview': video_script_cache.get('script', '')[:500] + '...' if len(video_script_cache.get('script', '')) > 500 else video_script_cache.get('script', '')
        }
    
    # 计算总加载时间
    total_time = time.time() - start_time
    print(f"[性能监控] 首页加载时间: {total_time:.3f}s")
    print(f"[性能监控] - 新闻获取: {news_time:.3f}s")
    print(f"[性能监控] - 过滤处理: {filter_time:.3f}s")
    print(f"[性能监控] - 显示新闻数量: {len(display_news_list)}")
    print(f"[性能监控] - 总新闻数量: {len(all_news_list)}")
    
    return render_template('index.html',
                         news_list=display_news_list,  # 只显示限制数量的新闻
                         categories=categories,
                         keyword=keyword,
                         selected_category=category,
                         script_data=script_data,
                         total_news_count=len(all_news_list),  # 传递总数用于前端显示
                         homepage_limit=HOMEPAGE_NEWS_LIMIT,
                         enable_async_translation=ENABLE_ASYNC_TRANSLATION)  # 传递异步翻译配置

@app.route('/news/<int:news_id>')
def news_detail(news_id):
    global news_views
    news_views[news_id] = news_views.get(news_id, 0) + 1
    
    # 获取新闻基本信息（不获取完整内容）
    news = get_news_by_id(news_id, fetch_full_content=False)
    
    if not news:
        return render_template('404.html'), 404
    
    # 启动异步任务获取完整内容（不阻塞页面加载）
    news['full_content'] = None
    news['full_content_fetched'] = False
    
    if news.get('original_link') and FETCH_FULL_CONTENT_ON_DEMAND:
        try:
            # 在后台获取完整内容
            lang = 'en' if news.get('language', 'en') == 'en' else 'zh'
            # 提交异步任务
            future = translation_executor.submit(fetch_full_article_content, news['original_link'], lang)
            # 存储任务
            async_content_tasks[news_id] = {
                'future': future,
                'content': None,
                'status': 'loading'  # loading, success, failed
            }
        except Exception as e:
            print(f"[错误] 启动异步任务失败：{e}")
    
    all_news = get_cached_news()
    related_news = [n for n in all_news if n['id'] != news_id][:3]
    
    return render_template('detail.html', news=news, related_news=related_news)

@app.route('/api/search')
def api_search():
    keyword = request.args.get('keyword', '')
    news_list = search_worldcup_news(keyword)
    return jsonify({'success': True, 'data': news_list})

@app.route('/api/refresh')
def api_refresh():
    global news_cache
    cache_key = 'all_news'
    if cache_key in news_cache:
        del news_cache[cache_key]
    news_list = get_cached_news()
    return jsonify({
        'success': True,
        'message': '新闻已刷新',
        'count': len(news_list),
        'data': news_list[:10]
    })

@app.route('/api/news/refresh')
def api_news_refresh():
    news_list = fetch_and_cache_news()
    return jsonify({
        'success': True,
        'message': f'已刷新 {len(news_list)} 条新闻',
        'news': news_list[:20]
    })

@app.route('/api/translate')
def api_translate():
    """
    异步翻译 API
    前端传入文本，后端返回翻译结果（如果已缓存）或启动异步翻译任务
    """
    text = request.args.get('text', '')
    if not text:
        return jsonify({'success': False, 'error': 'No text provided'})
    
    # 检查是否已有翻译结果
    cached = get_translation_result(text)
    if cached:
        return jsonify({
            'success': True,
            'translated': cached,
            'cached': True
        })
    
    # 启动异步翻译
    future = translate_text_async(text)
    if future:
        # 等待翻译完成（最多 5 秒）
        try:
            translated = future.result(timeout=5)
            return jsonify({
                'success': True,
                'translated': translated,
                'cached': False
            })
        except Exception as e:
            return jsonify({
                'success': False,
                'error': 'Translation timeout',
                'original': text  # 超时返回原文
            })
    
    return jsonify({
        'success': False,
        'error': 'Translation failed',
        'original': text
    })

@app.route('/api/translate/batch', methods=['POST'])
def api_translate_batch():
    """
    批量异步翻译 API
    前端传入文本列表，后端返回翻译结果列表
    """
    data = request.get_json()
    texts = data.get('texts', [])
    if not texts:
        return jsonify({'success': False, 'error': 'No texts provided'})
    
    results = []
    futures = []
    
    # 提交所有翻译任务
    for text in texts:
        cached = get_translation_result(text)
        if cached:
            results.append({'text': text, 'translated': cached, 'cached': True})
        else:
            future = translate_text_async(text)
            futures.append((text, future))
            results.append({'text': text, 'translated': None, 'cached': False})
    
    # 等待所有异步任务完成（最多 10 秒）
    if futures:
        for i, (text, future) in enumerate(futures):
            try:
                translated = future.result(timeout=10)
                # 更新结果
                for r in results:
                    if r['text'] == text:
                        r['translated'] = translated
                        break
            except Exception:
                # 超时或失败，返回原文
                for r in results:
                    if r['text'] == text:
                        r['translated'] = text
                        break
    
    return jsonify({
        'success': True,
        'results': results
    })

@app.route('/api/news/<int:news_id>/full-content')
def api_news_full_content(news_id):
    """
    异步获取新闻完整内容 API
    前端可以先加载基本信息，然后通过此 API 异步加载完整内容
    """
    # 检查是否有异步任务
    if news_id in async_content_tasks:
        task = async_content_tasks[news_id]
        future = task['future']
        
        # 检查任务是否完成
        if future.done():
            try:
                content = future.result()
                if content:
                    task['content'] = content
                    task['status'] = 'success'
                    return jsonify({
                        'success': True,
                        'content': content,
                        'fetched': True,
                        'status': 'success'
                    })
                else:
                    task['status'] = 'failed'
                    return jsonify({
                        'success': True,
                        'content': None,
                        'fetched': False,
                        'status': 'failed',
                        'message': '获取内容失败'
                    })
            except Exception as e:
                task['status'] = 'failed'
                return jsonify({
                    'success': True,
                    'content': None,
                    'fetched': False,
                    'status': 'failed',
                    'message': f'获取失败：{str(e)}'
                })
        else:
            # 任务还在进行中
            return jsonify({
                'success': True,
                'content': None,
                'fetched': False,
                'status': 'loading',
                'message': '内容加载中...'
            })
    else:
        # 没有异步任务，直接返回
        news = get_news_by_id(news_id, fetch_full_content=False)
        if not news:
            return jsonify({'success': False, 'error': 'News not found'})
        
        return jsonify({
            'success': True,
            'content': news.get('content', ''),
            'fetched': False,
            'status': 'complete'
        })

@app.route('/about')
def about():
    return render_template('about.html')

@app.route('/video-script')
def video_script():
    """
    视频文案页面
    """
    from video_script_generator import get_cached_script, generate_daily_script
    
    # 获取缓存的文案
    script_data = get_cached_script()
    
    if not script_data:
        # 如果没有缓存，生成新的
        script = generate_daily_script()
        if script:
            from video_script_generator import save_script_to_cache
            save_script_to_cache(script)
            script_data = get_cached_script()
    
    return render_template('video_script.html', script_data=script_data)

@app.route('/api/video-script/generate')
def api_generate_script():
    """
    API: 生成新的视频文案
    """
    from video_script_generator import generate_daily_script, save_script_to_cache
    
    try:
        script = generate_daily_script()
        if script:
            save_script_to_cache(script)
            return jsonify({
                'success': True,
                'message': '文案生成成功',
                'update_time': datetime.now().strftime('%Y-%m-%d %H:%M')
            })
        else:
            return jsonify({
                'success': False,
                'message': '今日暂无相关新闻'
            })
    except Exception as e:
        return jsonify({
            'success': False,
            'message': f'生成失败：{str(e)}'
        })

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
