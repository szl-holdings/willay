import pathlib,hashlib,json,copy,sys,os
import argparse
parser=argparse.ArgumentParser(description='Review-only synthetic Willay invariant bridge')
parser.add_argument('--invariants-parent',type=pathlib.Path,required=True,help='Parent of verified source-only szl_invariants package')
args=parser.parse_args()
d=args.invariants_parent.resolve()
w=pathlib.Path(__file__).resolve().parent.parent
def sha(b):return hashlib.sha256(b).hexdigest()
def require(ok,why):
 if not ok:raise ValueError(why)
require(sha((w/'pure_core.py').read_bytes())=='1f0566289d3e0dbbf6d1816ebccaf3d76e79f3c98d66c2117f6abc56bc0e2b3f','willay source')
require(sha((d/'szl_invariants/__init__.py').read_bytes())=='0f7baf63a837a22d48a64001ebba89f8dfdb596437d3a73536564bd5c0645e4f','invariants source')
require(sha((pathlib.Path(__file__).resolve().parent/'WillayReview.lean').read_bytes())=='6ccc24691799dcc11bbd504409f3709dc7cfe5d92860e5196c3a6f08d68b3a7c','proof source')
sys.path.insert(0,str(d));sys.path.insert(0,str(w))
from pure_core import Program
from szl_invariants import run_invariants,recompute_row_hash
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
GENESIS='0'*64
def receipt_valid(r):
 body={k:v for k,v in r.items() if k!='receipt_sha256'}
 return (sha(canonical(body))==r.get('receipt_sha256') and r.get('execution_authority')=='NONE'
   and r.get('production_authority')=='NONE' and r.get('measurement_verified') is False
   and r.get('proof_verified') is False and r.get('status')=='REVIEW_ONLY')
def project(i,r,prev):
 require(receipt_valid(r),'invalid fixture receipt')
 ok=r['value']['data'] is not None
 row={'id':i,'endpoint':'willay-review-fixture:'+r['receipt_sha256'],'mode':'REVIEW_ONLY',
      'requestedProvider':None,'servedProvider':None,'model':None,'servedNode':None,
      'demo':True,'ok':ok,'latencyMs':None,'error':None if ok else r['value']['reason'],'prevHash':prev}
 row['rowHash']=recompute_row_hash(prev,row)
 return row
def build(rs):
 rows=[];prev=GENESIS
 for i,r in enumerate(rs):
  row=project(i,r,prev);rows.append(row);prev=row['rowHash']
 return rows
def summarize(rows,receipts,expected_head,edges):
 if not rows:return {'status':'HOLD','reason':'NO_DATA','invariants':{},'authority':'NONE'}
 report=run_invariants(rows)
 checks={i['id']:{'status':i['status'],'checked':i['checked'],'violations':i['violations']} for i in report['invariants']}
 chain=checks['receipt-chain-continuity']
 complete=(len(rows)==len(receipts) and all(type(r.get('id')) is int for r in rows)
   and [r['id'] for r in rows]==list(range(len(receipts))) and rows[0].get('prevHash')==GENESIS
   and rows[-1].get('rowHash')==expected_head)
 # Full expected source projection binds every supplied receipt; hashes alone are not proof.
 exact=complete and all(receipt_valid(r) for r in receipts)
 if exact:
  exact=rows==build(receipts)
 backward=all(type(a) is int and type(b) is int and 0<=b<a<len(rows) for a,b in edges)
 strict=chain['status']=='HOLDS' and len(rows)>0 and chain['checked']==len(rows) and chain['violations']==0 and bool(exact)
 failure=checks['ledger-failure-shape']['status'] in ('HOLDS','NO_DATA')
 ok=strict and failure and backward and checks['signed-columns-atomic']['status']=='HOLDS'
 return {'status':'REVIEW_ONLY' if ok else 'HOLD','invariants':checks,'anchor_bound':bool(exact),'strict_chain_gate':strict,'backward_edges':backward,'authority':'NONE'}
rs=[Program(s).run('main',()) for s in ('def main():\n return 1+2','def main():\n return 1/0','def main():\n return 7')]
rows=build(rs);head=rows[-1]['rowHash'];edges=[(1,0),(2,0),(2,1)]
cases=[]
def test(name,rows,rs,edges,wanted,head=head):
 o=summarize(rows,rs,head,edges)
 require(o['status']==wanted,(name,o))
 require(o['authority']=='NONE',name)
 cases.append({'case':name,'result':o})
test('positive',rows,rs,edges,'REVIEW_ONLY')
test('empty',[],rs,edges,'HOLD')
r=copy.deepcopy(rows);r[1].pop('rowHash');test('partial_hash',r,rs,edges,'HOLD')
test('truncated_prefix',rows[1:],rs,edges,'HOLD')
test('duplicate',rows+[rows[2]],rs,edges,'HOLD')
r=copy.deepcopy(rows);r[1]['servedProvider']='fixture';test('failed_serving_claim',r,rs,edges,'HOLD')
test('forward_edge',rows,rs,edges+[(0,2)],'HOLD')
test('missing_dependency',rows,rs,edges+[(3,0)],'HOLD')
test('wrong_head',rows,rs,edges,'HOLD','1'*64)
r=copy.deepcopy(rs);r[1]['value']['data']=[1,1];test('wrong_inner_receipt',rows,r,edges,'HOLD')
check=cases[0]['result']['invariants']
require(check['receipt-ed25519-verify']['status']=='UNAVAILABLE','unsigned remains unavailable')
require(check['flywheel-lineage']['status']=='UNAVAILABLE','no training lineage')
require(cases[2]['result']['invariants']['receipt-chain-continuity']['status']=='HOLDS','partial upstream observation not promoted')
print(json.dumps({'controls':len(cases),'cases':cases,'proof_scope':'Lean abstract completeness gate and rank-restricted append only, no Python refinement or authenticity','authority':'NONE'},sort_keys=True))
