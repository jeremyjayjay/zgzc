import requests
from bs4 import BeautifulSoup
import re

r = requests.get('https://www.sporttery.cn/jc/zqszsc/index.html', headers={'User-Agent': 'Mozilla/5.0'}, timeout=15)
soup = BeautifulSoup(r.text, 'html.parser')

print(f'Status: {r.status_code}')
print(f'Content length: {len(r.text)}')

cells = soup.find_all(class_=lambda x: x and 'cell' in x.lower() if x else False)
print(f'找到 cell 类元素: {len(cells)}')

scripts = soup.find_all('script')
for s in scripts:
    if s.string and ('api' in s.string.lower() or 'match' in s.string.lower()):
        text = s.string
        urls = re.findall(r'["\'](https?://[^"\']+)["\']', text)
        if urls:
            print(f'Found URLs: {urls[:5]}')
        break

body = soup.find('body')
if body:
    text = body.get_text()[:500]
    print(f'Body text: {text}')
