"""
LLM API 配置文件
请在这里填写您的 API 密钥
"""

# 硅基流动 API（推荐，性价比高）
LLM_CONFIG = {
    'api_key': '',  # 请填写您的 API key，例如：'sk-xxxxxxxxxxxxxxxx'
    'api_base': 'https://api.siliconflow.cn/v1',
    'model': 'Qwen/Qwen2.5-72B-Instruct',  # 通义千问 72B 模型
}

# 备用配置：可以使用其他兼容 OpenAI 格式的 API
# 例如：DeepSeek、智谱 AI、月之暗面等
# LLM_CONFIG = {
#     'api_key': 'your-api-key',
#     'api_base': 'https://api.deepseek.com/v1',
#     'model': 'deepseek-chat',
# }
