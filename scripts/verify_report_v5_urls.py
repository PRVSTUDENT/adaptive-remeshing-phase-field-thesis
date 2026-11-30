import re, urllib.request

with open('docs/meetings/2026-12-02/METHOD_C_SUPERVISOR_MEETING_REPORT_20261202_v5.tex', 'r', encoding='utf-8') as f:
    text = f.read()

urls = re.findall(r'href\{(https://github\.com/[^\}]+)\}', text)
print(f'Found {len(urls)} URLs in report v5:')
all_ok = True
for i, u in enumerate(urls, 1):
    req = urllib.request.Request(u, method='HEAD', headers={'User-Agent': 'Mozilla/5.0'})
    try:
        resp = urllib.request.urlopen(req, timeout=15)
        status = resp.status
    except Exception as e:
        status = str(e)
        all_ok = False
    print(f'[{i}/{len(urls)}] Status {status}: {u}')

if all_ok and len(urls) == 10:
    print('ALL 10 VIDEO URLS VERIFIED RESOLVING HTTP 200!')
else:
    print('SOME URLS FAILED OR COUNT != 10')
