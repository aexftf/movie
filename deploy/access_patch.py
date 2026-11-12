import ast

def patch(source):
    if 'from access_control import install as install_access' not in source:
        anchor="ThreadingHTTPServer(('127.0.0.1', 3100), UploadHandler).serve_forever()"
        if source.count(anchor)!=1:raise RuntimeError('Unknown server entry point')
        source=source.replace(anchor,'from access_control import install as install_access\ninstall_access(UploadHandler, globals())\n\n'+anchor)
    # Role-checked session replaces the shared password embedded in payout bodies.
    tree=ast.parse(source);lines=source.splitlines(True);targets=[]
    for node in ast.walk(tree):
        if isinstance(node,ast.If) and "body.get('adminPassword'" in ast.get_source_segment(source,node.test):targets.append(node)
    for node in sorted(targets,key=lambda n:n.lineno,reverse=True):
        lines[node.lineno-1:node.end_lineno]=[' '*node.col_offset+'# Authorization is enforced by access_control before this method.\n']
    result=''.join(lines)
    result=result.replace("row['operator'] = 'admin'", "row['operator'] = self.access_actor")
    result=result.replace("'operator': 'admin'", "'operator': self.access_actor")
    compile(result,'upload-server.py','exec');return result
