import sys,pathlib,json,hashlib
import argparse
ap=argparse.ArgumentParser(description='Review-only Code declaration projection')
ap.add_argument('--output-dir',type=pathlib.Path,required=True)
ap.add_argument('--a11oy-root',type=pathlib.Path,required=True)
args=ap.parse_args()
d=args.output_dir.resolve();a=args.a11oy_root.resolve()
if hashlib.sha256((a/'a11oy_willay_static_adapter.py').read_bytes()).hexdigest()!='3a6d4eb080d58af7356db4f18ffde5299a0173463686d830dc8305d607fcd74f':
 raise ValueError('A11oy adapter exact source identity')
sys.path.insert(0,str(a))
from a11oy_willay_static_adapter import check_declaration
base=json.loads((d/'review_result.json').read_text())
def check(ok,msg):
 if not ok:raise ValueError(msg)
check(base['result']['willay_receipt']['value']['labels']==['Synthetic'],'label provenance')
decl=b'source grid is Synthetic\nshow grid\n'
r=check_declaration(decl)
check(r['status']=='STATIC_CHECKED_UNQUALIFIED' and r['outputs'][0]['source_labels']==['Synthetic'],'actual static result')
check(r['proof_verified'] is False and r['production_authority'] is False and r['execution_authority']=='NONE','authority')
check(r['declaration_sha256']==hashlib.sha256(decl).hexdigest(),'declaration binding')
prop=check_declaration(b'source candidate is Reported\nsource grid is Synthetic\njoin result from candidate and grid\nshow result\n')
check(prop['outputs'][0]['source_labels']==['Reported','Synthetic'] and not prop['proof_verified'],'proposal label distinct')
absent=check_declaration(b'source missing is Unavailable\nshow missing\n')
check(absent['outputs'][0]['contains_unavailable'] is True and absent['execution_authority']=='NONE','no missing promotion')
bad=check_declaration(b'source measured is Synthetic\nshow unknown\n')
check(bad['status']=='HOLD','unresolved output')
print(json.dumps({'schema':'szl.willay.code-review-projection/v1','actual_static_adapter':r,'synthetic_proposer_role_declaration':prop,'unavailable_declaration':absent,'invalid_declaration':bad,'controls':4,'authority':'NONE','chaska_inference':'NOT_RUN'},sort_keys=True,separators=(',',':')))
