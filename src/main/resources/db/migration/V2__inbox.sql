alter table sp_notice add column delivered_at timestamp with time zone;
create index notice_pending on sp_notice(delivered_at,id);
