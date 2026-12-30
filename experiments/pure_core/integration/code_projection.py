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
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def digest(x):return hashlib.sha256(canonical(x)).hexdigest()
def project_case(case):
 w=case['willay_receipt']
 check(case['status']=='REVIEW_ONLY' and case['authority']=='NONE' and case['physical_verified'] is False,'material status')
 check(w['value']['labels']==['Synthetic'] and w['measurement_verified'] is False and w['proof_verified'] is False and w['production_authority']=='NONE','label and authority')
 check(w['receipt_sha256']==digest({k:v for k,v in w.items() if k!='receipt_sha256'}),'willay receipt bytes')
 check(w['value']['data']==[case['index_witness']['inclusive_count'],1],'grid witness')
 decl=b'source grid is Synthetic\nshow grid\n'
 r=check_declaration(decl)
 check(r['status']=='STATIC_CHECKED_UNQUALIFIED' and r['outputs'][0]['source_labels']==['Synthetic'],'actual static result')
 check(r['proof_verified'] is False and r['production_authority'] is False and r['execution_authority']=='NONE','authority')
 check(r['declaration_sha256']==hashlib.sha256(decl).hexdigest(),'declaration binding')
 edge={'edge_type':'CONSUMED_ARTIFACT','artifact_type':'WILLAY_PURE_CORE_FIXTURE_RECEIPT','artifact_sha256':w['receipt_sha256'],'fixture_sha256':digest(case),'index_witness_sha256':digest(case['index_witness'])}
 obj={'schema':'szl.willay.code-consumption/v1','consumed_artifact':edge,'static_result':r,'authority':'NONE'}
 return {**obj,'projection_sha256':digest(obj)}
primary=project_case(base['result']);alternate=project_case(base['alternate_fixture']);r=primary['static_result']
check(primary['consumed_artifact']['artifact_sha256']!=alternate['consumed_artifact']['artifact_sha256'],'distinct actual fixtures')
prop=check_declaration(b'source candidate is Reported\nsource grid is Synthetic\njoin result from candidate and grid\nshow result\n')
check(prop['outputs'][0]['source_labels']==['Reported','Synthetic'] and not prop['proof_verified'],'proposal label distinct')
absent=check_declaration(b'source missing is Unavailable\nshow missing\n')
check(absent['outputs'][0]['contains_unavailable'] is True and absent['execution_authority']=='NONE','no missing promotion')
bad=check_declaration(b'source measured is Synthetic\nshow unknown\n')
check(bad['status']=='HOLD','unresolved output')
print(json.dumps({'schema':'szl.willay.code-review-projection/v1','actual_static_adapter':r,'primary_projection':primary,'alternate_projection':alternate,'synthetic_proposer_role_declaration':prop,'unavailable_declaration':absent,'invalid_declaration':bad,'controls':5,'authority':'NONE','chaska_inference':'NOT_RUN'},sort_keys=True,separators=(',',':')))
