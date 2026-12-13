FROM python:3.11-slim

RUN groupadd --gid 10001 canteencard \
    && useradd --uid 10001 --gid canteencard --no-create-home \
        --home-dir /nonexistent --shell /usr/sbin/nologin canteencard

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . /app

# Log, export and backup folders, with one sample file in each.
RUN install -d -m 0750 -g canteencard /var/log/canteencard \
    && install -o canteencard -g canteencard -m 0640 /dev/null /var/log/canteencard/app.log \
    && mkdir -p /app/exports /app/backups \
    && printf 'receipt,kind,amount\n1,transfer,4.50\n2,topup,20.00\n' > /app/exports/transactions-2026-11.csv \
    && printf 'DB_PASSWORD=canteen_pg_pw_2025\n' > /app/config.env \
    && printf 'username,role,balance\nadmin,admin,0.00\ncashier.wu,cashier,0.00\nalice,student,20.00\n' \
        > /app/backups/cards_backup.csv \
    && chmod 0700 /app/backups \
    && chmod 0600 /app/config.env /app/backups/cards_backup.csv

EXPOSE 5000

USER canteencard:canteencard
CMD ["python", "app.py"]
