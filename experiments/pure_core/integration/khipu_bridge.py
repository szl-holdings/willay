import sys,pathlib,json,hashlib,dataclasses
import argparse
ap=argparse.ArgumentParser(description='Review-only Khipu finite chain projection')
ap.add_argument('--output-dir',type=pathlib.Path,required=True)
ap.add_argument('--khipu-module',type=pathlib.Path,required=True)
args=ap.parse_args()
d=args.output_dir.resolve();k=args.khipu_module.resolve()
def sha(x):return hashlib.sha256(x).hexdigest()
def require(o,m):
 if not o:raise ValueError(m)
require(sha(k.read_bytes())=='b7b5bba45844ccb243502c241680901e756d54214d3ca00a45f722b353afa58c','khipu source')
import importlib.util
spec=importlib.util.spec_from_file_location('khipu_chain_exact',k)
if spec is None or spec.loader is None:raise ValueError('Khipu source loader')
module=importlib.util.module_from_spec(spec)
sys.modules[spec.name]=module
spec.loader.exec_module(module)
UnifiedReceiptChain,ZERO=module.UnifiedReceiptChain,module.ZERO
m=json.loads((d/'review_result.json').read_text());a=json.loads((d/'code_projection.json').read_text())
require(m['result']['status']=='REVIEW_ONLY' and m['result']['authority']=='NONE' and m['result']['physical_verified'] is False,'materials gate')
require(a['actual_static_adapter']['status']=='STATIC_CHECKED_UNQUALIFIED' and a['authority']=='NONE','code gate')
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def verify_consumption(case,projection):
 w=case['willay_receipt'];edge=projection['consumed_artifact'];r=projection['static_result']
 expected={'edge_type':'CONSUMED_ARTIFACT','artifact_type':'WILLAY_PURE_CORE_FIXTURE_RECEIPT','artifact_sha256':w['receipt_sha256'],'fixture_sha256':sha(canonical(case)),'index_witness_sha256':sha(canonical(case['index_witness']))}
 require(projection.get('schema')=='szl.willay.code-consumption/v1' and projection.get('authority')=='NONE','projection schema')
 require(w['receipt_sha256']==sha(canonical({k:v for k,v in w.items() if k!='receipt_sha256'})),'receipt bytes')
 require(edge==expected,'CROSS_WIRED_CONSUMED_ARTIFACT')
 require(projection.get('projection_sha256')==sha(canonical({k:v for k,v in projection.items() if k!='projection_sha256'})),'projection bytes')
 require(case['status']=='REVIEW_ONLY' and case['authority']=='NONE' and case['physical_verified'] is False,'fixture status')
 require(w['value']['labels']==['Synthetic'] and w['proof_verified'] is False and w['measurement_verified'] is False and w['production_authority']=='NONE','receipt scope')
 require(w['value']['data']==[case['index_witness']['inclusive_count'],1],'grid witness')
 require(r['status']=='STATIC_CHECKED_UNQUALIFIED' and r['proof_verified'] is False and r['measurement_verified'] is False and r['production_authority'] is False and r['execution_authority']=='NONE','static scope')
 require(r['declaration_sha256']==sha(b'source grid is Synthetic\nshow grid\n') and r['outputs']==[{'id':'grid','source_labels':['Synthetic'],'contains_unavailable':False}],'static binding')
 return edge
primary=verify_consumption(m['result'],a['primary_projection'])
alternate=verify_consumption(m['alternate_fixture'],a['alternate_projection'])
for case,proj in ((m['result'],a['alternate_projection']),(m['alternate_fixture'],a['primary_projection'])):
 try:verify_consumption(case,proj)
 except ValueError as e:require(str(e)=='CROSS_WIRED_CONSUMED_ARTIFACT','unexpected control')
 else:raise ValueError('SWAP_ACCEPTED')
require(m['proposal_origin']=='SYNTHETIC_FIXTURE_NOT_CHASKA_INFERENCE' and a['chaska_inference']=='NOT_RUN','proposal boundary')
chain=UnifiedReceiptChain()
events=[
 ('coffee_model_certificate',{'source_revision':m['source_commit'],'certificate_sha256':m['result']['coffee_receipt_sha256'],'evidence_type':'Synthetic','proof_verified':False,'physical_verified':False}),
 ('willay_evaluation',{'source_revision':'c616a86c4b01b45745ba0bde6f189312c695e69c','candidate_source_role':'base_of_review_only_successor','receipt_sha256':m['result']['willay_receipt']['receipt_sha256'],'labels':['Synthetic'],'proof_verified':False}),
 ('a11oy_static_projection',{'source_revision':'be2a44f8e7ab10862f3a08e6a17d1198ef52d645','projection_sha256':a['primary_projection']['projection_sha256'],'consumed_artifact':primary,'status':'STATIC_CHECKED_UNQUALIFIED','model_inference':'NOT_RUN','chaska_source_revision':'86f8ef2062f6eb07fd05d51f8783c2df6e29c26f'}),
]
for key,payload in events:
 chain.emit('synthetic-materials-review',key,{**payload,'authority':'NONE'})
h=chain.head
require(chain.verify(expected_head=h,expected_depth=3)==(True,3,-1),'bound chain')
require(not chain.verify(expected_head=ZERO,expected_depth=3)[0],'wrong head')
require(not chain.verify(expected_head=h,expected_depth=2)[0],'wrong depth')
require(all(r.payload['authority']=='NONE' for r in chain.receipts),'authority')
require(chain.receipts[1].prev==chain.receipts[0].digest and chain.receipts[2].prev==chain.receipts[1].digest,'links')
rows=[dataclasses.asdict(r) for r in chain.receipts]
out={'schema':'szl.willay.quartet.materials.review/v1','chain':rows,'head':h,'depth':3,'controls':['bound head and depth','wrong head rejected','wrong depth rejected','links','authority NONE','both valid fixtures bind','both cross-fixture swaps rejected'],'status':'REVIEW_ONLY','production_authority':'NONE','signature':'NOT_EMITTED','chaska_inference':'NOT_RUN','source_scope':'synthetic sampled model; not physical validation, live A11oy execution, distributed exactly once, or signed producer identity'}
p=d/'khipu_review.json';p.write_text(json.dumps(out,sort_keys=True,separators=(',',':')))
print(json.dumps({'head':h,'depth':3,'controls':out['controls'],'receipt_sha256':sha(p.read_bytes()),'authority':'NONE','signature':'NOT_EMITTED'},sort_keys=True))
