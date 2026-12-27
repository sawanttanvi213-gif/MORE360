import httpx,json,hashlib,sys,itertools
from concurrent.futures import ThreadPoolExecutor
B="http://localhost:8000/api"
ROLES=["executive","manager","coordinator","employee"]
def rec(role):
    c=httpx.Client(timeout=120,headers={"x-more360":"1"},limits=httpx.Limits(max_connections=6))
    assert c.post(B+"/auth/login",json={"email":role+"@demo.more360","password":"demo-more360"}).status_code==200
    out={}
    def get(p):
        if p in out:return out[p]
        r=c.get(B+p)
        try: body=r.json()
        except Exception: body=None
        out[p]=(r.status_code,body); return out[p]
    def many(ps):
        with ThreadPoolExecutor(5) as ex: return list(ex.map(get,ps))
    me=get("/auth/me")[1]
    lk=[ "departments","projects","employees","skills","programs","objectives","strategic_objectives","partners","campaigns","participants","events","properties","property_opportunities","kpis","users","teams","program_teams","participants","research_opportunities"]
    metas=sorted(set(META))
    many(["/lookups/"+t for t in lk]+["/meta/"+k for k in metas]+[f"/records/{k}?limit=500" for k in metas])
    many(["/projects","/tasks?limit=1000","/my-workspace","/resources/people","/overview","/prioritization","/prioritization/recommendations","/finance","/finance/cost-effectiveness","/performance/kpis","/performance/departments","/performance/impact","/performance/cohorts","/performance/early-warnings","/scenarios","/scenarios/baseline","/departments","/assistant/info","/reports","/imports/types","/imports","/settings","/users","/automation","/notifications","/audit?limit=1000","/auth/options"]+[f"/prioritization/sensitivity?change={x}" for x in("0.2","0.5","1")]+[f"/views/{x}" for x in("tasks","projects","portfolio")])
    ok=lambda p:(out[p][1] or []) if out[p][0]==200 else []
    deps=[d["id"] for d in ok("/lookups/departments")]; pr=[p["id"] for p in ok("/projects")]; emp=[e["id"] for e in ok("/lookups/employees")]; plk=[p["id"] for p in ok("/lookups/projects")]
    many([f"/departments/{d['code'].lower()}" for d in ok("/departments")])
    many([f"/projects/{i}{s}" for i in pr for s in("","/team","/activity","/evaluations","/money")])
    many([f"/resources/capacity?weeks={w}"+(f"&department_id={d}" if d else "") for w in(6,10,13,20) for d in[None]+deps])
    many([f"/resources/suggestions?skill={httpx.QueryParams({'q':s['label']})['q'].replace(' ','+')}" for s in ok("/lookups/skills")])
    many([f"/finance?department_id={d}" for d in deps]+[f"/finance/cost-effectiveness?department_id={d}" for d in deps])
    many([f"/overview?department_id={d}" for d in deps]+[f"/overview?project_id={d}" for d in plk]+[f"/overview?owner_id={d}" for d in emp]+["/overview?status="+s for s in("Proposed","Under+Evaluation","Approved","Active","On+Hold","Completed","Cancelled","Archived")])
    if out["/reports"][0]==200:
        ks=[r["key"] for r in (out["/reports"][1].get("reports") or out["/reports"][1].get("items"))]
        many([f"/reports/{k}"+(f"?department_id={d}" if d else "") for k in ks for d in[None]+deps])
    # comments and task detail are only needed where they differ from the list
    tasks=ok("/tasks?limit=1000"); tasks=tasks["items"] if tasks else []
    many([f"/tasks/{t['id']}{s}" for t in tasks for s in("","/comments")])
    ranked=[p["project_id"] for p in (ok("/prioritization") or {"projects":[]})["projects"]]
    pairs=[]
    for i in range(0,len(ranked)): pass
    cmp={}
    def comp(ab):
        r=c.get(B+f"/prioritization/compare?ids={ab[0]}&ids={ab[1]}"); return ab,(r.json() if r.status_code==200 else None)
    if role=="executive":
        with ThreadPoolExecutor(5) as ex:
            for ab,j in ex.map(comp,itertools.combinations(ranked,2)):
                if j: cmp["-".join(map(str,sorted(ab)))]=j["pairs"][0]
    if ranked: out["_cmp1"]=(200,c.get(B+"/prioritization/compare?"+"&".join(f"ids={i}" for i in ranked[:2])).json())
    projs=[]
    for i in range(0,len(ranked),4):
        ch=ranked[i:i+4]+ranked[:1]; projs+= c.get(B+"/prioritization/compare?"+"&".join(f"ids={x}" for x in dict.fromkeys(ch))).json().get("projects",[])
    out["_cmpProjects"]=(200,list({p["project_id"]:p for p in projs}.values()))
    if cmp: out["_pairs"]=(200,cmp)
    post={}
    def ask(q):
        r=c.post(B+"/assistant/ask",json={"question":q}); post["ask|"+q.strip().lower()]=(r.status_code,r.json())
    for q in (out["/assistant/info"][1] or {}).get("examples",[]): ask(q)
    if out["/scenarios"][0]==200:
        for s in out["/scenarios"][1]:
            a=[{"kind":x["kind"],"params":x["params"]} for x in s["assumptions"]]
            r=c.post(B+"/scenarios/simulate",json={"name":"Preview","assumptions":a}); post["sim|"+json.dumps(a,sort_keys=True,separators=(",",":"),ensure_ascii=False)]=(r.status_code,r.json())
    if "optimizer.run" in me["permissions"] and out["/settings"][0]==200:
        a=out["/settings"][1]["analysis"]; base=dict(budget=a["forward_budget"],use_budget=True,keep_active=True,min_score=a["threshold_reassess"],capacity_percent=a["planning_percent"],horizon_weeks=a["horizon_weeks"],mandatory=[],excluded=[])
        vs=[base]+[base|dict(capacity_percent=k,keep_active=x,use_budget=y) for k in range(50,101,5) for x in(True,False) for y in(True,False)]+[base|dict(min_score=k) for k in range(0,101,5)]+[base|dict(horizon_weeks=k) for k in range(4,27)]+[base|dict(budget=b) for b in range(40000,200001,10000)]
        def opt(v):
            r=c.post(B+"/prioritization/optimize",json=v); return "opt|"+json.dumps({k:float(x) if isinstance(x,(int,float)) and not isinstance(x,bool) else x for k,x in v.items()},sort_keys=True),(r.status_code,r.json())
        with ThreadPoolExecutor(3) as ex: post.update(dict(ex.map(opt,vs)))
    return out,post
r=httpx.Client(headers={"x-more360":"1"}); r.post(B+"/auth/login",json={"email":"executive@demo.more360","password":"demo-more360"})
import re
META=sys.argv[1].split(",")
bodies={};index={};
def put(v):
    s=json.dumps(v[1],separators=(",",":"),ensure_ascii=False);h=hashlib.sha1((str(v[0])+s).encode()).hexdigest()[:12];bodies[h]=[v[0],v[1]];return h
with ThreadPoolExecutor(2) as ex:
    for role,(o,p) in zip(ROLES,ex.map(rec,ROLES)):
        index[role]={k:put(v) for k,v in {**o,**p}.items()}
        bad=[k for k,v in o.items() if v[0]>=500]; print(role,len(o),len(p),"5xx",bad[:5],"404",[k for k,v in o.items() if v[0]==404][:6],"403",len([1 for v in o.values() if v[0]==403]))
import collections
g=collections.Counter()
for h in bodies: pass
size=collections.Counter()
seen=set()
for r_,ix in index.items():
    for k,h in ix.items():
        if h in seen: continue
        seen.add(h); size[re.sub(r"\d+","N",k.split("?")[0].split("|")[0])]+=len(json.dumps(bodies[h]))
print(size.most_common(14)); json.dump({"index":index,"bodies":bodies},open("/tmp/pv/rec.json","w"),ensure_ascii=False,separators=(",",":"))
import os;print(os.path.getsize("/tmp/pv/rec.json")/1e6,"MB",len(bodies))
