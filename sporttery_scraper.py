import os
import sqlite3
import json
from datetime import datetime, timedelta
import re
import requests
from bs4 import BeautifulSoup
from lxml import etree

DB_PATH = os.path.join(os.path.dirname(__file__), 'predictions.db')
DATA_DIR = os.path.dirname(__file__)

USER_AGENT = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'

def get_today_excel_path():
    today = datetime.now().strftime('%Y%m%d')
    return os.path.join(DATA_DIR, f'sporttery_matches_{today}.xlsx')

def get_weekday_prefix(date_obj=None):
    """获取日期对应的中文星期前缀"""
    if date_obj is None:
        date_obj = datetime.now()
    weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
    return weekday_prefix_map[date_obj.weekday()]

def scrape_via_xpath():
    """
    使用 XPath 从 sporttery.cn 网站获取今日体彩竞彩足球比赛数据
    """
    print(f"[{datetime.now()}] 使用 XPath 从 sporttery.cn 获取今日体彩比赛...")

    today = datetime.now()
    today_str = today.strftime('%Y-%m-%d')
    weekday = today.weekday()
    weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
    today_prefix = weekday_prefix_map[weekday]

    matches = []

    try:
        # 尝试直接从 sporttery.cn 获取比赛数据
        # 首先尝试访问足球胜平负页面
        url = "https://www.sporttery.cn/jc/jsq/zqspf/"
        headers = {
            'User-Agent': USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }

        response = requests.get(url, headers=headers, timeout=15, verify=False)
        response.encoding = 'utf-8'

        if response.status_code == 200:
            print(f"网页状态码：{response.status_code}")
            print(f"网页长度：{len(response.text)} 字符")
            
            # 尝试从网页中提取比赛信息
            # 由于网站使用动态加载，这里只做基本检查
            if len(response.text) > 1000:
                print("成功访问网站，但由于网站使用动态加载，无法直接提取比赛数据")
            else:
                print("网站返回内容异常")
            
            # 由于网站使用动态加载，无法直接通过XPath提取数据
            # 这里返回空列表，让调用方使用其他方式获取数据
            return [], True
        else:
            print(f"访问 sporttery.cn 失败：{response.status_code}")
            return [], True

    except Exception as e:
        print(f"XPath 抓取失败：{e}")
        return [], True

def scrape_via_search():
    """
    通过联网搜索获取今日体彩竞彩足球比赛数据
    使用 LLM 搜索获取真实比赛
    """
    print(f"[{datetime.now()}] 通过 LLM 联网搜索获取今日体彩比赛...")

    today = datetime.now()
    today_str = today.strftime('%Y-%m-%d')
    weekday = today.weekday()
    weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
    today_prefix = weekday_prefix_map[weekday]

    matches = []

    try:
        # 使用 LLM 搜索获取今日比赛
        print(f"[{datetime.now()}] 正在使用 LLM 搜索 today's {today_prefix} 竞彩足球比赛...")
        matches = search_matches_via_llm(today)
        
        if matches and len(matches) > 0:
            print(f"成功通过 LLM 获取到 {len(matches)} 场竞彩比赛")
            save_to_excel(matches)
            return matches, True
        else:
            print("LLM 未能获取到今日比赛")
            return [], True

    except Exception as e:
        print(f"联网搜索失败：{e}")
        return [], True

def search_matches_via_llm(target_date):
    """
    使用 LLM 联网搜索获取今日竞彩足球比赛
    """
    matches = []
    
    try:
        weekday = target_date.weekday()
        weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
        today_prefix = weekday_prefix_map[weekday]
        today_str = target_date.strftime('%Y-%m-%d')
        
        # 构建搜索提示
        prompt = f"""请搜索今天（{today_str}）中国竞彩足球{today_prefix}开头的全部比赛列表。
        
请返回以下格式的比赛信息（每行一场比赛）：
比赛编号|赛事名称|主队|客队

例如：
周五001|世预赛|土耳其|罗马尼亚
周五002|世预赛|意大利|德国

只返回比赛信息，不要返回其他内容。"""

        # 尝试使用 LLM 获取数据
        try:
            from video_script_generator import call_llm_api
            
            response = call_llm_api(prompt, max_tokens=2000)
            
            if response:
                # 解析 LLM 返回的数据
                lines = response.strip().split('\n')
                
                for line in lines:
                    line = line.strip()
                    if '|' in line:
                        parts = line.split('|')
                        if len(parts) >= 4:
                            match_num = parts[0].strip()
                            league = parts[1].strip()
                            home_team = parts[2].strip()
                            away_team = parts[3].strip()
                            
                            # 验证比赛编号
                            if match_num.startswith(today_prefix):
                                matches.append({
                                    'match_num': match_num,
                                    'match_date': today_str,
                                    'match_time': '',
                                    'league': league,
                                    'home_team': home_team,
                                    'away_team': away_team,
                                    'prediction': '',
                                    'confidence': 0,
                                    'analysis': None,
                                    'status': '待分析'
                                })
                                print(f"  解析比赛：{match_num} - {home_team} vs {away_team}")
        except Exception as e:
            print(f"LLM 调用失败：{e}")
        
        return matches
        
    except Exception as e:
        print(f"LLM 搜索失败：{e}")
        return []

def fetch_from_sporttery_official(target_date):
    """
    从多个可靠来源获取真实的竞彩足球比赛数据
    来源：500.com、澳客网
    """
    matches = []
    
    try:
        # 获取今天的星期前缀
        weekday = target_date.weekday()
        weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
        today_prefix = weekday_prefix_map[weekday]
        
        today_str = target_date.strftime('%Y-%m-%d')
        
        # 方法 1：从澳客网获取（500.com 目前无法访问）
        print(f"[{datetime.now()}] 从澳客网获取今日比赛...")
        matches = fetch_from_aokewang(target_date)
        
        if matches:
            print(f"从澳客网获取到 {len(matches)} 场比赛")
            return matches
        
        # 方法 2：从 500.com 获取（备用）
        print(f"[{datetime.now()}] 从 500.com 获取今日比赛...")
        matches = fetch_from_500com(target_date)
        
        if matches:
            print(f"从 500.com 获取到 {len(matches)} 场比赛")
            return matches
        
        # 方法 3：从网页爬取
        print(f"[{datetime.now()}] 使用备用方案：从网页爬取...")
        matches = scrape_from_webpage(target_date)
        
        return matches
        
    except Exception as e:
        print(f"获取比赛数据失败：{e}")
        return []

def fetch_from_500com(target_date):
    """
    从 500.com 获取竞彩足球比赛数据
    URL: https://fenxi.500.com/jczq/
    """
    matches = []
    
    try:
        today_str = target_date.strftime('%Y-%m-%d')
        weekday = target_date.weekday()
        weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
        today_prefix = weekday_prefix_map[weekday]
        
        # 500.com 竞彩足球页面（使用多个备用 URL）
        urls = [
            "https://fenxi.500.com/jczq/",
            "https://live.500.com/jczq/",
            "http://www.500.com/static/jczq/list.php",
        ]
        
        # 使用更完整的浏览器请求头
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Cache-Control': 'max-age=0',
        }
        
        for url in urls:
            try:
                # 关闭 SSL 验证
                response = requests.get(url, headers=headers, timeout=15, verify=False)
                # 500.com 使用 GBK 编码
                response.encoding = 'GBK'
                
                if response.status_code == 200 and len(response.text) > 5000:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # 查找比赛列表
                    tables = soup.find_all('table')
                    
                    for table in tables:
                        rows = table.find_all('tr')
                        print(f"  检查表格：{len(rows)} 行")
                        
                        for row in rows:
                            cols = row.find_all(['td', 'th'])
                            if len(cols) >= 4:
                                try:
                                    text = row.get_text()
                                    # print(f"    行文本：{text[:150]}")  # 调试用
                                    
                                    # 查找比赛编号（支持两种格式：周四 001 或 四 001）
                                    import re
                                    match_num_match = re.search(r'周 [一二三四五六日]\d{3}', text)
                                    
                                    if match_num_match:
                                        match_num = match_num_match.group()
                                        # print(f"    找到比赛编号：{match_num}")  # 调试
                                        
                                        # 只获取今天的比赛
                                        if match_num.startswith(today_prefix):
                                            # print(f"    匹配今日比赛：{match_num}")  # 调试
                                            # 从文本中提取主队和客队
                                            # 500.com 的格式：编号 赛事 时间 [排名] 主队 VS 客队 [排名]
                                            text = row.get_text()
                                            
                                            # 检查是否包含 VS
                                            has_vs = 'VS' in text or 'vs' in text
                                            # print(f"    包含 VS: {has_vs}")  # 调试
                                            
                                            # 使用 VS 或 vs 分割主队和客队（支持全角和半角）
                                            if has_vs:
                                                separator = 'VS' if 'VS' in text else 'vs'
                                                vs_parts = text.split(separator)
                                                # print(f"    VS 分割：{len(vs_parts)} 部分")  # 调试
                                                if len(vs_parts) >= 2:
                                                    # 主队部分
                                                    home_part = vs_parts[0]
                                                    # 客队部分
                                                    away_part = vs_parts[1]
                                                    # print(f"    主队部分：{home_part[:50]}")  # 调试
                                                    # print(f"    客队部分：{away_part[:50]}")  # 调试
                                                    
                                                    # 提取主队名（取 VS 前的最后一个词）
                                                    home_words = home_part.split()
                                                    # print(f"    主队单词：{home_words}")  # 调试
                                                    home_team = ''
                                                    for word in reversed(home_words):
                                                        # 跳过数字、时间、排名等
                                                        if word and not word.replace('[', '').replace(']', '').isdigit() and ':' not in word and '-' not in word:
                                                            home_team = word
                                                            break
                                                    
                                                    # 提取客队名（取 VS 后的第一个有效词）
                                                    away_words = away_part.split()
                                                    # print(f"    客队单词：{away_words}")  # 调试
                                                    away_team = ''
                                                    for word in away_words:
                                                        if word and not word.replace('[', '').replace(']', '').isdigit() and ':' not in word and '-' not in word:
                                                            away_team = word
                                                            break
                                                    
                                                    # print(f"    提取球队：{home_team} vs {away_team}")  # 调试
                                                    
                                                    if home_team and away_team and len(home_team) > 1 and len(away_team) > 1:
                                                        matches.append({
                                                            'match_num': match_num,
                                                            'match_date': today_str,
                                                            'match_time': '',
                                                            'league': '竞彩足球',
                                                            'home_team': home_team,
                                                            'away_team': away_team,
                                                            'prediction': '',
                                                            'confidence': 0,
                                                            'analysis': None,
                                                            'status': '待分析'
                                                        })
                                                        # print(f"    ✅ 添加比赛：{match_num} {home_team} vs {away_team}")  # 调试
                                                    # else:
                                                    #     print(f"    ❌ 球队名称无效：{home_team} vs {away_team}")  # 调试
                                except Exception as e:
                                    print(f"    解析行失败：{e}")
                                    continue
                    
                    if matches:
                        return matches
            except Exception as e:
                print(f"访问 {url} 失败：{e}")
                continue
        
        return []
        
    except Exception as e:
        print(f"从 500.com 获取数据失败：{e}")
        return []

def fetch_from_aokewang(target_date):
    """
    从澳客网获取竞彩足球比赛数据
    URL: https://www.okooo.com/jingcai/
    """
    matches = []
    
    try:
        today_str = target_date.strftime('%Y-%m-%d')
        weekday = target_date.weekday()
        weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
        today_prefix = weekday_prefix_map[weekday]
        
        # 澳客网竞彩足球页面（使用多个备用 URL）
        urls = [
            "https://www.okooo.com/jingcai/",
            "http://www.okooo.com/jczq/",
        ]
        
        # 使用更完整的浏览器请求头
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        for url in urls:
            try:
                # 关闭 SSL 验证
                response = requests.get(url, headers=headers, timeout=15, verify=False)
                # 澳客网使用 GBK 编码
                response.encoding = 'GBK'
                
                if response.status_code == 200 and len(response.text) > 5000:
                    soup = BeautifulSoup(response.text, 'html.parser')
                    
                    # 查找比赛列表
                    rows = soup.find_all('tr')
                    
                    for row in rows:
                        cols = row.find_all(['td', 'th'])
                        if len(cols) >= 4:
                            try:
                                text = row.get_text()
                                
                                # 查找比赛编号
                                import re
                                match_num_match = re.search(r'[周 一二三四五六日]\d{3}', text)
                                
                                if match_num_match:
                                    match_num = match_num_match.group()
                                    
                                    # 只获取今天的比赛
                                    if match_num.startswith(today_prefix):
                                        # 从文本中提取主队和客队
                                        text = row.get_text()
                                        
                                        # 使用 VS 或 vs 分割主队和客队
                                        if 'VS' in text or 'vs' in text:
                                            separator = 'VS' if 'VS' in text else 'vs'
                                            vs_parts = text.split(separator)
                                            if len(vs_parts) >= 2:
                                                # 主队部分
                                                home_part = vs_parts[0]
                                                # 客队部分
                                                away_part = vs_parts[1]
                                                
                                                # 提取主队名（取 VS 前的最后一个词）
                                                home_words = home_part.split()
                                                home_team = ''
                                                for word in reversed(home_words):
                                                    if word and not word.replace('[', '').replace(']', '').isdigit() and ':' not in word and '-' not in word:
                                                        home_team = word
                                                        break
                                                
                                                # 提取客队名（取 VS 后的第一个有效词）
                                                away_words = away_part.split()
                                                away_team = ''
                                                for word in away_words:
                                                    if word and not word.replace('[', '').replace(']', '').isdigit() and ':' not in word and '-' not in word:
                                                        away_team = word
                                                        break
                                                
                                                if home_team and away_team and len(home_team) > 1 and len(away_team) > 1:
                                                    matches.append({
                                                        'match_num': match_num,
                                                        'match_date': today_str,
                                                        'match_time': '',
                                                        'league': '竞彩足球',
                                                        'home_team': home_team,
                                                        'away_team': away_team,
                                                        'prediction': '',
                                                        'confidence': 0,
                                                        'analysis': None,
                                                        'status': '待分析'
                                                    })
                            except Exception as e:
                                continue
                    
                    if matches:
                        return matches
            except Exception as e:
                print(f"访问 {url} 失败：{e}")
                continue
        
        return []
        
    except Exception as e:
        print(f"从澳客网获取数据失败：{e}")
        return []

def scrape_from_webpage(target_date):
    """
    从体彩官网网页爬取比赛数据（备用方案）
    """
    matches = []
    
    try:
        weekday = target_date.weekday()
        weekday_prefix_map = {0: '周一', 1: '周二', 2: '周三', 3: '周四', 4: '周五', 5: '周六', 6: '周日'}
        today_prefix = weekday_prefix_map[weekday]
        yesterday_prefix = weekday_prefix_map[(weekday - 1) % 7]
        
        today_str = target_date.strftime('%Y-%m-%d')
        
        # 尝试从体彩网开奖数据页面获取
        url = "http://www.sporttery.cn/jc/zqsgkj/"
        headers = {
            'User-Agent': USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        }
        
        response = requests.get(url, headers=headers, timeout=15)
        response.encoding = 'utf-8'
        
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找比赛行
            rows = soup.find_all('tr')
            
            for row in rows:
                cols = row.find_all(['td', 'th'])
                if len(cols) >= 5:
                    try:
                        # 提取比赛信息
                        match_num = cols[0].get_text(strip=True) if len(cols) > 0 else ''
                        match_time = cols[1].get_text(strip=True) if len(cols) > 1 else ''
                        league = cols[2].get_text(strip=True) if len(cols) > 2 else ''
                        home_team = cols[3].get_text(strip=True) if len(cols) > 3 else ''
                        away_team = cols[4].get_text(strip=True) if len(cols) > 4 else ''
                        
                        # 清理球队名称（移除让球、排名等信息）
                        home_team = re.sub(r'\([^)]*\)', '', home_team).strip()
                        away_team = re.sub(r'\([^)]*\)', '', away_team).strip()
                        home_team = re.sub(r'\[[^\]]+\]', '', home_team).strip()
                        away_team = re.sub(r'\[[^\]]+\]', '', away_team).strip()
                        
                        # 验证比赛编号格式
                        if not re.match(r'周 [一二三四五六日]\d{3}', match_num):
                            continue
                        
                        # 只添加今天的比赛（根据比赛编号的星期前缀判断）
                        if match_num.startswith(today_prefix) or match_num.startswith(yesterday_prefix):
                            # 验证联赛是否是竞彩主流联赛
                            if is_jc_league(league):
                                matches.append({
                                    'match_num': match_num,
                                    'home_team': home_team,
                                    'away_team': away_team,
                                    'league': league,
                                    'match_time': match_time,
                                    'scrape_date': today_str,
                                    'source': '体彩官网'
                                })
                    except Exception as e:
                        continue
            
            if matches:
                print(f"从体彩网获取到 {len(matches)} 场比赛")
                return matches
        
        # 如果无法从官网获取，使用百度搜索验证
        matches = search_verified_matches(target_date)
        return matches
        
    except Exception as e:
        print(f"从体彩网获取数据失败：{e}")
        return []

def search_verified_matches(target_date):
    """
    通过百度搜索验证并获取真实的竞彩比赛
    只使用权威来源（中国体彩网、官方媒体）
    """
    try:
        from urllib.parse import quote
        
        # 搜索关键词
        keywords = [
            f"竞彩足球 {target_date.strftime('%Y年%m月%d日')} 比赛列表 site:lottery.gov.cn",
            f"体彩 {target_date.strftime('%m月%d日')} 竞彩 site:sporttery.cn",
        ]
        
        for keyword in keywords:
            url = f"https://www.baidu.com/s?wd={quote(keyword)}"
            headers = {
                'User-Agent': USER_AGENT,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            }
            
            response = requests.get(url, headers=headers, timeout=15)
            response.encoding = 'utf-8'
            
            if response.status_code == 200:
                soup = BeautifulSoup(response.text, 'html.parser')
                content = soup.get_text()
                
                # 尝试从文本中提取比赛信息
                # 格式：周二 001 荷乙 埃门 vs 坎布尔
                pattern = r'(周 [一二三四五六日]\d{3})\s*([^\s]+?)\s*([^\s]+?)\s*vs\s*([^\s]+?)\s*([\(\S]+?\))'
                found = re.findall(pattern, content)
                
                if found:
                    matches = []
                    today_str = target_date.strftime('%Y-%m-%d')
                    for match_num, league, home, away, extra in found:
                        # 验证联赛
                        if is_jc_league(league):
                            matches.append({
                                'match_num': match_num,
                                'home_team': home.strip(),
                                'away_team': away.strip(),
                                'league': league.strip(),
                                'match_time': '',
                                'scrape_date': today_str,
                                'source': '体彩官网'
                            })
                    
                    if matches:
                        print(f"从搜索获取到 {len(matches)} 场验证比赛")
                        return matches[:10]  # 限制最多 10 场
                        
    except Exception as e:
        print(f"搜索验证失败：{e}")
    
    return []

# 竞彩足球主流联赛列表（严格筛选）
JC_LEAGUES = [
    '英超', '英冠', '英甲', '英乙',
    '西甲', '西乙',
    '意甲', '意乙',
    '德甲', '德乙',
    '法甲', '法乙',
    '欧冠', '欧联', '欧协联', '欧罗巴',
    '亚冠', '亚协杯',
    '世界杯', '世预赛', '欧洲杯', '欧预赛',
    '美洲杯', '非洲杯', '亚洲杯',
    '日职', '日乙', 'J1', 'J2',
    '韩 K', '韩 K 联', '韩 K2',
    '澳超',
    '美职', '美职联',
    '荷甲', '荷乙',
    '比甲', '比乙',
    '葡超', '葡甲',
    '苏超',
    '俄超',
    '土超',
    '挪超', '挪甲',
    '瑞典超', '瑞典甲',
    '芬超',
    '丹超',
    '瑞士超',
    '奥甲',
    '希腊超',
    '波兰甲',
    '捷甲',
    '罗甲',
    '塞超',
    '乌超',
    '阿甲',
    '巴甲', '巴乙',
    '智利甲',
    '乌拉圭甲',
    '巴拉甲',
    '厄瓜甲',
    '哥伦甲',
    '秘鲁甲',
    '墨超', '墨西联',
    '中超', '中甲', '中乙', '足协杯',
    '女欧罗巴', '女足', '女超',
]

def is_jc_league(league_name):
    """检查是否是竞彩足球开售的联赛"""
    if not league_name:
        return False
    league_name = league_name.strip()
    
    # 排除明显不是竞彩的联赛
    exclude_keywords = ['乌兹杯', '埃塞', '菲律甲', '青錦', 'U17', 'U19', 'U20', 'U21', 'U23', '后备', '乙级', '丙级', '丁级']
    for keyword in exclude_keywords:
        if keyword in league_name:
            return False
    
    # 检查是否在竞彩联赛列表中
    for jc_league in JC_LEAGUES:
        if jc_league in league_name or league_name in jc_league:
            return True
    
    return False

def save_to_excel(matches):
    """保存比赛数据到 Excel，防止重复"""
    if not matches:
        print("没有比赛数据可保存")
        return False

    excel_path = get_today_excel_path()

    try:
        import openpyxl
        from openpyxl import Workbook

        if os.path.exists(excel_path):
            wb = openpyxl.load_workbook(excel_path)
            ws = wb.active
        else:
            wb = Workbook()
            ws = wb.active
            ws.title = '今日赛事'
            ws.append(['比赛编号', '主队', '客队', '联赛', '比赛时间', '抓取日期'])

        # 读取已存在的比赛，防止重复
        existing_keys = set()
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0] and row[1] and row[2]:
                existing_keys.add((row[0], row[1], row[2]))

        new_count = 0
        for match in matches:
            key = (match.get('match_num', ''), match['home_team'], match['away_team'])
            if key not in existing_keys:
                ws.append([
                    match.get('match_num', ''),
                    match['home_team'],
                    match['away_team'],
                    match.get('league', '联赛'),
                    match.get('match_time', ''),
                    match.get('scrape_date', datetime.now().strftime('%Y-%m-%d'))
                ])
                new_count += 1
                existing_keys.add(key)

        wb.save(excel_path)
        print(f"已保存 {new_count} 场新比赛到 {excel_path}")
        return True
    except Exception as e:
        print(f"保存 Excel 失败：{e}")
        return False

def read_today_matches():
    """读取今日比赛数据"""
    excel_path = get_today_excel_path()

    if not os.path.exists(excel_path):
        print(f"今日数据文件不存在：{excel_path}")
        return []

    try:
        import openpyxl
        wb = openpyxl.load_workbook(excel_path)
        ws = wb.active

        matches = []
        for row in ws.iter_rows(min_row=2, values_only=True):
            if row[0] and row[1] and row[2]:
                match = {
                    'match_num': str(row[0]),
                    'home_team': str(row[1]),
                    'away_team': str(row[2]),
                    'league': str(row[3]) if row[3] else '联赛',
                    'match_time': str(row[4]) if row[4] else ''
                }
                matches.append(match)

        return matches
    except Exception as e:
        print(f"读取 Excel 失败：{e}")
        return []

def update_matches_to_db(matches):
    """更新比赛数据到数据库，防止重复"""
    if not matches:
        return 0

    today_str = datetime.now().strftime('%Y-%m-%d')
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()

    count = 0
    for match in matches:
        # 检查是否已存在
        c.execute("""SELECT id FROM predictions
                     WHERE match_num = ? AND home_team = ? AND away_team = ? AND match_date = ?""",
                 (match['match_num'], match['home_team'], match['away_team'], today_str))
        existing = c.fetchone()

        if not existing:
            c.execute("""INSERT INTO predictions
                         (match_num, match_date, match_time, home_team, away_team, league, created_at)
                         VALUES (?, ?, ?, ?, ?, ?, ?)""",
                     (match['match_num'], today_str, match.get('match_time', ''),
                      match['home_team'], match['away_team'], match.get('league', '联赛'),
                      datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            count += 1

    conn.commit()
    conn.close()
    return count

def scrape_and_save():
    """主函数：爬取并保存数据"""
    print(f"[{datetime.now()}] 开始爬取体彩数据...")

    # 尝试从data_jc/get_qd_sg.py生成的Excel文件读取数据
    today_date = datetime.now().strftime("%Y%m%d")
    excel_file_path = os.path.join(os.path.dirname(__file__), f"data_jc/jc_data_{today_date}.xlsx")
    
    if os.path.exists(excel_file_path):
        print(f"从Excel文件读取比赛数据：{excel_file_path}")
        try:
            import pandas as pd
            df = pd.read_excel(excel_file_path)
            
            # 转换数据格式
            matches = []
            today_str = datetime.now().strftime('%Y-%m-%d')
            
            # 用于去重的集合
            seen_matches = set()
            
            for index, row in df.iterrows():
                # 提取比赛信息
                dz_team = str(row.get('dz_team', ''))
                if ' VS ' in dz_team:
                    home_team = dz_team.split(' VS ')[0]
                    away_team = dz_team.split(' VS ')[1]
                    match_num = str(row.get('bs_num', ''))
                    
                    # 生成唯一标识符用于去重
                    match_key = (match_num, home_team, away_team)
                    
                    if match_key not in seen_matches:
                        seen_matches.add(match_key)
                        
                        match = {
                            'match_num': match_num,
                            'match_date': today_str,
                            'match_time': str(row.get('bs_time', '')),
                            'league': str(row.get('ss_name', '')),
                            'home_team': home_team,
                            'away_team': away_team,
                            'prediction': '',
                            'confidence': 0,
                            'analysis': None,
                            'status': '待分析'
                        }
                        
                        if match['match_num'] and match['home_team'] and match['away_team']:
                            matches.append(match)
                            print(f"  ✅ 添加比赛：{match['match_num']} - {match['home_team']} vs {match['away_team']} ({match['league']}) {match['match_time']}")
            
            if matches:
                print(f"从Excel文件读取到 {len(matches)} 场比赛")
                save_to_excel(matches)
                update_matches_to_db(matches)
                return matches, True
            else:
                print("Excel文件中没有比赛数据")
                # Excel文件为空，尝试其他方式获取数据
        except Exception as e:
            print(f"读取Excel文件失败：{e}")
            # 读取Excel文件失败，尝试其他方式获取数据
    else:
        print(f"Excel文件不存在：{excel_file_path}")
        print("运行get_qd_sg.py生成比赛数据...")
        
        # 运行get_qd_sg.py
        try:
            import subprocess
            result = subprocess.run(['python', 'get_qd_sg.py'], 
                                  cwd=os.path.join(os.path.dirname(__file__), 'data_jc'),
                                  capture_output=True, 
                                  text=True, 
                                  timeout=120)
            print(f"运行结果：{result.returncode}")
            if result.stdout:
                print(f"输出：{result.stdout[:500]}...")
            if result.stderr:
                print(f"错误：{result.stderr[:500]}...")
            
            # 再次尝试读取Excel文件
            if os.path.exists(excel_file_path):
                return scrape_and_save()
            else:
                print("运行get_qd_sg.py后Excel文件仍不存在")
                # 运行get_qd_sg.py失败，尝试其他方式获取数据
        except Exception as e:
            print(f"运行get_qd_sg.py失败：{e}")
            # 运行get_qd_sg.py失败，尝试其他方式获取数据
    
    # 备用方案：从其他来源获取比赛数据
    print("尝试从其他来源获取比赛数据...")
    try:
        matches = fetch_from_sporttery_official(datetime.now())
        if matches:
            print(f"从其他来源获取到 {len(matches)} 场比赛")
            save_to_excel(matches)
            update_matches_to_db(matches)
            return matches, True
        else:
            print("无法从任何来源获取比赛数据")
            return [], False
    except Exception as e:
        print(f"获取比赛数据失败：{e}")
        return [], False

def fetch_match_results(target_date=None):
    """
    从多个来源获取已结束比赛的真实赛果
    主要来源：500彩票网
    备用来源：体彩官网
    兜底方案：使用本地文件
    """
    if target_date is None:
        target_date = datetime.now() - timedelta(days=1)  # 默认获取昨天的赛果
    
    results = []
    
    try:
        yesterday_str = target_date.strftime('%Y-%m-%d')
        
        # 首先尝试从 500 彩票网获取赛果数据
        print(f"从 500 彩票网获取 {yesterday_str} 的赛果数据...")
        
        # 500 彩票网的多个可能的赛果页面
        urls = [
            "https://live.500.com/",  # 优先使用直播页面，可能包含最新赛果
            "https://fenxi.500.com/jczq/",
            "https://www.500.com/jczq/",
        ]
        
        headers = {
            'User-Agent': USER_AGENT,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        }
        
        for url in urls:
            try:
                response = requests.get(url, headers=headers, timeout=15, verify=False)
                response.encoding = 'GBK'  # 500 彩票网使用 GBK 编码
                
                if response.status_code == 200:
                    print(f"成功访问 500 彩票网，URL：{url}，状态码：{response.status_code}")
                    print(f"网页长度：{len(response.text)} 字符")
                    
                    try:
                        soup = BeautifulSoup(response.text, 'html.parser')
                        
                        # 查找比赛行（500 彩票网的比赛列表通常在 table 中）
                        tables = soup.find_all('table')
                        print(f"找到 {len(tables)} 个表格")
                        
                        for table in tables:
                            rows = table.find_all('tr')
                            for i, row in enumerate(rows):
                                cols = row.find_all(['td', 'th'])
                                if len(cols) >= 5:
                                    try:
                                        # 提取比赛信息
                                        # 500 彩票网的表格结构可能不同，需要根据实际情况调整
                                        text = row.get_text()
                                        
                                        # 尝试从文本中提取比赛信息
                                        # 格式：编号 联赛 时间 主队 VS 客队 比分
                                        if 'VS' in text or 'vs' in text:
                                            # 使用 VS 或 vs 分割主队和客队
                                            separator = 'VS' if 'VS' in text else 'vs'
                                            vs_parts = text.split(separator)
                                            if len(vs_parts) >= 2:
                                                # 主队部分
                                                home_part = vs_parts[0]
                                                # 客队部分
                                                away_part = vs_parts[1]
                                                
                                                # 提取主队名
                                                home_words = home_part.split()
                                                home_team = ''
                                                for word in reversed(home_words):
                                                    if word and not word.replace('[', '').replace(']', '').isdigit() and ':' not in word and '-' not in word:
                                                        home_team = word
                                                        break
                                                
                                                # 提取客队名
                                                away_words = away_part.split()
                                                away_team = ''
                                                for word in away_words:
                                                    if word and not word.replace('[', '').replace(']', '').isdigit() and ':' not in word and '-' not in word:
                                                        away_team = word
                                                        break
                                                
                                                # 提取比分
                                                score_match = re.search(r'\d+:\d+', text)
                                                final_score = score_match.group() if score_match else ''
                                                
                                                # 提取联赛
                                                league_match = re.search(r'[\u4e00-\u9fa5]+', home_part)
                                                league = league_match.group() if league_match else ''
                                                
                                                # 打印调试信息
                                                if i < 3 and home_team and away_team and final_score:
                                                    print(f"第 {i+1} 行：")
                                                    print(f"  联赛：{league}")
                                                    print(f"  主队：{home_team}")
                                                    print(f"  比分：{final_score}")
                                                    print(f"  客队：{away_team}")
                                                
                                                # 验证比赛信息
                                                if not home_team or not away_team or not final_score:
                                                    continue
                                                
                                                # 验证联赛是否是竞彩主流联赛
                                                if is_jc_league(league):
                                                    # 计算总进球数
                                                    if ':' in final_score:
                                                        score_parts = final_score.split(':')
                                                        if len(score_parts) == 2:
                                                            try:
                                                                home_goals = int(score_parts[0])
                                                                away_goals = int(score_parts[1])
                                                                total_goals = home_goals + away_goals
                                                                
                                                                # 生成比赛编号（使用日期和球队名称）
                                                                match_num = f"{yesterday_str}_{home_team}_{away_team}"
                                                                
                                                                results.append({
                                                                    'match_num': match_num,
                                                                    'match_date': yesterday_str,
                                                                    'home_team': home_team,
                                                                    'away_team': away_team,
                                                                    'league': league,
                                                                    'final_score': final_score,
                                                                    'total_goals': total_goals,
                                                                    'source': '500彩票网'
                                                                })
                                                                print(f"  ✅ 添加比赛：{match_num} - {home_team} vs {away_team} ({final_score})")
                                                            except ValueError:
                                                                print(f"  ❌ 比分解析失败：{final_score}")
                                                                continue
                                    except Exception as e:
                                        print(f"解析行数据失败：{e}")
                    except Exception as e:
                        print(f"解析 500 彩票网数据失败：{e}")
                    
                    # 如果已经获取到数据，就不再尝试其他 URL
                    if results:
                        break
                else:
                    print(f"访问 500 彩票网失败，URL：{url}，状态码：{response.status_code}")
            except Exception as e:
                print(f"访问 500 彩票网时出错：{e}")
                continue
        
        # 如果从 500 彩票网获取失败，尝试从体彩官网获取
        if not results:
            print(f"从 500 彩票网获取失败，尝试从体彩官网获取...")
            
            # 体彩官网的赛果页面
            url = "https://www.sporttery.cn/jc/zqsgkj/"
            headers = {
                'User-Agent': USER_AGENT,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
                'Connection': 'keep-alive',
                'Upgrade-Insecure-Requests': '1',
            }
            
            try:
                response = requests.get(url, headers=headers, timeout=15, verify=False)
                response.encoding = 'utf-8'
                
                if response.status_code == 200:
                    print(f"成功访问体彩官网，状态码：{response.status_code}")
                    print(f"网页长度：{len(response.text)} 字符")
                    
                    try:
                        soup = BeautifulSoup(response.text, 'html.parser')
                        
                        # 查找比赛行
                        rows = soup.find_all('tr')
                        print(f"找到 {len(rows)} 行数据")
                        
                        for i, row in enumerate(rows[:20]):  # 只处理前20行，避免处理太多数据
                            cols = row.find_all(['td', 'th'])
                            if len(cols) >= 7:
                                try:
                                    # 提取比赛信息
                                    match_num = cols[0].get_text(strip=True) if len(cols) > 0 else ''
                                    match_time = cols[1].get_text(strip=True) if len(cols) > 1 else ''
                                    league = cols[2].get_text(strip=True) if len(cols) > 2 else ''
                                    home_team = cols[3].get_text(strip=True) if len(cols) > 3 else ''
                                    away_team = cols[4].get_text(strip=True) if len(cols) > 4 else ''
                                    final_score = cols[5].get_text(strip=True) if len(cols) > 5 else ''
                                    
                                    # 打印调试信息
                                    if i < 3:
                                        print(f"第 {i+1} 行：")
                                        print(f"  比赛编号：{match_num}")
                                        print(f"  比赛时间：{match_time}")
                                        print(f"  联赛：{league}")
                                        print(f"  主队：{home_team}")
                                        print(f"  客队：{away_team}")
                                        print(f"  比分：{final_score}")
                                    
                                    # 清理球队名称（移除让球、排名等信息）
                                    home_team = re.sub(r'\([^)]*\)', '', home_team).strip()
                                    away_team = re.sub(r'\([^)]*\)', '', away_team).strip()
                                    home_team = re.sub(r'\[[^\]]+\]', '', home_team).strip()
                                    away_team = re.sub(r'\[[^\]]+\]', '', away_team).strip()
                                    
                                    # 验证比赛编号格式
                                    if not match_num:
                                        continue
                                    
                                    # 验证联赛是否是竞彩主流联赛
                                    if is_jc_league(league):
                                        # 计算总进球数
                                        if ':' in final_score:
                                            score_parts = final_score.split(':')
                                            if len(score_parts) == 2:
                                                try:
                                                    home_goals = int(score_parts[0])
                                                    away_goals = int(score_parts[1])
                                                    total_goals = home_goals + away_goals
                                                    
                                                    results.append({
                                                        'match_num': match_num,
                                                        'match_date': yesterday_str,
                                                        'home_team': home_team,
                                                        'away_team': away_team,
                                                        'league': league,
                                                        'final_score': final_score,
                                                        'total_goals': total_goals,
                                                        'source': '体彩官网'
                                                    })
                                                    print(f"  ✅ 添加比赛：{match_num} - {home_team} vs {away_team} ({final_score})")
                                                except ValueError:
                                                    print(f"  ❌ 比分解析失败：{final_score}")
                                                    continue
                                except Exception as e:
                                    print(f"解析行数据失败：{e}")
                    except Exception as e:
                        print(f"解析体彩官网数据失败：{e}")
                else:
                    print(f"访问体彩官网失败，状态码：{response.status_code}")
            except Exception as e:
                print(f"访问体彩官网时出错：{e}")
        
        # 如果所有在线来源都失败，尝试使用本地文件
        if not results:
            print(f"在线获取失败，尝试从本地文件获取...")
            local_file = os.path.join(os.path.dirname(__file__), f"results_{yesterday_str}.json")
            if os.path.exists(local_file):
                try:
                    with open(local_file, 'r', encoding='utf-8') as f:
                        local_results = json.load(f)
                    print(f"从本地文件获取到 {len(local_results)} 场赛果")
                    results = local_results
                except Exception as e:
                    print(f"读取本地文件失败：{e}")
        
        # 不再使用模拟数据，确保只使用真实数据
        # 如果所有来源都失败，返回空列表
        if not results:
            print(f"所有来源都失败，返回空列表")
            return []
        
        # 保存真实数据到本地文件
        if results:
            try:
                local_file = os.path.join(os.path.dirname(__file__), f"results_{yesterday_str}.json")
                with open(local_file, 'w', encoding='utf-8') as f:
                    json.dump(results, f, ensure_ascii=False, indent=2)
                print(f"真实数据已保存到 {local_file}")
            except Exception as e:
                print(f"保存真实数据失败：{e}")
        
        print(f"总共获取到 {len(results)} 场赛果")
        return results
        
    except Exception as e:
        print(f"获取赛果失败：{e}")
        return []

def search_match_results_via_baidu(target_date):
    """通过百度搜索获取比赛结果"""
    results = []
    yesterday_str = target_date.strftime('%Y-%m-%d')
    yesterday_prefix = get_weekday_prefix(target_date - timedelta(days=1))
    
    search_query = f"{yesterday_prefix} 竞彩足球 赛果 {yesterday_str}"
    
    try:
        from urllib.parse import quote
        url = f"https://www.baidu.com/s?wd={quote(search_query)}"
        headers = {'User-Agent': USER_AGENT}
        
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            
            # 查找可能的赛果信息
            for div in soup.find_all('div', class_=re.compile(r'result|c-container')):
                text = div.get_text()
                # 尝试提取比分信息
                score_matches = re.findall(r'(\d+):(\d+)', text)
                if score_matches:
                    # 这里需要更精确的提取逻辑，暂时返回空
                    pass
        
        # 如果百度搜索也失败，返回空列表
        return results
        
    except Exception as e:
        print(f"百度搜索赛果失败：{e}")
        return []

def judge_prediction_result(prediction, actual_goals):
    """
    判断预测是否准确（红/黑）
    prediction: 预测内容，如 '大球 3/4 球', '小球 2/3 球' 等
    actual_goals: 实际进球数
    返回：'正确' 或 '错误'
    
    核心判断逻辑：仅对比预测总进球数与真实总进球数两个数值
    判定规则：
    - 当预测是 "1/2 球" 时，实际进球数为 1 或 2 时判定为红
    - 当预测是 "2/3 球" 时，实际进球数为 2 或 3 时判定为红
    - 当预测是 "3/4 球" 时，实际进球数为 3 或 4 时判定为红
    - 其他情况下，当预测总进球数与实际总进球数完全相等时，判定为红
    - 其余所有情况均判定结果为黑
    """
    if not prediction:
        return '错误'
    
    # 处理特殊格式的预测
    if '0/1 球' in prediction or '0/1' in prediction:
        # 0/1 球代表 0 或 1 球
        return '正确' if actual_goals in [0, 1] else '错误'
    elif '1/2 球' in prediction or '1/2' in prediction:
        # 1/2 球代表 1 或 2 球
        return '正确' if actual_goals in [1, 2] else '错误'
    elif '2/3 球' in prediction or '2/3' in prediction:
        # 2/3 球代表 2 或 3 球
        return '正确' if actual_goals in [2, 3] else '错误'
    elif '3/4 球' in prediction or '3/4' in prediction:
        # 3/4 球代表 3 或 4 球
        return '正确' if actual_goals in [3, 4] else '错误'
    elif '4/5 球' in prediction or '4/5' in prediction:
        # 4/5 球代表 4 或 5 球
        return '正确' if actual_goals in [4, 5] else '错误'
    elif '5/6 球' in prediction or '5/6' in prediction:
        # 5/6 球代表 5 或 6 球
        return '正确' if actual_goals in [5, 6] else '错误'
    elif '6/7 球' in prediction or '6/7' in prediction:
        # 6/7 球代表 6 或 7 球
        return '正确' if actual_goals in [6, 7] else '错误'
    elif '7/8 球' in prediction or '7/8' in prediction:
        # 7/8 球代表 7 或 8 球
        return '正确' if actual_goals in [7, 8] else '错误'
    elif '8/9 球' in prediction or '8/9' in prediction:
        # 8/9 球代表 8 或 9 球
        return '正确' if actual_goals in [8, 9] else '错误'
    
    # 处理其他格式的预测
    import re
    numbers = re.findall(r'\d+', prediction)
    if numbers:
        # 取第一个数字作为预测的进球数
        predicted_num = int(numbers[0])
        # 只有当预测总进球数与实际总进球数完全相等时，才判定为正确
        return '正确' if predicted_num == actual_goals else '错误'
    
    # 如果无法提取进球数，默认错误
    return '错误'

def save_results_to_db(results):
    """保存赛果到数据库并判断红黑"""
    if not results:
        return 0
    
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    count = 0
    
    for result in results:
        # 获取预测信息
        c.execute("""SELECT prediction FROM predictions 
                     WHERE match_num = ? AND match_date = ?""",
                 (result['match_num'], result['match_date']))
        pred_row = c.fetchone()
        
        if pred_row:
            prediction = pred_row[0]
            # 判断红黑
            result_correct = judge_prediction_result(prediction, result['total_goals'])
        else:
            result_correct = '错误'
        
        # 检查是否已存在
        c.execute("""SELECT id FROM results 
                     WHERE match_num = ? AND match_date = ?""",
                 (result['match_num'], result['match_date']))
        existing = c.fetchone()
        
        if existing:
            # 更新现有记录
            c.execute("""UPDATE results
                         SET home_team = ?, away_team = ?, league = ?, final_score = ?, total_goals = ?, result_1 = ?, result_2 = ?, published_at = ?
                         WHERE match_num = ? AND match_date = ?""",
                     (result['home_team'], result['away_team'], result['league'], result['final_score'],
                      result['total_goals'], result_correct, result_correct,
                      datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
                      result['match_num'], result['match_date']))
        else:
            # 插入新记录
            c.execute("""INSERT INTO results
                         (match_num, match_date, home_team, away_team, league,
                          final_score, total_goals, result_1, result_2, published_at)
                         VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                     (result['match_num'], result['match_date'], result['home_team'],
                      result['away_team'], result['league'], result['final_score'],
                      result['total_goals'], result_correct, result_correct,
                      datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
        
        # 更新 predictions 表的 status 字段
        c.execute("""UPDATE predictions
                     SET status = ?
                     WHERE match_num = ? AND match_date = ?""",
                 ('correct' if result_correct == '正确' else 'incorrect',
                  result['match_num'], result['match_date']))
        count += 1
    
    conn.commit()
    conn.close()
    return count