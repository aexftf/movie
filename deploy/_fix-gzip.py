import re, shutil, sys

P = '/etc/nginx/nginx.conf'
src = open(P, encoding='utf-8').read()

new_block = """\tgzip on;
\tgzip_vary on;
\tgzip_proxied any;
\tgzip_comp_level 6;
\tgzip_buffers 16 8k;
\tgzip_http_version 1.1;
\tgzip_min_length 1024;
\tgzip_types text/plain text/css application/json application/javascript application/x-javascript text/xml application/xml application/xml+rss text/javascript image/svg+xml;
"""

# 精确匹配第 46~53 行那一段（从 "gzip on;" 到被注释的 gzip_types 行）
pat = re.compile(r'\tgzip on;\n[\s\S]*?\t# gzip_types[^\n]*\n')
m = pat.search(src)
if not m:
    print('!! 没匹配到 gzip 段，未修改')
    sys.exit(1)

old = m.group(0)
print('=== 原文 ===')
print(old)
out = src[:m.start()] + new_block + src[m.end():]
open(P, 'w', encoding='utf-8').write(out)
print('=== 新文 ===')
print(new_block)
print('已写入', P)
