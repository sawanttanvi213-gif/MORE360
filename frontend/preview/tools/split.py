import json,re,os,glob
d=json.load(open("/tmp/pv/rec.json"));B=d["bodies"];cat={}
def c(k):
    if k.startswith("opt|"):return "optimizer"
    if k.startswith(("sim|","ask|")):return "answers"
    if k in("_pairs",):return "pairs"
    p=k.split("?")[0]
    if k.startswith("/overview"):return "overview"
    if k.startswith("/reports/"):return "reports"
    if k.startswith("/records/"):return "records"
    if re.match(r"/projects/\d",p):return "projects"
    if p.startswith("/tasks"):return "tasks"
    if p.startswith("/resources"):return "capacity"
    return "core"
idx={}
for r,ix in d["index"].items():
    idx[r]={k:h for k,h in ix.items() if B[h][0]!=404}
    for k,h in ix.items(): cat.setdefault(h,c(k))
O="/home/user/MORE360/frontend/preview/public/data"
os.makedirs(O,exist_ok=True)
files={}
for h,g in cat.items():
    if B[h][0]!=404: files.setdefault(g,{})[h]=B[h]
W=lambda n,o:open(f"{O}/{n}.json","w").write(json.dumps(o,ensure_ascii=False,separators=(",",":")))
for g,o in files.items(): W(g,o)
W("index",{"roles":idx,"files":{h:g for h,g in cat.items() if B[h][0]!=404}})
for f in glob.glob(O+"/*"): print(f.split("/")[-1],os.path.getsize(f)//1024,"KB")
