import csv
import shutil
import unittest
import tempfile
from pathlib import Path
from catalogue import build, run, promote, HEADER

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/'data/hyderabad'

class TestImport(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.root=Path(d.name)
        self.src=self.root/'batch'
        shutil.copytree(DATA,self.src)
        self.dest=self.root/'directory-data.js'

    def count(self,table):
        with (DATA/(table+'.csv')).open(newline='') as f:
            return len(list(csv.DictReader(f)))

    def test_single_pool_and_distinct_cmr_campuses(self):
        db,errors,_,_=build(self.src,b'')
        self.assertFalse(errors)
        ranks={a['programme']:a['closing_rank'] for a in db['admissions'].values()
               if a['pool']=='Girls' and a['category']=='OC' and a['round']=='Second phase' and a['year']=='2025-26'}
        self.assertEqual(ranks['tg:CMRK:CSE'],'12853')
        self.assertEqual(ranks['tg:CMRG:CSE'],'24156')
        self.assertEqual(ranks['tg:BVRW:ECE'],'11757')
        self.assertFalse(any(a['programme']=='tg:BVRW:ECE' and a['pool']=='Boys' for a in db['admissions'].values()))

    def change(self,table,edit):
        path=self.src/(table+'.csv')
        with path.open(newline='') as f:
            rows=list(csv.DictReader(f))
        edit(rows)
        with path.open('w',newline='') as f:
            w=csv.DictWriter(f,HEADER[table])
            w.writeheader()
            w.writerows(rows)

    def initial(self):
        self.assertEqual(run(self.src,self.root),0)
        self.assertFalse(self.dest.exists())
        promote(self.root,False)
        return self.dest.read_bytes()

    def test_repeat_and_dry_run(self):
        self.assertEqual(run(self.src,self.root,True),0)
        self.assertFalse((self.root/'staging').exists())
        original=self.initial()
        self.assertEqual(build(self.src,original)[1:],([],[],[]))
        self.assertEqual(run(self.src,self.root),0)
        promote(self.root,False)
        self.assertEqual(original,self.dest.read_bytes())

    def test_same_name_requires_review(self):
        self.change('colleges',lambda rows:rows.append(dict(rows[0],source_id='test:new',campus='Other',aishe='')))
        self.assertEqual(run(self.src,self.root),1)
        with self.assertRaises(ValueError):
            promote(self.root,False)
        self.assertFalse(self.dest.exists())

    def test_no_fee_is_unknown(self):
        (self.src/'fees.csv').unlink()
        db,errors,_,_=build(self.src,b'')
        self.assertFalse(errors)
        self.assertEqual(db['fees'],{})
        self.assertEqual(len(db['programmes']),self.count('programmes'))

    def test_blank_never_erases(self):
        original=self.initial()
        self.change('fees',lambda rows:rows[0].update(amount=''))
        self.change('colleges',lambda rows:rows[0].update(aishe='',district=''))
        self.assertEqual(build(self.src,original)[1:],([],[],[]))

    def test_cutoff_context(self):
        original=self.initial()
        def more(rows):
            rows.extend([dict(rows[0],source_id='test:year',year='2024-25'),
                         dict(rows[0],source_id='test:cat',category='BC_A')])
        self.change('admissions',more)
        db,errors,review,_=build(self.src,original)
        self.assertFalse(errors or review)
        self.assertEqual(len(db['admissions']),self.count('admissions')+2)
        self.change('admissions',lambda rows:rows[0].update(year='2023-24'))
        self.assertTrue(build(self.src,original)[1])
        self.change('admissions',lambda rows:rows[0].update(category='',year='2025-26'))
        self.assertIn('category',build(self.src,b'')[1][0])

    def test_untrusted_urls_and_orphans(self):
        self.change('colleges',lambda rows:rows[0].update(website='javascript:bad'))
        errors=build(self.src,b'')[1]
        self.assertIn('colleges.csv:2',errors[0])
        self.assertTrue(any('unknown college' in x for x in errors))

    def test_stale_stage(self):
        run(self.src,self.root)
        self.dest.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            promote(self.root,False)

    def test_single_state_directory(self):
        original=self.initial()
        for table in HEADER:
            self.change(table,lambda rows:rows.clear())
        self.change('colleges',lambda rows:rows.append(dict(name='Fixture only',source_id='test:one',state='Another state',source='https://example.org',year='2025-26',checked='2026-12-19')))
        db,errors,review,changes=build(self.src,original)
        self.assertFalse(errors or review)
        self.assertEqual(len(db['colleges']),self.count('colleges')+1)
        self.assertEqual(len(changes),1)
