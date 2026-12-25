"""Build the Power BI project from the scored customer snapshot."""
import base64
import csv
import json
import hashlib
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
BI = ROOT / "powerbi"
SM = BI / "Retention.SemanticModel"
REPORT = BI / "Retention.Report"
source = ROOT / "results/customers.csv"
rows = list(csv.DictReader(source.open(encoding="utf8")))
stats = json.loads((ROOT / "results/metrics.json").read_text())
dump = lambda obj: json.dumps(obj, ensure_ascii=False, separators=(",", ":"))


def save(path, data):
    schemas = {".pbip": "pbip/pbipProperties", ".pbir": "item/report/definitionProperties",
               ".pbism": "item/semanticModel/definitionProperties"}
    if path.suffix in schemas:
        schema = "https://developer.microsoft.com/json-schemas/fabric/" + schemas[path.suffix]
        data = {"$schema": schema + "/1.0.0/schema.json", **data}
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False)+"\n", encoding="utf8")


def ident(s):
    return hashlib.sha256(s.encode()).hexdigest()[:20]


def table(name, queue=False):
    # No local file path or credentials. Regenerate this compressed snapshot after scoring.
    content = base64.b64encode(zlib.compress(source.read_bytes().replace(b"\r\n", b"\n"), 9)[2:-4]).decode()
    chunks = [content[i:i+24000] for i in range(0,len(content),24000)]
    query = [
        'let',
        '  Encoded = Text.Combine({'+','.join(map(dump,chunks))+'}),',
        '  Raw = Binary.Decompress(Binary.FromText(Encoded, BinaryEncoding.Base64), Compression.Deflate),',
        '  Header = Table.PromoteHeaders(Csv.Document(Raw,[Delimiter=",",Encoding=65001,QuoteStyle=QuoteStyle.Csv])),',
        '  Typed = Table.TransformColumnTypes(Header,{{"Score", type number},{"Cutoff", type number},{"MonthlyCharge", type number},{"Months", Int64.Type},{"Fold", Int64.Type},{"Left", Int64.Type},{"Hit", Int64.Type},{"Flag", Int64.Type}}, "en-US")',
        'in', '  Table.AddColumn(Typed, "BandOrder", each if [MonthlyCharge] <= 35 then 1 else if [MonthlyCharge] <= 70 then 2 else if [MonthlyCharge] <= 100 then 3 else 4, Int64.Type)']
    query[-1]=query[-1].replace("Typed,", 'Table.ReplaceValue(Typed,"No","No internet",Replacer.ReplaceValue,{"Internet"}),')
    names = list(rows[0])+["BandOrder"]
    if queue:
        names = ["Customer","Score","Contract","Internet","Months","MonthlyCharge","Support","Left"]
        query = ['let','  Selected = Table.SelectRows(Customers, each [Flag] = 1),',
                 '  Queue = Table.SelectColumns(Selected,{'+','.join(map(dump,names))+'})','in','  Queue']
    if name=='Calls':
        query[1]='  Selected = Table.FirstN(Customers, 500),'
    cols=[]
    for key in names:
        dtype = "int64" if key in ("BandOrder","Months","Flag","Hit","Left","Fold") else (
            "double" if key in ("MonthlyCharge","Score","Cutoff") else "string")
        display={"Months":"Tenure (months)","MonthlyCharge":"Monthly charge"}.get(key,key) if name=="Calls" else key
        col = dict(name=display,sourceColumn=key,dataType=dtype,summarizeBy="none")
        if dtype=="double":
            col["formatString"]="0.00" if key=="MonthlyCharge" else "0.0%"
        if key=="Price": col["sortByColumn"]="BandOrder"
        if key=="BandOrder": col["isHidden"]=True
        cols.append(col)
    return dict(name=name, columns=cols, partitions=[dict(name=name,mode="import",
                source=dict(type="m",expression=query))])


measures = {
    "Accounts": ("COUNTROWS(Customers)", "#,0"),
    "Lost": ("SUM(Customers[Left])", "#,0"),
    "Churn rate": ("DIVIDE([Lost],[Accounts])", "0.0%"),
    "Flagged for review": ("SUM(Customers[Flag])", "#,0"),
    "Recall": ("DIVIDE(SUM(Customers[Hit]),[Lost])","0.0%"),
    "Precision": ("DIVIDE(SUM(Customers[Hit]),[Flagged for review])","0.0%")}
measures.update({
    "Stayed on service": ("[Flagged for review]-SUM(Customers[Hit])","#,0"),
    "Flagged who left": ("SUM(Customers[Hit])","#,0"),
    "Departures missed": ("[Lost]-SUM(Customers[Hit])","#,0")})
calls=table("Calls",True)
call_metrics={"On the list":("COUNTROWS(Calls)","#,0"),"Left":("SUM(Calls[Left])","#,0"),
              "Stayed":("COUNTROWS(Calls)-SUM(Calls[Left])","#,0"),
              "Share who left":("DIVIDE(SUM(Calls[Left]),COUNTROWS(Calls))","0.0%"),
              "Avg. tenure (months)":("AVERAGE(Calls[Tenure (months)])","0.0"),
              "Avg. monthly charge":("AVERAGE(Calls[Monthly charge])","0.00")}
call_metrics["Departures"]=call_metrics.pop("Left")
calls["measures"]=[dict(name=k,expression=v[0],formatString=v[1]) for k,v in call_metrics.items()]
data = table("Customers")
data["measures"]=[dict(name=k,expression=v[0],formatString=v[1]) for k,v in measures.items()]
# Disconnected comparison so the three strategies always use the same capacity.
work={r["policy"]:r for r in csv.DictReader((ROOT/"results/workload.csv").open(encoding="utf8"))}
strategies=[("Top 500 scores","Highest model scores"),("Newest monthly fibre","Newest monthly fibre customers"),("Newest monthly","Newest monthly customers")]
records=[]
for key,label in strategies:
    assert int(work[key]["reviewed"])==500
    records.append("{"+dump(label)+","+work[key]["left"]+"}")
benchmark=dict(name="Benchmark",columns=[
    dict(name="Strategy",sourceColumn="Strategy",dataType="string",summarizeBy="none"),
    dict(name="CountLeft",sourceColumn="CountLeft",dataType="int64",summarizeBy="none")],
    measures=[dict(name="Departures in 500",expression="SUM(Benchmark[CountLeft])",formatString="#,0")],
    partitions=[dict(name="Benchmark",mode="import",source=dict(type="m",expression=[
        "#table(type table [Strategy=text, CountLeft=Int64.Type], {"+",".join(records)+"})"]))])
save(SM/"model.bim", dict(compatibilityLevel=1567,model=dict(culture="en-US",
    defaultPowerBIDataSourceVersion="powerBI_V3",sourceQueryCulture="en-US",
    tables=[data,table("Queue", True),calls,benchmark])))
save(SM/"definition.pbism", {"version":"1.0","settings":{}})
save(REPORT/"definition.pbir", {"version":"1.0","datasetReference":{
    "byPath":{"path":"../Retention.SemanticModel"}}})
save(BI/"Retention.pbip", {"version":"1.0","artifacts":[{"report":{"path":"Retention.Report"}}],
                           "settings":{"enableAutoRecovery":True}})

# Enhanced Power BI report definitions
save(REPORT/"definition.pbir", {"version":"4.0","datasetReference":{"byPath":{"path":"../Retention.SemanticModel"}}})
directory = REPORT/"definition"
def define(path, kind, schema_version, **obj):
    url="https://developer.microsoft.com/json-schemas/fabric/item/report/definition/"
    save(directory/path,{"$schema":url+kind+"/"+schema_version+"/schema.json",**obj})

define("version.json","versionMetadata","1.0.0",**{"version":"2.0.0"})
define("report.json","report","3.0.0",
    themeCollection={"baseTheme":{"name":"CY25SU11","type":"SharedResources",
        "reportVersionAtImport":{"visual":"2.4.0","report":"3.0.0","page":"2.3.0"}}},
    resourcePackages=[dict(name="SharedResources",type="SharedResources",items=[
        dict(name="CY25SU11",path="BaseThemes/CY25SU11.json",type="BaseTheme")])])
generated=set()
pages=[]
def page(title):
    key=ident(title)
    pages.append(key)
    define("pages/"+key+"/page.json","page","2.1.0",name=key,displayName=title,
           displayOption="FitToPage",width=1280,height=720)

def visual(x,y,w,h,spec):
    key=ident(pages[-1]+str((x,y)))
    generated.add(key)
    if "query" in spec:
        roles=spec["query"]["queryState"]
        labels=[p["nativeQueryRef"] for role in roles.values() for p in role["projections"]]
        alt={"slicer":"Filter this page by ","card":"Current selection, ","tableEx":"Table showing ",
             "clusteredBarChart":"Bar chart comparing "}[spec["visualType"]]+", ".join(labels)
        if "Strategy" in labels:
            alt="Departures in each list of 500. "+". ".join(label+" "+work[k]["left"] for k,label in strategies)
        spec["visualContainerObjects"]={"general":[{"properties":{"altText":literal(dump(alt).replace('"',"'"))}}],
            "title":[{"properties":{"show":literal("false")}}]}
    z=int(y*1300+x)
    define("pages/"+pages[-1]+"/visuals/"+key+"/visual.json","visualContainer","2.4.0",
        name=key,position=dict(x=x,y=y,width=w,height=h,z=z,tabOrder=z),visual=spec)

ink="#142F49"
teal="#007367"
grey="#486177"
def note(x,y,w,h,text,size=16,color=ink,bold=False):
    style={"fontSize":str(size)+"pt","color":color,"fontWeight":"bold" if bold else "normal"}
    visual(x,y,w,h,dict(visualType="textbox",objects={"general":[{"properties":{
        "paragraphs":[{"textRuns":[dict(value=text,textStyle=style)]}]}}]}))

def tableview(x,y,w,h,entity,keys,sort,asc=False):
    def field(key):
        return {"Measure" if key in measures else "Column":{
            "Expression":{"SourceRef":{"Entity":entity}},"Property":key}}
    fields=[dict(field=field(k),queryRef=entity+"."+k,nativeQueryRef=k) for k in keys]
    visual(x,y,w,h,dict(visualType="tableEx",query={
        "queryState":{"Values":{"projections":fields}},
        "sortDefinition":{"sort":[dict(field=field(sort),direction="Ascending" if asc else "Descending")]}}))

def title(n,heading,caption):
    note(32,12,1210,38,"RETENTION    /    "+n,13,teal,True)
    note(32,51,1210,64,heading,28,ink,True)
    note(32,116,1210,50,caption,16,grey)

def literal(value):
    return {"expr":{"Literal":{"Value":value}}}

def plot(rect,kind,entity,roles,sort=None):
    def field(k):
        return {"Measure" if k=="Departures in 500" or k in (call_metrics if entity=="Calls" else measures) else "Column":
                {"Expression":{"SourceRef":{"Entity":entity}},"Property":k}}
    state={r:{"projections":[dict(field=field(k),queryRef=entity+"."+k,nativeQueryRef=k)]} for r,k in roles.items()}
    spec=dict(visualType=kind,query={"queryState":state})
    if sort:
        spec["query"]["sortDefinition"]={"sort":[dict(field=field(sort),direction="Descending" if entity=="Benchmark" else "Ascending")]}
        spec["objects"]={"labels":[{"properties":{"show":literal("true"),"labelDisplayUnits":literal("0D")}}],
            "dataPoint":[{"properties":{"defaultColor":{"solid":{"color":literal("'#007367'")}}}}],
            "categoryAxis":[{"properties":{"maxMarginFactor":literal("45D"),"showAxisTitle":literal("false")}}],
            "valueAxis":[{"properties":{"showAxisTitle":literal("false")}}]}
    if entity=="Benchmark":
        spec["objects"]["labels"][0]["properties"]["fontSize"]=literal("13D")
        spec["objects"]["categoryAxis"][0]["properties"]["fontSize"]=literal("12D")
    if kind=="card":
        spec["objects"]={"labels":[{"properties":{"labelDisplayUnits":literal("0D"),"fontSize":literal("27D"),
            "color":{"solid":{"color":literal("'#007367'")}}}}]}
    visual(*rect,spec)

def summary(entity,dimension,keys):
    plot((32,166,225,139),"slicer",entity,{"Values":dimension})
    for i,k in enumerate(keys):
        plot((264+i*246,166,244,139),"card",entity,{"Values":k})

def bars(rect,dimension,metric):
    plot(rect,"clusteredBarChart","Customers",{"Category":dimension,"Y":metric},dimension)

page("500 calls")
title("01    /    CALL PLANNING","Who would you call first?","Choose an internet service to see who’s in the top 500. The comparison below uses all 500 places.")
summary("Calls","Internet",["On the list","Departures","Stayed","Share who left"])
note(32,316,1216,50,"How many of the 500 had left?    /    All services",20,ink,True)
plot((32,370,1216,188),"clusteredBarChart","Benchmark",{"Category":"Strategy","Y":"Departures in 500"},"Departures in 500")
difference=int(work["Top 500 scores"]["left"])-int(work["Newest monthly fibre"]["left"])
changed=int(list(csv.DictReader((ROOT/"results/overlap.csv").open(encoding="utf8")))[1]["accounts"])
note(32,567,1216,57,f"Switching from the fibre rule would change {changed} calls and find {difference} more departures.",18,teal,True)
note(32,627,1216,80,"I chose the fibre rule after seeing the scores. I’d test both lists on a later group. The difference doesn’t tell us how many customers would stay after a call.",15,grey)
page("First 500")
title("02    /    ACCOUNT REVIEW","Which accounts made the list?","Filter by support or internet service. The original 500 stay fixed. Higher scores indicate a greater risk of leaving.")
plot((32,166,188,139),"slicer","Calls",{"Values":"Support"})
plot((222,166,216,139),"slicer","Calls",{"Values":"Internet"})
for j,key in enumerate(["On the list","Avg. tenure (months)","Avg. monthly charge","Share who left"]):
    plot((440+202*j,166,200,139),"card","Calls",{"Values":key})
note(32,310,1190,43,"Accounts ranked by score    /    Historical sample",17,teal,True)
tableview(32,360,1216,319,"Calls",["Customer","Score","Contract","Internet","Tenure (months)","Monthly charge","Support"],"Score")
page("Broader review")
title("03    /    BROADER REVIEW","What did the wider review catch?","Choose a contract to compare workload and coverage. Each model used its own cutoff to target 80% recall.")
summary("Customers","Contract",["Flagged for review","Flagged who left","Departures missed","Recall"])
note(32,317,590,47,"Accounts flagged by tenure",18,teal,True)
note(646,317,600,47,"Coverage by contract",18,teal,True)
bars((32,370,592,306),"Tenure","Flagged for review")
tableview(646,370,600,200,"Customers",["Contract","Flagged who left","Lost","Recall"],"Contract",True)
note(646,575,600,115,"Across all contracts, the review caught 87.6% of monthly departures, 17.5% on one-year plans and none of the 48 on two-year plans.",15,grey)
page("Customer groups")
title("04    /    CUSTOMER GROUPS","Where was churn highest?","Overall, 47.4% left in the first-year group compared with 6.6% after five years. Select a bar to explore.")
for j,(field,label) in enumerate([("Contract","Contract"),("Tenure","Tenure in months"),("Price","Monthly charge"),("Internet","Internet service")]):
    x,y=32+j%2*610,168+j//2*266
    note(x,y,590,42,label,17,teal,True)
    bars((x,y+44,332,207),field,"Churn rate")
    tableview(x+335,y+44,263,207,"Customers",[field,"Accounts","Lost"],field,True)
define("pages/pages.json","pagesMetadata","1.0.0",pageOrder=pages,activePageName=pages[0])


# If a drawing changes position its generated ID changes. Do not silently mix versions.
for file in (directory/"pages").glob("*/visuals/*/visual.json"):
    if file.parent.name not in generated:
        raise RuntimeError(f"Unexpected visual {file}. Back up manual edits and rebuild in a clean folder.")
