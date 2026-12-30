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
require(m['proposal_origin']=='SYNTHETIC_FIXTURE_NOT_CHASKA_INFERENCE' and a['chaska_inference']=='NOT_RUN','proposal boundary')
chain=UnifiedReceiptChain()
events=[
 ('coffee_model_certificate',{'source_revision':m['source_commit'],'certificate_sha256':m['result']['coffee_receipt_sha256'],'evidence_type':'Synthetic','proof_verified':False,'physical_verified':False}),
 ('willay_evaluation',{'source_revision':'d89ba86f72247c4667c7f032e15eae9d626a160d','receipt_sha256':m['result']['willay_receipt']['receipt_sha256'],'labels':['Synthetic'],'proof_verified':False}),
 ('a11oy_static_projection',{'source_revision':'be2a44f8e7ab10862f3a08e6a17d1198ef52d645','projection_sha256':sha((d/'code_projection.json').read_bytes()),'status':'STATIC_CHECKED_UNQUALIFIED','model_inference':'NOT_RUN','chaska_source_revision':'86f8ef2062f6eb07fd05d51f8783c2df6e29c26f'}),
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
out={'schema':'szl.willay.quartet.materials.review/v1','chain':rows,'head':h,'depth':3,'controls':['bound head and depth','wrong head rejected','wrong depth rejected','links','authority NONE'],'status':'REVIEW_ONLY','production_authority':'NONE','signature':'NOT_EMITTED','chaska_inference':'NOT_RUN','source_scope':'synthetic sampled model; not physical validation, live A11oy execution, distributed exactly once, or signed producer identity'}
p=d/'khipu_review.json';p.write_text(json.dumps(out,sort_keys=True,separators=(',',':')))
print(json.dumps({'head':h,'depth':3,'controls':out['controls'],'receipt_sha256':sha(p.read_bytes()),'authority':'NONE','signature':'NOT_EMITTED'},sort_keys=True))
