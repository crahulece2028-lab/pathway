"""Review CSV changes locally. Never connects to the app database."""
import argparse, csv, datetime, hashlib, json, os, re, sys, unicodedata
from pathlib import Path
from urllib.parse import urlsplit

SCHEMA = {
    'colleges': 'name aliases aishe aishe_source campus city district state area kind website type_source',
    'programmes': 'college degree branch duration body programme_source intake intake_scope intake_source',
    'admissions': 'programme route institute_code branch_code round category quota pool closing_rank eligibility eligibility_source',
    'fees': 'programme item amount basis extras scope',
}
REQUIRED = {
    'colleges': 'name state',
    'programmes': 'college degree branch programme_source',
    'admissions': 'programme route',
    'fees': 'programme item amount basis scope',
}
HEADER = {t: ('source_id '+v+' year source checked').split() for t,v in SCHEMA.items()}
PREFIX = 'window.pathwayData='
SOURCES = {'source','aishe_source','website','type_source','programme_source','intake_source','eligibility_source'}

def digest(b):
    return hashlib.sha256(b).hexdigest()

def norm(s):
    return ''.join(c for c in unicodedata.normalize('NFKC',s).casefold() if c.isalnum())

def validate(t,r,db):
    def require(keys):
        for k in keys.split():
            if not r[k]:
                raise ValueError('missing '+k)
    require('source_id source year checked '+REQUIRED[t])
    if r['source_id'] in ('constructor','prototype') or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9_.:-]*',r['source_id']):
        raise ValueError('invalid ID')
    for k in SOURCES.intersection(r):
        if r[k]:
            u=urlsplit(r[k])
            if u.scheme not in ('http','https') or not u.hostname or u.username or re.search(r'[\s\\]',r[k]):
                raise ValueError('invalid URL '+k)
    datetime.date.fromisoformat(r['checked'])
    if not re.fullmatch(r'20\d\d(-\d\d)?',r['year']):
        raise ValueError('use YYYY or YYYY-YY')
    if '-' in r['year'] and (int(r['year'][:4])+1)%100!=int(r['year'][-2:]):
        raise ValueError('invalid academic year')
    for k in ['closing_rank','duration','intake','amount']:
        if r.get(k) and not re.fullmatch(r'[1-9][0-9]*',r[k]):
            raise ValueError('invalid '+k)
    for key,table in [('college','colleges'),('programme','programmes')]:
        if key in r and r[key] not in db[table]:
            raise ValueError('unknown '+key+' '+r[key])
    if r.get('kind'):
        require('type_source')
    if r.get('aishe'):
        require('aishe_source')
    if r.get('intake'):
        require('intake_source intake_scope')
    if r.get('eligibility'):
        require('eligibility_source')
    if r.get('closing_rank'):
        require('round category pool institute_code branch_code')
    if t=='fees' and (r['basis'] not in ('year','semester','course','month') or r['item'] not in ('tuition','hostel','mess')):
        raise ValueError('invalid fee item or basis')

def identity(t,r):
    keys={'programmes':'college degree branch','admissions':'programme year route institute_code branch_code round category quota pool','fees':'programme year item scope'}[t]
    return tuple(norm(r[k]) for k in keys.split())

def build(folder,original):
    db=json.loads(original.decode().removeprefix(PREFIX)) if original else {t:{} for t in SCHEMA}
    errors,review,changes=[],[],[]
    for t,header in HEADER.items():
        seen=set()
        index={}
        def keys(r):
            if t=='colleges':
                for label in [r['name'],*r['aliases'].split('|')]:
                    if norm(label):
                        yield ('name',norm(r['state']),norm(label))
                if r['aishe']:
                    yield ('aishe',norm(r['aishe']))
            else:
                yield identity(t,r)
        for key,r in db[t].items():
            for k in keys(r):
                index[k]=key
        file=folder/(t+'.csv')
        if not file.exists() and t=='fees':
            continue
        with file.open(encoding='utf-8-sig',newline='') as f:
            reader=csv.DictReader(f,strict=True)
            if reader.fieldnames!=header:
                errors.append(f'{file}: expected {header}')
                continue
            for row in reader:
                loc=f'{file}:{reader.line_num}'
                try:
                    if None in row or None in row.values():
                        raise ValueError('column count')
                    sid=row['source_id'].strip()
                    old=db[t].get(sid,{})
                    r={k:v.strip() or old.get(k,'') for k,v in row.items()}
                    validate(t,r,db)
                    if sid in seen:
                        if old!=r:
                            raise ValueError('conflicting repeated ID '+sid)
                        continue
                    seen.add(sid)
                    if old==r:
                        continue
                    if old:
                        if t!='colleges' and (identity(t,old)!=identity(t,r) or old['year']!=r['year']):
                            raise ValueError('identity/cycle change: use a new ID')
                        if t=='colleges' and any(old[k] and old[k]!=r[k] for k in ('name','campus','state','aishe')):
                            review.append(f'{loc}: changed campus identity {sid}')
                    else:
                        for k in keys(r):
                            if k in index and index[k]!=sid:
                                review.append(f'{loc}: possible duplicate {sid} and {index[k]} ({k[0]})')
                    for k in keys(r):
                        index[k]=sid
                    db[t][sid]=r
                    changes.append([t,sid,{k:[old.get(k),v] for k,v in r.items() if old.get(k)!=v}])
                except ValueError as exc:
                    errors.append(f'{loc}: {exc}')
    return db,errors,review,changes

def run(folder,root,dry=False):
    dest=root/'directory-data.js'
    original=dest.read_bytes() if dest.exists() else b''
    if not original and (root/'index.html').exists() and b'<script>window.pathwayData=' in (root/'index.html').read_bytes():
        raise ValueError('run --unpack first to preserve existing records')
    if not dry:
        (root/'staging'/'review.json').unlink(missing_ok=True)
    db,errors,review,changes=build(folder,original)
    print(len(changes),'changes,',len(errors),'errors,',len(review),'to review')
    for msg in errors+review:
        print(msg,file=sys.stderr)
    if not dry:
        stage=root/'staging'
        stage.mkdir(exist_ok=True)
        payload=PREFIX+json.dumps(db,ensure_ascii=True,sort_keys=True,indent=1)+'\n'
        report=dict(base=digest(original),candidate=digest(payload.encode()),changes=changes,errors=errors,review=review)
        (stage/'review.json').write_text(json.dumps(report,indent=2))
        (stage/'candidate.js').write_bytes(payload.encode())
    return 1 if errors or review else 0

def promote(root,accept):
    stage=root/'staging'
    dest=root/'directory-data.js'
    report=json.loads((stage/'review.json').read_text())
    candidate=stage/'candidate.js'
    if report['errors'] or (report['review'] and not accept):
        raise ValueError('resolve errors or review uncertain campus matches first')
    if report['candidate']!=digest(candidate.read_bytes()) or report['base']!=digest(dest.read_bytes() if dest.exists() else b''):
        raise ValueError('stale review; stage again')
    os.replace(candidate,dest)

def unpack(root):
    """Recover the exact directory from a production single-file checkout."""
    html=(root/'index.html').read_bytes()
    marker=b'<script>'+PREFIX.encode()
    if html.count(marker)!=1:
        raise ValueError('expected exactly one bundled directory')
    payload=PREFIX.encode()+html.split(marker,1)[1].split(b'</script>',1)[0]
    db=json.loads(payload.decode().removeprefix(PREFIX))
    if set(db)!=set(HEADER):
        raise ValueError('unexpected directory schema')
    dest=root/'directory-data.js'
    if dest.exists() and dest.read_bytes()!=payload:
        raise ValueError('uncommitted directory snapshot differs; use a fresh checkout')
    dest.write_bytes(payload)
    for folder in ['templates','hyderabad']:
        path=root/'data'/folder
        path.mkdir(exist_ok=True,parents=True)
        for t,fields in HEADER.items():
            file=path/(t+'.csv')
            if file.exists():
                continue
            with file.open('x',encoding='utf8',newline='') as f:
                writer=csv.DictWriter(f,fields,lineterminator='\n')
                writer.writeheader()
                if folder=='hyderabad':
                    for key,r in sorted(db[t].items(),key=lambda item:('MGIT' not in item[0],item[0])):
                        if key!=r['source_id']:
                            raise ValueError('row ID mismatch')
                        writer.writerow(r)
    print('Extracted',sum(map(len,db.values())),'records. Existing CSVs kept.')

def bundle(root):
    """Update the local release candidate only, leaving the homepage untouched."""
    html=(root/'index.html').read_bytes()
    marker=b'<script>'+PREFIX.encode()
    if html.count(marker)!=1:
        raise ValueError('expected a bundled checkout')
    before,rest=html.split(marker)
    current,after=rest.split(b'</script>',1)
    payload=(root/'directory-data.js').read_bytes()
    if not payload.startswith(PREFIX.encode()):
        raise ValueError('missing directory prefix')
    raw=payload[len(PREFIX):]
    json.loads(raw)
    stage=root/'staging'
    stage.mkdir(exist_ok=True)
    # An account action loads the pinned SDK relative to the candidate page.
    if b'./pathway-auth-sdk.js' in html:
        sdk=root/'pathway-auth-sdk.js'
        if not sdk.is_file():
            raise ValueError('missing pathway-auth-sdk.js beside index.html')
        (stage/sdk.name).write_bytes(sdk.read_bytes())
    candidate=stage/'index.html'
    candidate.write_bytes(before+marker+raw.replace(b'<',b'\\u003c')+b'</script>'+after)
    print('Local candidate:',candidate)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path,nargs='?')
    parser.add_argument('--dry-run',action='store_true')
    parser.add_argument('--promote',action='store_true')
    parser.add_argument('--accept-distinct',action='store_true')
    parser.add_argument('--unpack',action='store_true')
    parser.add_argument('--bundle',action='store_true')
    args=parser.parse_args()
    root=Path(__file__).resolve().parent
    try:
        if args.unpack or args.bundle:
            if len(sys.argv)!=2:
                parser.error('use --unpack or --bundle by itself')
            (unpack if args.unpack else bundle)(root)
        elif args.promote and not args.folder and not args.dry_run:
            promote(root,args.accept_distinct)
        elif args.folder and not args.promote and not args.accept_distinct:
            sys.exit(run(args.folder,root,args.dry_run))
        else:
            parser.error('provide folder [--dry-run] or --promote [--accept-distinct]')
    except (ValueError,OSError,csv.Error) as exc:
        sys.exit(str(exc))
