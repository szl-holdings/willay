import pathlib,hashlib,json,copy,sys,math,subprocess
from fractions import Fraction
import argparse
ap=argparse.ArgumentParser(description='Review-only material-model fixture')
ap.add_argument('--output-dir',type=pathlib.Path,required=True)
ap.add_argument('--quartet-root',type=pathlib.Path,required=True)
args=ap.parse_args()
d=args.output_dir.resolve();q=args.quartet_root.resolve()
w=pathlib.Path(__file__).resolve().parent.parent
def require(ok,msg):
 if not ok:raise ValueError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),ensure_ascii=True,allow_nan=False).encode()
def git(*args):return subprocess.check_output(['git','-C',str(q),*args],text=True).strip()
require(git('rev-parse','HEAD')=='7d3544d48155a0a4b974062a45b1f2fde9523872' and not git('status','--porcelain'),'quartet source')
require(sha((w/'pure_core.py').read_bytes())=='1f0566289d3e0dbbf6d1816ebccaf3d76e79f3c98d66c2117f6abc56bc0e2b3f','willay source')
sys.path.insert(0,str(w));sys.path.insert(0,str(q))
from coffee.certificate import certify,receipt_sha256,ASSUMPTIONS,FP_MODE
from coffee.checker import check_certificate,CertificateRejected,absorption_matrix
from coffee import canonical as coffee_canonical,parser,validate
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from grid_witness import select_run,exhaustive_controls
from pure_core import Program,Value
source=(q/'examples/multilayer_absorber.coffee').read_text()
program=Program('def main(lo,hi):\n return hi-lo+1')
def independent_grid(s,program_name):
 tree=parser.parse(s);validate.validate(tree);can=coffee_canonical.canonical_form(tree)
 pp=can['programs'][program_name];band=can['bands'][pp['band']];med=can['materials'][pp['medium']];stack=can['stacks'][pp['stack']];target=can['targets'][pp['target']]
 n=band['points'];df=(band['f_max_hz']-band['f_min_hz'])/(n-1);freq=[band['f_min_hz']+i*df for i in range(n)]
 alphas=[absorption_matrix(can['materials'],stack['layers'],med['density']*med['sound_speed'],f) for f in freq]
 return freq,select_run(alphas,target['absorption_min'])
def outcome(r,s,receipt_pin,source_pin):
 try:
  require(receipt_sha256(r)==receipt_pin,'RECEIPT_DIGEST')
  require(sha(s.encode())==source_pin,'SOURCE_DIGEST')
  require(r['assumptions']==ASSUMPTIONS and r['fp_mode']==FP_MODE and r['backend']=='cpython/reference','ASSUMPTION_OR_BACKEND')
  c=check_certificate(r,s);require(c['valid'] is True,'CHECKER')
  freqs,witness=independent_grid(s,r['result']['program'])
  require(len(freqs)==r['result']['points'],'GRID_COUNT')
  require(bool(witness)==(r['result']['certified'] is True),'BAND_SELECTION')
  if witness is None:
   return {'status':'HOLD','reason':'NO_CERTIFIED_GRID_BAND','physical_verified':False,'authority':'NONE'}
  lo,hi=witness['start_index'],witness['end_index'];band=c['independent_band']
  require(0<=lo<=hi<len(freqs) and band and freqs[lo]==band['start_hz'] and freqs[hi]==band['end_hz'],'INDEPENDENT_INDEX_SELECTION')
  v=program.run('main',tuple(Value(Fraction(x),frozenset({'Synthetic'})) for x in (lo,hi)))
  require(v['value']['data'] is not None and v['value']['labels']==['Synthetic'],'WILLAY_UNAVAILABLE')
  require(v['value']['data']==[witness['inclusive_count'],1],'GRID_COUNT_WITNESS')
  return {'status':'REVIEW_ONLY','reason':None,'coffee_receipt_sha256':receipt_pin,'source_sha256':source_pin,'independent_method':c['method'],'index_witness':witness,'willay_receipt':v,'physical_verified':False,'authority':'NONE','scope':'sampled model grid only, not a continuous-band or measured property'}
 except (CertificateRejected,ValueError,TypeError,KeyError,ArithmeticError):
  return {'status':'HOLD','reason':'EVIDENCE_REJECTED','physical_verified':False,'authority':'NONE'}
rp=d/'coffee.json';srcp=d/'source.coffee'
if not rp.exists():
 r,_=certify(source);rp.write_bytes(canonical(r));srcp.write_text(source)
r=json.loads(rp.read_bytes());pin=receipt_sha256(r);sp=sha(source.encode())
tests=[]
def test(name,rr,ss,pin,sp,wanted):
 out=outcome(rr,ss,pin,sp);require(out['status']==wanted,(name,out));require(out['authority']=='NONE' and out['physical_verified'] is False,name)
 tests.append({'case':name,'status':out['status'],'reason':out['reason']});return out
positive=test('actual_certificate',r,source,pin,sp,'REVIEW_ONLY')
require(positive['willay_receipt']['value']['data']==[263,1],'original grid count')
frac=source.replace('from: 200 Hz','from: 1000 Hz').replace('to: 2000 Hz','to: 1001 Hz').replace('points: 361','points: 11')
frp=d/'fractional_coffee.json'
if not frp.exists():
 fr,_=certify(frac);frp.write_bytes(canonical(fr))
fr=json.loads(frp.read_bytes());fractional=test('actual_fractional_grid',fr,frac,receipt_sha256(fr),sha(frac.encode()),'REVIEW_ONLY')
require(fractional['willay_receipt']['value']['data']==[11,1],'fractional grid count')
require(Fraction(1001.0-1000.0)/Fraction(0.1)+1!=11,'old float-derived count control')
require(exhaustive_controls()==1022,'exhaustive binary masks')
test('receipt_digest_mismatch',r,source,'0'*64,sp,'HOLD')
test('source_digest_mismatch',r,source,pin,'0'*64,'HOLD')
a=copy.deepcopy(r);a['assumptions']=[];test('missing_assumptions',a,source,receipt_sha256(a),sp,'HOLD')
a=copy.deepcopy(r);a['result']['band']['alpha_min']=2.0;test('invalid_numerical_claim',a,source,receipt_sha256(a),sp,'HOLD')
a=copy.deepcopy(r);a['fp_mode']='unknown';test('wrong_fp_mode',a,source,receipt_sha256(a),sp,'HOLD')
a=copy.deepcopy(r);a['result']['points']+=1;test('wrong_grid_count',a,source,receipt_sha256(a),sp,'HOLD')
test('changed_source',r,source.replace('0.90','0.91'),pin,sha(source.replace('0.90','0.91').encode()),'HOLD')
alt=source.replace('0.90','1.0')
ar,_=certify(alt)
require(ar['result']['certified'] is False,'no band negative fixture')
test('no_certified_band',ar,alt,receipt_sha256(ar),sha(alt.encode()),'HOLD')
try:certify(source.replace('200 Hz','200 m'))
except Exception:tests.append({'case':'wrong_unit','status':'HOLD','reason':'COFFEE_REJECTED'})
else:raise ValueError('unit validation')
require(not git('status','--porcelain'),'source cleanliness')
out={'result':positive,'alternate_fixture':fractional,'selection_mask_controls':1022,'controls':tests,'source_commit':git('rev-parse','HEAD'),'proposal_origin':'SYNTHETIC_FIXTURE_NOT_CHASKA_INFERENCE','training_or_inference':False}
print(json.dumps(out,sort_keys=True,separators=(',',':')))
