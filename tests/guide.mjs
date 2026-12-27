// Run against a disposable in-memory database only. Pass the current v1 functions as SQL.
// npm install --no-save @electric-sql/pglite
// node tests/guide.mjs /path/to/guide-v1.sql
// Use only trusted schema SQL for pathway_guide() and pathway_store_guide(jsonb,jsonb).
// This uses auth stubs and no production data.
import {PGlite} from '@electric-sql/pglite'
import fs from 'node:fs'
import assert from 'node:assert/strict'
const db=new PGlite()
const a='00000000-0000-4000-8000-000000000001',b=a.slice(0,-1)+'2'
await db.exec(`create role anon;create role authenticated;create schema auth; create table auth.users(id uuid primary key);
insert into auth.users values ('${a}'),('${b}');
create function auth.uid() returns uuid language sql as 'select current_setting(''test.identity'')::uuid';
create function public.pathway_can_save() returns boolean language sql as 'select current_setting(''test.adult'')::boolean';
create table profiles(user_id uuid primary key,stage text,budget_inr integer,study_location text,marks_band text,exam_status text);
create table quiz_answers(user_id uuid,question text,choice_id smallint);
create table shortlists(user_id uuid,path_id text);
grant usage on schema auth to authenticated; grant all on all tables in schema public to authenticated;`)
for(const f of [process.argv[2],'migrations/guide-v2.sql','migrations/guide-v3.sql'])await db.exec(fs.readFileSync(f,'utf8'))
const read=async()=> (await db.query('select pathway_guide_v3() as data')).rows[0].data
const write=async(prev,payload)=>(await db.query('select pathway_store_guide_v3($1,$2) as data',[prev,payload])).rows[0].data
await db.exec(`set role authenticated; set test.identity='${a}';set test.adult='yes'`)
const initial=await read(),draft={profile:{stage:'12th',exam_status:'pending'},choices:[1],paths:['v1-1'],programmes:['iiith:CSE'],careers:['career:vlsi']}
const saved=await write(initial,draft)
assert.deepEqual(saved.programmes,draft.programmes)
assert.deepEqual(saved.careers,draft.careers)
await assert.rejects(write(saved,{...draft,paths:[],careers:['private-input']}),/known_career/)
assert.deepEqual(await read(),saved)
assert.deepEqual(saved.paths,draft.paths)
await assert.rejects(write(initial,draft),/guide_changed/)
await assert.rejects(write(saved,{...draft,paths:[],programmes:['unknown']}),/known_programme/)
assert.deepEqual(await read(),saved)
const invisible=async()=>assert.equal((await db.query('select user_id from guide_programmes union all select user_id from guide_careers')).rows.length,0)
await db.exec("set test.adult='no'")
await invisible()
await assert.rejects(write(saved,draft),e=>e.code==='42501')
await db.exec(`set test.adult='yes';set test.identity='${b}'`)
await invisible()
await assert.rejects(db.query(`insert into guide_programmes values ('${a}','iiith:ECE')`),/row-level security/)
await assert.rejects(db.query(`insert into guide_careers values ('${a}','career:qa')`),/row-level security/)
await db.exec('reset role; delete from auth.users')
await invisible()
await db.close()
console.log('Guide transaction, stale writes, rollback, access isolation and deletion passed')
