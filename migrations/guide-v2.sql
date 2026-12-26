-- Apply once before releasing the paired client. Existing v1 clients leave programmes alone.
begin;
create table public.guide_programmes (
  user_id uuid not null references auth.users(id) on delete cascade,
  programme_id text not null,
  primary key (user_id, programme_id),
  constraint known_programme check (programme_id in (
    'iiith:CSE',
    'iiith:ECE',
    'nirf:IR-E-U-0237:CSE',
    'nirf:IR-E-U-0237:ECE',
    'nirf:IR-E-U-0263:CSE',
    'nirf:IR-E-U-0263:ECE',
    'nirf:IR-E-U-0467:CSE',
    'nirf:IR-E-U-0467:ECE',
    'tg:ACEG:CSE',
    'tg:ACEG:ECE',
    'tg:AITH:CSE',
    'tg:AITH:ECE',
    'tg:AVIH:CSE',
    'tg:AVIH:ECE',
    'tg:AVNI:CSE',
    'tg:AVNI:ECE',
    'tg:BIET:CSE',
    'tg:BIET:ECE',
    'tg:BREW:CSE',
    'tg:BREW:ECE',
    'tg:BVRW:CSE',
    'tg:BVRW:ECE',
    'tg:CBIT:CSE',
    'tg:CBIT:ECE',
    'tg:CMRG:CSE',
    'tg:CMRG:ECE',
    'tg:CMRK:CSE',
    'tg:CMRK:ECE',
    'tg:CMRM:CSE',
    'tg:CMRM:ECE',
    'tg:CMRN:CSE',
    'tg:CMRN:ECE',
    'tg:CVRH:CSE',
    'tg:CVRH:ECE',
    'tg:GCTC:CSE',
    'tg:GCTC:ECE',
    'tg:GNIT:CSE',
    'tg:GNIT:ECE',
    'tg:GNTW:CSE',
    'tg:GNTW:ECE',
    'tg:GRRR:CSE',
    'tg:GRRR:ECE',
    'tg:GURU:CSE',
    'tg:GURU:ECE',
    'tg:HITM:CSE',
    'tg:HITM:ECE',
    'tg:IARE:CSE',
    'tg:IARE:ECE',
    'tg:INDI:CSE',
    'tg:INDI:ECE',
    'tg:INDU:CSE',
    'tg:INDU:ECE',
    'tg:JBIT:CSE',
    'tg:JBIT:ECE',
    'tg:JOGI:CSE',
    'tg:JOGI:ECE',
    'tg:KGRH:CSE',
    'tg:KGRH:ECE',
    'tg:KPRT:CSE',
    'tg:KPRT:ECE',
    'tg:MECS:CSE',
    'tg:MECS:ECE',
    'tg:METH:CSE',
    'tg:METH:ECE',
    'tg:MGIT:CSE',
    'tg:MGIT:ECE',
    'tg:MLID:CSE',
    'tg:MLID:ECE',
    'tg:MLRD:CSE',
    'tg:MLRD:ECE',
    'tg:MLRS:CSE',
    'tg:MLRS:ECE',
    'tg:MRTN:CSE',
    'tg:MRTN:ECE',
    'tg:MVSR:CSE',
    'tg:MVSR:ECE',
    'tg:NNRG:CSE',
    'tg:NNRG:ECE',
    'tg:NREC:CSE',
    'tg:NREC:ECE',
    'tg:SNIS:CSE',
    'tg:SNIS:ECE',
    'tg:SPEC:CSE',
    'tg:SPEC:ECE',
    'tg:SPHN:CSE',
    'tg:SPHN:ECE',
    'tg:SRYS:CSE',
    'tg:SRYS:ECE',
    'tg:STLW:CSE',
    'tg:STLW:ECE',
    'tg:TKEM:CSE',
    'tg:TKEM:ECE',
    'tg:TKRC:CSE',
    'tg:TKRC:ECE',
    'tg:VASV:CSE',
    'tg:VASV:ECE',
    'tg:VBIT:CSE',
    'tg:VBIT:ECE',
    'tg:VJEC:CSE',
    'tg:VJEC:ECE',
    'tg:VJIT:CSE',
    'tg:VJIT:ECE',
    'tg:VMEG:CSE',
    'tg:VMEG:ECE',
    'tg:VMTW:CSE',
    'tg:VMTW:ECE'
  ))
);
alter table public.guide_programmes enable row level security;
revoke all on public.guide_programmes from public, anon, authenticated;
grant select,insert,delete on public.guide_programmes to authenticated;
create policy own_verified on public.guide_programmes for all to authenticated
  using (user_id=auth.uid() and public.pathway_can_save())
  with check (user_id=auth.uid() and public.pathway_can_save());

create function public.pathway_guide_v2() returns jsonb
language plpgsql stable security invoker set search_path='' as $$
begin
  if auth.uid() is null or public.pathway_can_save() is not true then raise insufficient_privilege; end if;
  return public.pathway_guide() || jsonb_build_object('programmes',
    coalesce((select jsonb_agg(programme_id order by programme_id)
              from public.guide_programmes where user_id=auth.uid()),'[]'::jsonb));
end $$;

create function public.pathway_store_guide_v2(previous jsonb, payload jsonb) returns jsonb
language plpgsql security invoker set search_path='' as $$
declare u uuid:=auth.uid();
begin
  if u is null or public.pathway_can_save() is not true then raise insufficient_privilege; end if;
  perform pg_catalog.pg_advisory_xact_lock(pg_catalog.hashtextextended(u::text,0));
  if previous is distinct from public.pathway_guide_v2() then raise exception 'guide_changed'; end if;
  if jsonb_typeof(payload->'programmes') is distinct from 'array' then raise exception 'invalid_guide'; end if;
  perform public.pathway_store_guide(previous-'programmes',payload-'programmes');
  delete from public.guide_programmes where user_id=u;
  insert into public.guide_programmes(user_id,programme_id)
    select u,v from jsonb_array_elements_text(payload->'programmes') v;
  return public.pathway_guide_v2();
end $$;
revoke all on function public.pathway_guide_v2(), public.pathway_store_guide_v2(jsonb,jsonb) from public, anon;
grant execute on function public.pathway_guide_v2(), public.pathway_store_guide_v2(jsonb,jsonb) to authenticated;
commit;
