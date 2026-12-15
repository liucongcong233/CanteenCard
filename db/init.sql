-- CanteenCard schema + seed. Loaded by postgres on first start
-- (docker-entrypoint-initdb.d). Runs only when the data volume is empty.

DROP TABLE IF EXISTS transactions, users CASCADE;

CREATE TABLE users (
    id       SERIAL PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    role     TEXT NOT NULL,                 -- 'student' | 'cashier' | 'admin'
    balance  NUMERIC(8,2) NOT NULL DEFAULT 0
);

CREATE TABLE transactions (
    id         SERIAL PRIMARY KEY,
    kind       TEXT NOT NULL,               -- 'transfer' | 'topup'
    from_id    INTEGER REFERENCES users(id) ON DELETE CASCADE,
    to_id      INTEGER REFERENCES users(id) ON DELETE CASCADE,
    amount     NUMERIC(8,2) NOT NULL,
    message    TEXT,
    created_at TIMESTAMP NOT NULL DEFAULT now()
);

-- admin (id 1), cashiers (ids 2..3)
INSERT INTO users (username,password,role,balance) VALUES ('admin','pending-provisioning','admin',0);
INSERT INTO users (username,password,role,balance) VALUES ('cashier.wu','c378985d629e99a4e86213db0cd5e70d','cashier',0);
INSERT INTO users (username,password,role,balance) VALUES ('cashier.diaz','4c39e90d6a5c38a3f8a9b1f05840f240','cashier',0);

-- students (ids 4..15)
INSERT INTO users (username,password,role,balance) VALUES ('alice','15da1f78ad7d474862865bab1aab4d51','student',20.00);
INSERT INTO users (username,password,role,balance) VALUES ('bob','f64ec58f956f20eb2b94f83a93d89993','student',12.50);
INSERT INTO users (username,password,role,balance) VALUES ('carol','76725732e76a941ff7f1a2f38c067e9a','student',31.00);
INSERT INTO users (username,password,role,balance) VALUES ('dave','5f69b00e9bbb4304d61d12867aa5e901','student',8.20);
INSERT INTO users (username,password,role,balance) VALUES ('eve','b4b293cf828c50fc2432a8286d4c1ec5','student',45.00);
INSERT INTO users (username,password,role,balance) VALUES ('frank','ae72f8bb484e2549b4655cf536917a42','student',3.80);
INSERT INTO users (username,password,role,balance) VALUES ('grace','fd9197fe281a4e6824aeff0d73dc8fdc','student',17.40);
INSERT INTO users (username,password,role,balance) VALUES ('heidi','5ae469c121b88dc7408f8ffe4acb27e6','student',22.00);
INSERT INTO users (username,password,role,balance) VALUES ('ivan','fe2bca17ed0b598713aa4ef2bd82d7eb','student',9.90);
INSERT INTO users (username,password,role,balance) VALUES ('judy','8efb6d0ae5882e507973ec61abd11cd1','student',60.00);
INSERT INTO users (username,password,role,balance) VALUES ('mallory','8bb91762ee22e42c6c6a7b8d62756da4','student',14.30);
INSERT INTO users (username,password,role,balance) VALUES ('niaj','62645d998d5e4e1268566af5def017ce','student',27.75);

-- transactions (ids 1..25)
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',5,6,4.50,'Thanks for lunch!',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '1 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('topup',2,7,20.00,'Top-up at the desk',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '2 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',4,5,3.00,'Coffee',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '3 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('topup',3,8,15.00,'Top-up at the desk',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '4 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',9,10,6.20,'Pizza share',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '5 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',11,12,2.50,'Bubble tea',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '6 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('topup',2,13,30.00,'Top-up at the desk',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '7 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',14,15,5.00,'Sorry I was late',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '8 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',6,4,7.50,'Noodles on Tuesday',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '9 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',7,8,1.80,'Vending machine',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '10 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('topup',3,5,10.00,'Top-up at the desk',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '11 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',10,11,9.00,'Birthday cake, my part',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '12 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',12,13,4.00,'Dumplings',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '13 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('topup',2,9,5.00,'Top-up at the desk',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '14 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',13,14,12.00,'Group dinner',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '15 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',15,6,3.30,'Sandwich',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '16 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('topup',3,10,25.00,'Top-up at the desk',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '17 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',8,9,2.00,'You forgot your card again',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '18 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',5,7,6.50,'Hot pot',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '19 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('topup',2,15,20.00,'Top-up at the desk',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '20 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',11,5,1.50,'Tea',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '21 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',6,10,8.00,'Salad and dessert',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '22 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('topup',3,12,10.00,'Top-up at the desk',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '23 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',14,13,4.20,'Thanks for yesterday',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '24 days');
INSERT INTO transactions (kind,from_id,to_id,amount,message,created_at) VALUES ('transfer',9,11,3.00,'Breakfast',TIMESTAMP '2026-11-02 12:00:00' + INTERVAL '25 days');
