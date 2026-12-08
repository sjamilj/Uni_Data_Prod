"""Step 2: apply programme mapping + scholarships -> Victoria_University_of_Wellington_final.csv
Usage: python3 step2_programme_and_scholarship.py VUW_courses_with_fees.csv Victoria_University_of_Wellington_updated.csv VUW_programme_mapped.csv VUW_programme_new_needed.csv Victoria_University_of_Wellington_final.csv
The first file is the same input used in step 1 (needed to know the study level and qualification of each row).
"""
import csv,json,sys,collections
csv.field_size_limit(10**8)
SRC,UPD,MAPPED,NEW,OUT=sys.argv[1:6]
mp={}
for f in (MAPPED,NEW):
    for x in csv.DictReader(open(f,encoding='utf-8-sig',newline='')): mp[x['subject']]=list(x.values())[2]
r=list(csv.reader(open(UPD,encoding='utf-8-sig',newline='')));h=r[0];I={k:h.index(k) for k in h}
src=[x for x in csv.DictReader(open(SRC,encoding='utf-8-sig',newline='')) if x['qualificationName']]
assert len(src)==len(r)-1,'row count mismatch'
UG=("VUW Undergraduate International Scholarship","15000",[
 "Value: NZ$15,000 towards tuition fees, for the first year of study only.",
 "For new international students with an offer of place for a Bachelor's degree at Victoria University of Wellington, studying full-time on campus.",
 "Open to students who are paying full international fees.",
 "Not available to returning students, Study Abroad or Exchange students, or students with credit transfer from a previous qualification.",
 "Closing date: same as the programme application closing date."])
PG=("VUW Postgraduate International Scholarship","10000",[
 "Value: NZ$10,000 towards tuition fees, for one year of study only (first enrolment in the programme).",
 "For new international students with an offer of place for a Master's degree (120, 180 or 240 points) or a Postgraduate Diploma (120 points), studying full-time on campus.",
 "Open to students who are paying full international fees.",
 "No scholarship application is needed: eligible students are considered automatically when they apply for the course.",
 "Closing date: same as the programme application closing date."])
HON=("Wellington Graduate Award","5000",[
 "Value: up to NZ$5,000 as a contribution to tuition fees, paid directly towards tuition fees. International students pay the difference between the full international fee and the domestic tuition fee.",
 "For international and domestic students starting an Honours degree or Part 1 of a Master's degree.",
 "Tenure: one year. Closing date: 1 November.",
 "Can be held with other scholarships, subject to approval of the Victoria University Scholarship Committee."])
miss=set();c=collections.Counter()
for x,s in zip(r[1:],src):
    if x[I['programmeName']] in mp: x[I['programmeName']]=mp[x[I['programmeName']]]
    else: miss.add(x[I['programmeName']])
    q,lvl=s['qualificationName'],s['studyLevel']
    sc=UG if lvl=='Undergraduate' and q.startswith('Bachelor') else PG if lvl=='Postgraduate' and 'Master' in q else HON if lvl=='Postgraduate' and q.startswith('Bachelor') else None
    if sc:
        x[I['scholarshipName']],x[I['scholarshipAmount']],x[I['scholarshipType']]=sc[0],sc[1],'AMOUNT'
        x[I['scholarshipMetaData']]=json.dumps([{"subtitle":"Scholarships","description":sc[2]}],ensure_ascii=False)
    c[sc[0] if sc else 'none']+=1
with open(OUT,'w',encoding='utf-8-sig',newline='') as f: csv.writer(f,lineterminator='\r\n').writerows(r)
print('rows',len(r)-1,'subjects without mapping',miss,dict(c))
