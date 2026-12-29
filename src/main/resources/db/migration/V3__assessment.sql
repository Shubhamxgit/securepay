alter table sp_transfer add column settled_at timestamp with time zone;
update sp_transfer set settled_at = (select max(a.created_at) from sp_audit a
 where a.transfer_id=sp_transfer.id and a.event_type='COMPLETED') where status='COMPLETED';
create index transfer_settled on sp_transfer(owner_id, settled_at);
alter table sp_transfer add column assessment text;
