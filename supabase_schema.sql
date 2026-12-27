-- Run this once in your Supabase project: SQL Editor -> New query -> Run

create table if not exists public.stories (
    id text primary key,
    title text not null,
    genre text not null default 'Unknown',
    story_plan jsonb not null,
    characters jsonb not null default '[]'::jsonb,
    memory jsonb,
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create table if not exists public.chapters (
    story_id text not null references public.stories(id) on delete cascade,
    chapter_number integer not null,
    text text not null,
    narration_script jsonb,
    audio_storage_path text,
    created_at timestamptz not null default now(),
    primary key (story_id, chapter_number)
);

create index if not exists idx_stories_updated_at on public.stories (updated_at desc);

-- Create private storage bucket for chapter audio (.wav) files
insert into storage.buckets (id, name, public)
values ('story-audio', 'story-audio', false)
on conflict (id) do nothing;
