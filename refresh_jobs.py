"""Review only public, explicitly approved SmartRecruiters postings. No applicant data."""
import datetime as dt
import hashlib
import json
import re
from urllib.error import HTTPError
from urllib.request import urlopen
from pathlib import Path

# Never update a digest before reviewing the job text and Pathway's matching summary.
APPROVED = {
    'bosch-744000167114330': ('boschgroup', 'd27c75b5f6e71abc8b112cbafb310bc10142544ea86e24329a54e7e6f978fa48'),
    'phonepe-1000000000007750': ('PhonePeLimited', '312df5f395be6a754c923f03c0d8d81176e598efe50b976afa068efc40a47b04')
}
BASE = 'https://api.smartrecruiters.com/v1/companies/'
def fetch(path):
    with urlopen(BASE+path, timeout=15) as response:
        return json.load(response)

def digest(post):
    fields = {k: post[k] for k in ('id','company','name','location','releasedDate','postingUrl',
              'applyUrl','jobAd','typeOfEmployment','experienceLevel')}
    return hashlib.sha256(json.dumps(fields,sort_keys=True).encode()).hexdigest()

def inspect_post(key,post):
    company,expected = APPROVED[key]
    if post.get('active') is not True or post.get('visibility')!='PUBLIC':
        return 'hidden'
    if (post['id']!=key.split('-')[1] or post['location']['country']!='in'
            or post['company']['identifier'].casefold()!=company.casefold()):
        return 'hidden'
    return 'confirmed' if digest(post)==expected else 'hidden'

def collect(get=fetch):
    states={}
    for key,(company,_) in APPROVED.items():
        try:
            states[key]=inspect_post(key,get(company+'/postings/'+key.split('-')[1]))
        except HTTPError as error:
            states[key]='hidden' if error.code in (404,410) else 'unknown'
        except (OSError,ValueError,KeyError,TypeError):
            states[key]='unknown'
    return {'checked':dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).date().isoformat(),'states':states}

def candidates(get=fetch):
    # Only public links go to the maintainer log. Nothing here is auto-published.
    for company,_ in APPROVED.values():
        try:
            posts=get(company+'/postings?country=in&limit=20')['content']
        except (OSError,KeyError,ValueError):
            continue
        for j in posts:
            key=str(j.get('id',''))
            if re.fullmatch('[0-9]+',key) and j.get('location',{}).get('country')=='in' and re.search(
                'intern|graduate|software|embedded|chip|engineer|analyst',j.get('name',''),re.I):
                print('Review candidate https://jobs.smartrecruiters.com/'+company+'/'+key)

if __name__=='__main__':
    output=collect()
    print(output)
    Path('status.json').write_text(json.dumps(output,sort_keys=True)+'\n')
    candidates()
