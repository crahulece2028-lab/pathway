-- Apply once before releasing the paired client. Existing v2 clients leave careers alone.
begin;
create table public.guide_careers (
  user_id uuid not null references auth.users(id) on delete cascade,
  career_id text not null,
  primary key (user_id, career_id),
  constraint known_career check (career_id in (
    'career:embedded',
    'career:vlsi',
    'career:telecom',
    'career:test',
    'career:pcb',
    'career:iot',
    'career:software',
    'career:qa',
    'career:data',
    'career:security',
    'career:mechanical',
    'career:civil',
    'career:electrical',
    'career:accounts',
    'career:market',
    'career:writer',
    'career:science',
    'career:health',
    'career:repair',
    'career:teach',
    'career:research'
  ))
);
alter table public.guide_careers enable row level security;
revoke all on public.guide_careers from public, anon, authenticated;
grant select,insert,delete on public.guide_careers to authenticated;
create policy own_verified on public.guide_careers for all to authenticated
  using (user_id=auth.uid() and public.pathway_can_save())
  with check (user_id=auth.uid() and public.pathway_can_save());

create function public.pathway_guide_v3() returns jsonb
language plpgsql stable security invoker set search_path='' as $$
begin
  if auth.uid() is null or public.pathway_can_save() is not true then raise insufficient_privilege; end if;
  return public.pathway_guide_v2() || jsonb_build_object('careers',
    coalesce((select jsonb_agg(career_id order by career_id)
              from public.guide_careers where user_id=auth.uid()),'[]'::jsonb));
end $$;

create function public.pathway_store_guide_v3(previous jsonb, payload jsonb) returns jsonb
language plpgsql security invoker set search_path='' as $$
declare u uuid:=auth.uid();
begin
  if u is null or public.pathway_can_save() is not true then raise insufficient_privilege; end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(u::text,0));
  if previous is distinct from public.pathway_guide_v3() then raise exception 'guide_changed'; end if;
  if jsonb_typeof(payload->'careers') is distinct from 'array' then raise exception 'invalid_guide'; end if;
  perform public.pathway_store_guide_v2(previous-'careers',payload-'careers');
  delete from public.guide_careers where user_id=u;
  insert into public.guide_careers(user_id,career_id)
    select u,v from jsonb_array_elements_text(payload->'careers') v;
  return public.pathway_guide_v3();
end $$;
revoke all on function public.pathway_guide_v3(), public.pathway_store_guide_v3(jsonb,jsonb) from public, anon;
grant execute on function public.pathway_guide_v3(), public.pathway_store_guide_v3(jsonb,jsonb) to authenticated;
commit;
