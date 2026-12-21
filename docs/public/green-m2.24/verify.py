"""Offline arithmetic and ZIP checks for the published Green M2.24 data. Python 3.10+."""
from pathlib import Path
import hashlib,json,sys,zipfile,stat,io
from fractions import Fraction
if not __debug__:raise SystemExit("Use Python without optimization")
here=Path(__file__).resolve().parent
def sha(data):return hashlib.sha256(data).hexdigest()
def get(p):return json.loads((here/p).read_bytes())
pilot=get("pilot-20.json")["summary"]
assert pilot["assigned"]==28
D,T=[pilot["branches"][k] for k in ("D","T")]
for measure in ("meaning","conditional_parent"):
 pair=pilot["pairs"][measure]
 assert pair["complete"]==pair["both"]==13 and pair["discordant"]==0 and pair["incomplete"]==1
 assert all(b["grades"][measure]==dict(correct=13,incorrect=0,missing=1) for b in (D,T))
 assert [Fraction(v) for v in pair["missing_data_bounds_all"]]==[Fraction(-1,14),Fraction(1,14)]
def total(section,key):return sum(v[section][key]["observed_sum"] for v in (D,T))
assert total("metrics","reservations")==54
assert total("metrics","confirmed_sends")==53
assert total("metrics","total_tokens")==51148
assert total("observed_attempts","input_tokens")==38684
assert total("observed_attempts","output_tokens")==13363
assert total("observed_attempts","total_tokens")==52047
assert total("observed_attempts","total_tokens")-total("metrics","total_tokens")==899
def loss(p):return (365+135*p,367+60*p)
assert loss(Fraction(1,50))==(Fraction(3677,10),Fraction(1841,5))
assert loss(Fraction(2,51))==(Fraction(6295,17),Fraction(6279,17))
assert 425+5+3==433 and 365+64+3==432 and 1524+6==1530 and 6658+4+3==6665
record=get("local-checks.json")
for control in record["mac"]["controls"]:
 assert control["result"]==int(sum(control["lots"])>=1) and control["requested"]==1
assert record["mac"]["record_exit_codes"]==[0,0] and record["mac"]["same_reopened_exam"]
assert record["debian"]["stable_service_identity"] and record["debian"]["distinct_boot_ids"]
assert all((here/"history"/f"{i:02}.md").is_file() for i in range(1,25))
print("Checked the published aggregates and arithmetic. Private trials have not been replayed.")
if len(sys.argv)==2:
 root=Path(sys.argv[1])
 for item in get("components.json")["components"]:
  path=root/item["file"]
  assert sha(path.read_bytes())==item["sha256"],path
  with zipfile.ZipFile(path) as z:
   files={}
   for ent in z.infolist():
    folder,rel=ent.filename.split("/",1)
    assert folder==path.stem and rel not in files and stat.S_ISREG(ent.external_attr>>16)
    files[rel]=[sha(z.read(ent)),stat.S_IMODE(ent.external_attr>>16)]
   raw=json.dumps(files,sort_keys=True,separators=(',',':')).encode()+b'\n'
   assert len(files)==item['members'] and sha(raw)==item['file_map_sha256'],path
  print(path.name,len(files),"members verified")
elif len(sys.argv)>2:raise SystemExit("Use verify.py [folder-with-the-three-component-ZIPs]")
