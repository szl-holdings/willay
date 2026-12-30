"""Original finite reference oracle for the pure-core experiment.
CompCert's separation of formal semantics and executable observations motivates
this test structure. This is finite differential testing, not a formal proof.
No source, implementation, or theorem from CompCert or Lean is copied.
"""
import itertools, math, json, hashlib
from fractions import Fraction
from pure_core import Program, Value, unavailable

def require(ok,reason):
    if not ok: raise ValueError(reason)
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def sha(v):return hashlib.sha256(v).hexdigest()
def norm(n,d):
    if d==0: return None
    if d<0:n,d=-n,-d
    g=math.gcd(n,d)
    return [n//g,d//g]
def oracle(op,a,b):
    n,d=a; m,e=b
    if op=='+': return norm(n*e+m*d,d*e)
    if op=='-': return norm(n*e-m*d,d*e)
    if op=='*': return norm(n*m,d*e)
    if op=='/': return norm(n*e,d*m)
    x=n*e; y=m*d
    if op=='==':return x==y
    if op=='!=':return x!=y
    if op=='<':return x<y
    if op=='<=':return x<=y
    if op=='>':return x>y
    if op=='>=':return x>=y
    raise ValueError(op)
def wrap(q,label):return Value(Fraction(*q),frozenset({label}))
def verdict(value,labels,reason=None):
    return {'data':value,'labels':sorted(set(labels)|({'Unavailable'} if value is None else set())),'reason':reason}

def compare_finite():
    aggregate=hashlib.sha256();counts={};first=None
    def check(r,want,group):
        nonlocal first
        require(r['value']==want,(group,r['value'],want))
        require(r['execution_authority']=='NONE' and r['production_authority']=='NONE' and r['proof_verified'] is False and r['measurement_verified'] is False,'authority')
        body={k:v for k,v in r.items() if k!='receipt_sha256'}
        require(sha(canon(body))==r['receipt_sha256'],'receipt')
        require(0<=r['steps']<=r['fuel_limit']<=512,'fuel')
        aggregate.update(canon({'group':group,'receipt':r['receipt_sha256'],'expected':want})+b'\n')
        counts[group]=counts.get(group,0)+1
        if first is None:first=r
    Q=[(-3,2),(-1,1),(0,1),(1,3),(1,1),(5,2),(7,3)]
    L=['Reported','Measured','Synthetic']
    for op in ['+','-','*','/','==','!=','<','<=','>','>=']:
        p=Program('def main(x,y):\n return x '+op+' y')
        for a,b,l,k in itertools.product(Q,Q,L,L):
            val=oracle(op,a,b)
            check(p.run('main',(wrap(a,l),wrap(b,k))),verdict(val,{l,k},'DIVISION_BY_ZERO' if val is None else None),'binary')
    p=Program('def main(x,y,z):\n if x<y:\n  return (x+y)/z\n return (x-y)*z')
    for a,b,c in itertools.product(Q,repeat=3):
        for l,k,j in [('Reported','Measured','Synthetic'),('Synthetic','Reported','Reported'),('Measured','Measured','Synthetic')]:
            if oracle('<',a,b): res=oracle('/',oracle('+',a,b),c)
            else: res=oracle('*',oracle('-',a,b),c)
            check(p.run('main',(wrap(a,l),wrap(b,k),wrap(c,j))),verdict(res,{l,k,j},'DIVISION_BY_ZERO' if res is None else None),'branch')
    # Defined, unavailable and boolean cases are independently specified.
    for op in ['+','-','*','/','==','!=','<','<=','>','>=']:
        p=Program('def main(x,y):\n return x '+op+' y')
        for q,l,k in itertools.product(Q,L,L):
            check(p.run('main',(wrap(q,l),Value(True,frozenset({k})))),verdict(None,{l,k},'OPERAND_TYPE'),'wrong_type')
            check(p.run('main',(wrap(q,l),unavailable('missing',frozenset({k})))),verdict(None,{l,k},'INPUT_UNAVAILABLE'),'missing')
    # Comparator negative control: altered value (with recalculated digest) must disagree with oracle.
    wrong=dict(first); wrong['value']=dict(first['value']); wrong['value']['data']=[999,1]
    body={k:v for k,v in wrong.items() if k!='receipt_sha256'}; wrong['receipt_sha256']=sha(canon(body))
    rejected=False
    try:check(wrong,first['value'],'negative_should_not_pass')
    except ValueError:rejected=True
    require(rejected,'negative oracle control')
    return {'cases':sum(counts.values()),'counts':counts,'comparison_digest':aggregate.hexdigest(),'negative_control_rejected':rejected,'authority':'NONE'}
