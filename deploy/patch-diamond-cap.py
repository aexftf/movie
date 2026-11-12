from pathlib import Path
import ast,sys,shutil,time
p=Path(sys.argv[1]);s=p.read_text(encoding='utf-8-sig');n=s.replace("'diamond': 150", "'diamond': 200")
tree=ast.parse(n)
nodes=[x for x in tree.body if (isinstance(x,ast.FunctionDef) and x.name=='calculate_watch_earning') or (isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id in ('DAILY_WATCH_CAPS','WATCH_REWARD_PER_SETTLEMENT') for t in x.targets))]
ns={};exec(compile(ast.Module(body=nodes,type_ignores=[]),'test','exec'),ns)
f=ns['calculate_watch_earning'];caps=ns['DAILY_WATCH_CAPS']
assert caps['diamond']==200 and caps['gold']==100 and caps['honor']==500 and caps['experience']==15
assert f({'memberLevel':'diamond','todayEarnings':199.5},1)[0]==.5
assert f({'memberLevel':'diamond','todayEarnings':200},1)[0]==0
assert f({'memberLevel':'honor'},5)[0]==5
if s!=n:
    shutil.copy2(p,str(p)+'.before-diamond-cap-'+str(int(time.time())))
    p.write_text(n,encoding='utf-8')
print('CAP_TESTS_OK')
