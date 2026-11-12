from pathlib import Path
import ast,shutil,time,sys
p=Path(sys.argv[1]);s=p.read_text(encoding='utf-8-sig')
a=s.index('def credit_referral_reward(');b=s.index('\ndef reconcile_referral_rewards',a)
part=s[a:b]
if "reward = 500" not in part:
    part=part.replace("    inviter['balance']", "    reward = 500 if member.get('memberLevel') == 'honor' else REFERRAL_REWARD\n    inviter['balance']",1)
    part=part.replace('+ REFERRAL_REWARD', '+ reward').replace("member['referralRewardAmount'] = REFERRAL_REWARD", "member['referralRewardAmount'] = reward")
new=s[:a]+part+s[b:];ast.parse(new)
ns={'REFERRAL_REWARD':200,'time':time};exec(part,ns)
for level,amount in [('honor',500),('gold',200),('experience',200),('diamond',200)]:
    parent={'id':'p','balance':0};child={'id':'c','memberLevel':level,'inviterId':'p'};data={'users':[parent,child]}
    assert ns['credit_referral_reward'](data,child)
    assert parent['balance']==amount and child['referralRewardAmount']==amount
    assert not ns['credit_referral_reward'](data,child) and parent['balance']==amount
if new!=s:
    shutil.copy2(p,str(p)+'.before-referral-'+str(int(time.time())))
    p.write_text(new,encoding='utf-8')
print('REFERRAL_TESTS_OK')
