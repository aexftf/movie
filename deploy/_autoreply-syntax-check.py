"""部署后语法校验：用 ast.parse 而不是 py_compile。

py_compile 会在目标目录写 __pycache__，而 www-data 对 /var/lib/shortmax
没有写权限，必然报 [Errno 13] Permission denied —— 这是踩过的坑。
"""
import ast

for path in ('/var/lib/shortmax/upload-server.py', '/var/lib/shortmax/access_control.py'):
    ast.parse(open(path, encoding='utf-8').read())
    print('    语法 OK', path)
