"""Step 1: VUW_courses_with_fees.csv -> Victoria_University_of_Wellington_updated.csv (30 project columns).
Usage: python3 step1_build_prod.py VUW_courses_with_fees.csv Victoria_University_of_Wellington_updated.csv
Programme names here are only the cleaned subject name. Step 2 replaces them.
"""
import csv,re,json,sys,collections
csv.field_size_limit(10**8)
SRC,OUT=sys.argv[1],sys.argv[2]
R=list(csv.DictReader(open(SRC,encoding='utf-8-sig',newline='')))
ALI={'BE':'BEng','MFA(CP)':'MFA','MBmedSc':'MBiomedSci'}
def deg(a):
    a=re.sub(r'\(Hons\)$','',a.strip()); return ALI.get(a,a)
def slug(s): return re.sub(r'_+','_',re.sub(r'[^a-z0-9]+','_',s.lower())).strip('_')
def months(d):
    m=re.fullmatch(r'([\d.]+) years?',d.strip().lower())
    return int(round(float(m.group(1))*12)) if m else None
def num(x): return int(x) if float(x)==int(float(x)) else round(float(x),2)
def eng(t):
    o=dict(io='',is_='',to='',ts='',po='',ps='')
    if not t: return o
    m=re.search(r'IELTS \(Academic\)(?::? minimum overall score of| )\s*([\d.]+)',t)
    if m: o['io']=m.group(1)
    m=re.search(r'IELTS[^\n]*',t); line=m.group(0) if m else ''
    s=re.search(r'(?:sub-score|band) (?:below|less than) ([\d.]+)',line)
    if s: o['is_']=s.group(1)
    else:
        n=re.findall(r'with ([\d.]+) in',line)
        if n: o['is_']=min(n)
    m=re.search(r'TOEFL: minimum overall score of (\d+)(?: with a minimum of (\d+) in Writing)?',t)
    if m: o['to']=m.group(1); o['ts']=m.group(2) or ''
    m=re.search(r'PTE: minimum overall score of (\d+)(?: with no communicative skills score below (\d+))?',t)
    if m: o['po']=m.group(1); o['ps']=m.group(2) or ''
    return o
def segs(t): return [re.sub(r'\s*\n\s*',' ',s).strip() if len(s)<400 else s.strip() for s in re.split(r'\n\s*OR\s*\n',t) if s.strip()]
H="courseKey,uniName,programmeName,degreeName,courseName,minDegreeName,minGpa,higherDegreeName,higherGpa,AcademicRequirementsMetaData,intakeInfo,courseDuration,tuitionFee,currency,initialDeposit,applicationFee,feesMetaData,commission,applicationDeadline,ieltsMinOverall,ieltsMinSection,toeflMinOverall,toeflMinSection,pteMinOverall,pteMinSection,scholarshipName,scholarshipAmount,scholarshipType,scholarshipMetaData,courseUrlExternal".split(',')
rows=[];skipped=[]
for i,x in enumerate(R,2):
    if not x['qualificationName']: skipped.append((i,x['subject'])); continue   # broken source rows
    sub=re.sub(r'^Postgraduate\s+','',x['subject']).strip()
    d=deg(x['degreeAbbreviation'])
    cn=f"{x['qualificationName']} in {sub}"
    m=months(x['duration'])
    if m is None and not x['duration'] and x['points']=='360': m=36   # doctorates: 360 points = 3 years (rule, not on page)
    fee='';note=x['feeNote']
    if x['tuitionFeeNZD']:
        f=float(x['tuitionFeeNZD'])
        if note.startswith('full programme'): fee=num(f/(m/12)) if m else ''   # annual fee
        else: fee=num(f)
    ss=x['studentServicesFeePerYearNZD'];desc=[]
    if x['tuitionFeeNZD']:
        t=format(int(float(x['tuitionFeeNZD'])),',')
        desc.append(f"Estimated international tuition fee (2027): NZ${t} for the full programme" if note.startswith('full programme') else f"Estimated international tuition fee (2027): NZ${t} per year")
    if ss: desc.append("Student Services Fee: estimated NZ$%s per year"%format(int(float(ss)),','))
    fmeta=[{"subtitle":"Fees","description":desc}] if desc else []
    if fee!='': fmeta.append({"subtitle":"Initial Deposit","description":["Initial deposit: NZ$%s (the annual tuition fee, paid for the first year)"%format(fee,',')]})
    fm=json.dumps(fmeta,ensure_ascii=False) if fmeta else ''
    ac=x['entryAcademicBangladesh'];mind=ming=''
    g=re.search(r'Higher School Certificate \(HSC\) with a GPA of ([\d.]+) out of',ac)
    if g and x['studyLevel']=='Undergraduate': mind,ming='HSC',g.group(1)
    en=[l for l in segs(x['entryEnglishBangladesh']) if not l.lower().startswith('check our english requirements')]
    meta=[]
    if ac: meta.append({"subtitle":"Entry Requirements","description":segs(ac)})
    if en: meta.append({"subtitle":"English Requirement","description":en})
    am=json.dumps(meta,ensure_ascii=False) if meta else ''
    e=eng(x['entryEnglishBangladesh'])
    key=f"victoria_university_of_wellington__{slug(d)}__{slug(cn)}__standard"
    rows.append([key,'Victoria University of Wellington',sub,d,cn,mind,ming,'','',am,x['intakeInfo'],m if m else '',fee,'NZD',fee,'',fm,'','',e['io'],e['is_'],e['to'],e['ts'],e['po'],e['ps'],'','','','',x['qualificationUrl']])
dup=[k for k,v in collections.Counter(r[0] for r in rows).items() if v>1]
with open(OUT,'w',encoding='utf-8-sig',newline='') as f:
    w=csv.writer(f,lineterminator='\r\n');w.writerow(H);w.writerows(rows)
print('rows',len(rows),'skipped',skipped,'duplicate keys',dup)
