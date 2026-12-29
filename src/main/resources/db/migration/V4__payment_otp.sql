create table sp_payment_otp (
 transfer_id varchar(36) primary key references sp_transfer(id),
 code_hash varchar(100) not null, expires_at timestamp with time zone not null,
 sent_at timestamp with time zone not null, attempts integer not null default 0,
 used boolean not null default false
);
