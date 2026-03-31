"""
视频文案生成模块
使用 LLM 将世界杯相关新闻汇总成爆款视频文案风格
"""

from datetime import datetime, timedelta
import random
import requests
import json
from llm_config import LLM_CONFIG

# 模板变量定义
INTRO_TEMPLATES = [
    "🔥 各位球迷朋友，重磅消息来了！",
    "⚽ 世界杯最新动态，速来围观！",
    "🏆 足球圈今日大事件，你绝对不能错过！",
    "🔥 突发！世界杯又有新消息，球迷们沸腾了！",
    "⚽ 最新世界杯资讯，快来看！"
]

EMOTION_WORDS = ["炸裂", "重磅", "震撼", "激动", "惊喜", "意外", "震惊", "兴奋"]

TRANSITION_PHRASES = [
    "别急，重头戏还在后面！",
    "更精彩的来了！",
    "还有更重磅的消息！",
    "接下来的消息更让人振奋！",
    "继续往下看，还有惊喜！"
]

INTERACTION_PHRASES = [
    "兄弟们怎么看？评论区聊聊！",
    "大家对这个消息有什么看法？",
    "你支持哪一方？评论区告诉我！",
    "欢迎在评论区发表你的观点！",
    "说说你的看法，评论区见！"
]

OUTRO_TEMPLATES = [
    "以上就是今日世界杯的全部资讯，喜欢的朋友别忘了点赞、关注、分享！",
    "今天的新闻就到这里，想要了解更多世界杯动态，记得关注我们！",
    "感谢大家的观看，我们会持续为你带来最新的世界杯资讯！",
    "喜欢的话请点赞支持，我们明天见！",
    "关注我，获取更多世界杯独家资讯！"
]

# LLM API 配置
LLM_API_KEY = LLM_CONFIG.get('api_key', '')
LLM_API_BASE = LLM_CONFIG.get('api_base', 'https://api.siliconflow.cn/v1')
LLM_MODEL = LLM_CONFIG.get('model', 'Qwen/Qwen2.5-72B-Instruct')

def call_llm_api(prompt, max_tokens=3000):
    """
    调用 LLM API 生成文案
    
    Args:
        prompt: 提示词
        max_tokens: 最大生成长度
    """
    # 检查是否配置了 API key
    if not LLM_API_KEY:
        print("[提示] 未配置 LLM API key，请查看 llm_config.py 文件")
        return None
    
    headers = {
        "Authorization": f"Bearer {LLM_API_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": LLM_MODEL,
        "messages": [
            {
                "role": "system",
                "content": "你是一个专业的短视频文案创作者，擅长创作爆款足球新闻文案。你的文案风格激情四射、引人入胜，善于使用情绪化表达和互动引导。"
            },
            {
                "role": "user",
                "content": prompt
            }
        ],
        "max_tokens": max_tokens,
        "temperature": 0.8,
        "top_p": 0.9
    }
    
    try:
        response = requests.post(
            f"{LLM_API_BASE}/chat/completions",
            headers=headers,
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            if 'choices' in result and len(result['choices']) > 0:
                content = result['choices'][0]['message']['content']
                return content
        else:
            print(f"LLM API 调用失败：{response.status_code} - {response.text}")
    except Exception as e:
        print(f"LLM API 调用异常：{e}")
    
    return None

def generate_script_with_llm(news_list, word_count_target=2500):
    """
    使用 LLM 生成爆款视频文案
    
    Args:
        news_list: 新闻列表
        word_count_target: 目标字数
    """
    if not news_list:
        return None
    
    # 准备新闻数据
    news_content = []
    for i, news in enumerate(news_list[:10], 1):  # 最多使用 10 条新闻
        title = news.get('title', '')
        summary = news.get('summary', '')
        source = news.get('source', '')
        category = news.get('category', '')
        
        news_content.append(f"""
【新闻{i}】
标题：{title}
来源：{source} | 分类：{category}
内容摘要：{summary}
""")
    
    news_text = "\n".join(news_content)
    
    # 构建提示词
    prompt = f"""
请根据以下今日世界杯相关新闻，创作一篇爆款短视频文案。

{news_text}

要求：
1. 字数在 2500-3000 字之间
2. 文案风格要激情四射、引人入胜，符合短视频平台特点
3. 结构完整，包括：
   - 开头：用爆炸性语言吸引观众（使用🔥⚽🏆等 emoji）
   - 主体：逐条解读新闻，每条新闻包含：
     * 情绪化标题（使用【炸裂】【重磅】【震撼】等标签）
     * 新闻来源标注
     * 详细解读（口语化、情绪化表达）
     * 专业分析（💡 小编观点）
   - 转场：自然过渡（"别急，重头戏还在后面"）
   - 互动：引导评论（"兄弟们怎么看？评论区聊聊"）
   - 结尾：引导关注、点赞、分享
4. 在文案开头标注刷新时间（格式：📅 文案刷新时间：2026 年 03 月 25 日 18:00）
5. 使用分隔线（━━━━━━━━━━━━━━━━━━━━）分隔不同新闻
6. 只汇总当天的世界杯相关新闻

请直接输出完整的文案内容，不需要解释。
"""
    
    # 调用 LLM
    print(f"[LLM] 正在调用 AI 生成文案...")
    script = call_llm_api(prompt, max_tokens=3500)
    
    if script:
        print(f"[LLM] 文案生成成功，长度：{len(script)} 字")
        return script
    else:
        print(f"[LLM] 文案生成失败，使用备用方案")
        return None

def generate_script_template(news_list, word_count_target=2500):
    """
    备用方案：使用模板生成文案（当 LLM 不可用时）
    """
    if not news_list:
        return None
    
    # 文案开头
    script_parts = []
    
    # 1. 吸引眼球的开头
    intro = random.choice(INTRO_TEMPLATES)
    script_parts.append(intro)
    script_parts.append("")
    
    # 2. 时间标识
    now = datetime.now()
    time_str = now.strftime('%Y年%m月%d日 %H:%M')
    script_parts.append(f"📅 文案刷新时间：{time_str}")
    script_parts.append("")
    
    # 3. 主要内容
    script_parts.append("━━━━━━━━━━━━━━━━━━━━")
    script_parts.append("")
    
    current_word_count = len(''.join(script_parts))
    
    for i, news in enumerate(news_list, 1):
        if current_word_count >= word_count_target:
            break
        
        title = news.get('title', '')
        summary = news.get('summary', '')
        source = news.get('source', '')
        category = news.get('category', '')
        
        # 新闻标题（加情绪词）
        emotion = random.choice(EMOTION_WORDS)
        script_parts.append(f"【{emotion}】第{i}条：{title}")
        script_parts.append("")
        
        # 新闻来源
        script_parts.append(f"📺 消息来源：{source} | 栏目：{category}")
        script_parts.append("")
        
        # 详细内容解读（扩展摘要）
        if len(summary) > 50:
            # 将摘要扩展成更口语化的表达
            expanded = expand_summary(summary, emotion)
            script_parts.append(expanded)
        else:
            script_parts.append(f"据{source}报道，{summary}")
        
        script_parts.append("")
        
        # 每 2 条新闻后添加互动或转场
        if i % 2 == 0 and i < len(news_list):
            if i < len(news_list) - 1:
                transition = random.choice(TRANSITION_PHRASES)
                script_parts.append(transition)
                script_parts.append("")
            else:
                interaction = random.choice(INTERACTION_PHRASES)
                script_parts.append(interaction)
                script_parts.append("")
        
        script_parts.append("━━━━━━━━━━━━━━━━━━━━")
        script_parts.append("")
        
        current_word_count = len(''.join(script_parts))
    
    # 4. 结尾
    outro = random.choice(OUTRO_TEMPLATES)
    script_parts.append("")
    script_parts.append(outro)
    
    # 组合完整文案
    full_script = '\n'.join(script_parts)
    
    print(f"[模板] 文案生成成功，长度：{len(full_script)} 字")
    return full_script

def get_news_by_date(date=None):
    """
    获取指定日期的新闻（只获取当天的世界杯相关新闻）
    
    Args:
        date: 日期，默认为今天
    """
    from app import get_cached_news, fetch_and_cache_news
    
    if date is None:
        date = datetime.now()
    
    # 刷新新闻缓存（强制重新获取）
    fetch_and_cache_news()
    
    # 获取所有新闻
    all_news = get_cached_news()
    
    # 只筛选当天的新闻
    today_str = date.strftime('%Y-%m-%d')
    today_news = [news for news in all_news if news.get('date') == today_str]
    
    # 如果当天新闻不足，使用最近 2 天的新闻
    if len(today_news) < 3:
        print(f"[提示] 当天新闻不足 ({len(today_news)} 条)，使用最近 2 天的新闻")
        yesterday = (date - timedelta(days=1)).strftime('%Y-%m-%d')
        yesterday_news = [news for news in all_news if news.get('date') == yesterday]
        today_news.extend(yesterday_news)
    
    # 如果还是没有新闻，使用所有新闻
    if len(today_news) < 3:
        print(f"[提示] 最近 2 天新闻不足 ({len(today_news)} 条)，使用所有新闻")
        today_news = all_news
    
    # 按热度（浏览量）排序
    today_news.sort(key=lambda x: x.get('views', 0), reverse=True)
    
    print(f"[文案生成] 获取到 {len(today_news)} 条新闻用于生成文案")
    return today_news

def generate_video_script(news_list, word_count_target=2500):
    """
    生成爆款视频文案
    
    Args:
        news_list: 新闻列表
        word_count_target: 目标字数
    """
    if not news_list:
        return None
    
    # 文案开头
    script_parts = []
    
    # 1. 吸引眼球的开头
    intro = random.choice(INTRO_TEMPLATES)
    script_parts.append(intro)
    script_parts.append("")
    
    # 2. 时间标识
    now = datetime.now()
    time_str = now.strftime('%Y年%m月%d日 %H:%M')
    script_parts.append(f"📅 文案刷新时间：{time_str}")
    script_parts.append("")
    
    # 3. 主要内容
    script_parts.append("━━━━━━━━━━━━━━━━━━━━")
    script_parts.append("")
    
    current_word_count = len(''.join(script_parts))
    
    for i, news in enumerate(news_list, 1):
        if current_word_count >= word_count_target:
            break
        
        title = news.get('title', '')
        summary = news.get('summary', '')
        source = news.get('source', '')
        category = news.get('category', '')
        
        # 新闻标题（加情绪词）
        emotion = random.choice(EMOTION_WORDS)
        script_parts.append(f"【{emotion}】第{i}条：{title}")
        script_parts.append("")
        
        # 新闻来源
        script_parts.append(f"📺 消息来源：{source} | 栏目：{category}")
        script_parts.append("")
        
        # 详细内容解读（扩展摘要）
        if len(summary) > 50:
            # 将摘要扩展成更口语化的表达
            expanded = expand_summary(summary, emotion)
            script_parts.append(expanded)
        else:
            script_parts.append(f"据{source}报道，{summary}")
        
        script_parts.append("")
        
        # 每 2 条新闻后添加互动或转场
        if i % 2 == 0 and i < len(news_list):
            if i < len(news_list) - 1:
                transition = random.choice(TRANSITION_PHRASES)
                script_parts.append(transition)
                script_parts.append("")
            else:
                interaction = random.choice(INTERACTION_PHRASES)
                script_parts.append(interaction)
                script_parts.append("")
        
        script_parts.append("━━━━━━━━━━━━━━━━━━━━")
        script_parts.append("")
        
        current_word_count = len(''.join(script_parts))
    
    # 4. 结尾
    outro = random.choice(OUTRO_TEMPLATES)
    script_parts.append("")
    script_parts.append(outro)
    
    # 组合完整文案
    full_script = '\n'.join(script_parts)
    
    return full_script

def expand_summary(summary, emotion_word):
    """
    将新闻摘要扩展成更详细、更口语化的解读
    """
    # 清理摘要
    summary = summary.replace('...', '。').replace('.', '。')
    
    # 添加情绪化表达
    expansions = [
        f"这个消息一出，整个足球圈都{emotion_word}了！",
        f"说实话，看到这个新闻我也很{emotion_word}，",
        f"各位球迷朋友，这个消息真的是太{emotion_word}了！",
        f"让我来给大家详细解读一下这个{emotion_word}的消息：",
    ]
    
    intro = random.choice(expansions)
    
    # 详细解读
    detailed = f"{intro}\n\n{summary}"
    
    # 添加分析
    analysis = f"\n\n💡 小编观点：这个消息背后透露出的信息量很大，值得我们深入思考。"
    analysis += f"\n\n首先，从专业角度来看，这对各支球队的战术布置和人员安排都会产生深远影响。"
    analysis += f"\n\n其次，这对世界杯的格局可能会产生重要影响。"
    analysis += f"\n\n最后，作为球迷，我们要理性看待这个消息，既要看到机遇，也要看到挑战。"
    
    detailed += analysis
    
    return detailed

def generate_daily_script():
    """
    生成当日的视频文案（使用 LLM）
    """
    # 获取当天新闻
    news_list = get_news_by_date()
    
    if not news_list:
        return None
    
    # 优先使用 LLM 生成文案
    script = generate_script_with_llm(news_list)
    
    # 如果 LLM 生成失败，使用备用模板方案
    if not script:
        script = generate_script_template(news_list)
    
    return script

def save_script_to_cache(script):
    """
    将生成的文案保存到缓存
    """
    from app import video_script_cache
    
    cache_date = datetime.now().strftime('%Y-%m-%d')
    video_script_cache['script'] = script
    video_script_cache['date'] = cache_date
    video_script_cache['update_time'] = datetime.now().strftime('%Y-%m-%d %H:%M')
    
    return True

def get_cached_script():
    """
    获取缓存的文案
    """
    from app import video_script_cache
    
    if 'script' in video_script_cache:
        return video_script_cache
    
    return None
