import ast

def patch(source):
    tree=ast.parse(source)
    fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='cleanup_orphaned_videos')
    lines=source.splitlines(True)
    lines[fn.lineno-1:fn.end_lineno]=['def cleanup_orphaned_videos(max_age=24 * 3600):\n','    return 0  # Media deletion requires an explicit operator action.\n']
    source=''.join(lines)
    if 'from storage_guard import assert_storage, guard' not in source:
        source=source.replace('MAX_FILE =','from storage_guard import assert_storage, guard\nassert_storage()  # Must precede directory creation.\n\nMAX_FILE =',1)
        source=source.replace('    def do_GET(self):','    @guard\n    def do_GET(self):',1)
        source=source.replace('    def do_POST(self):','    @guard\n    def do_POST(self):',1)
        source=source.replace('            UPLOAD_LOCK.acquire()','            UPLOAD_LOCK.acquire()\n            assert_storage()  # Recheck after waiting in the queue.',1)
    # Preserve source files after failed conversion, including retry paths.
    tree=ast.parse(source);lines=source.splitlines(True)
    removals=[]
    for node in ast.walk(tree):
        if isinstance(node,ast.Try) and len(node.body)==1 and isinstance(node.body[0],ast.Expr):
            call=node.body[0].value
            if isinstance(call,ast.Call) and isinstance(call.func,ast.Attribute) and isinstance(call.func.value,ast.Name) and call.func.value.id=='os' and call.func.attr=='remove' and call.args and isinstance(call.args[0],ast.Name) and call.args[0].id in ('path','target'):
                # Keep explicit drama-delete behavior (its try is one-line).
                if node.body[0].lineno>node.lineno:
                    removals.append(node)
    for node in sorted(removals,key=lambda n:n.lineno,reverse=True):
        lines[node.lineno-1:node.end_lineno]=[' '*node.col_offset+'pass  # Preserve source media for diagnosis and retry.\n']
    result=''.join(lines);compile(result,'upload-server.py','exec');return result
