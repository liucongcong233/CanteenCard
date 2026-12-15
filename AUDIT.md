# Audit of CanteenCard

## Group

| Name | GitHub login |
|---|---|
| ZHOU YI | KevinChou0412 |
| WU SIYUAN | 1974932179 |
| LIU CONGWEN | liucongcong233 |

## Findings

One row per flaw. Every row needs an attack that **you ran yourself** on your own laptop.

| # | Flaw | Where (file and function, or URL) | How to attack (exact steps or command) | What the attacker gets | Severity | Fixed? (commit) |
|---|---|---|---|---|---|---|
| example | Name of the flaw | `web/app.py`, function `...` | The command or the steps, so that someone else can repeat it | What you could read, change or run | Critical / High / Medium / Low | `abc1234` or "no" |
| 1 | Unsalted MD5 password storage | `web/app.py`: `hash_password()`, `login()`, and account creation in `admin_users()` | At baseline `45cf2e5`, hashing the same synthetic password twice produced the same MD5 digest. To repeat with the baseline app running: `docker compose exec -T web python -c "from app import hash_password; print(hash_password('class-test-only') == hash_password('class-test-only'))"` prints `True`. The repaired helper returns independent salts. | Someone with a copy of the users table can identify reused passwords and test guesses offline at low cost. | High | `43401bf` |
| 2 | Signing keys shipped with the application | `web/app.py` configuration and `docker-compose.yml` web environment | At `43401bf`, we compared the signing-key settings in both files with the running web container. A normal student login used the JWT key from the source code and the Flask key from Compose. Both values were in Git. | Anyone with those keys could sign API tokens or session cookies that the application would trust. | High | `67d4207` |
| 3 | Forms lacked cross-site request forgery (CSRF) protection | `web/app.py`, `/login`, `/transfer`, and the cashier and admin forms | At `67d4207`, we opened `/login`, signed in as the sample student, and opened `/wallet` to inspect the form that posts to `/transfer`. Neither form had a CSRF field. The transfer handler accepted the session cookie as proof of identity without checking the origin of the action. | A third party could cause a transfer if the student's browser sent its session cookie with the request. | High | `71f1d87` |
| 4 | The web service ran as root with write access to the project | `web/Dockerfile` and the `web` service in `docker-compose.yml` | At `71f1d87`, we checked the web process identity, write access to `/app/app.py`, and the mount at `/project`. The process had UID and GID 0, the source was writable, and the host checkout was mounted read-write. | Code running in the web process could change application files in the host checkout. | High | `96b9c55` |
| 5 | SQL injection in student search | `web/app.py`, `search()` (`/search`) | Sign in as `alice` and search for `%' OR 1=1 --`. On the vulnerable version, the result includes non-student accounts because the input changes the SQL expression. | A student can enumerate cashier and admin account names. | High | `1a71446` |
| 6 | Stored cross-site scripting in transfer messages | `web/templates/wallet.html`, transaction history | Send a transfer with `<script>alert(1)</script>` as the message, then view the receipt from the recipient's wallet. On the vulnerable version, the browser executes the stored script. | A student can run JavaScript in another student's authenticated browser. | High | `7cb5eef` |
| 7 | Insecure direct object reference in receipt API | `web/app.py`, `api_receipt()` (`/api/receipt/<id>`) | Sign in as `alice` and request `/api/receipt/1`, which is a receipt between other seeded users. The vulnerable API returns the receipt to any authenticated account. | An authenticated user can read other users' transaction amounts and private messages. | High | `886b45d` |
| 8 | Invalid and unaffordable transfers bypass money rules | `web/app.py`, `parse_amount()` and `transfer()` (`/transfer`) | Sign in as `alice` and submit a transfer to `bob` with amount `-5.00`, then try an amount greater than Alice's balance. The vulnerable route credits negative transfers to the sender and permits an unaffordable positive transfer to create a negative balance. | A student can increase their balance without authorization and debit another student's card. | High | `4f75d63` |

For findings 5–8, I ran post-fix Flask test-client checks for bound search parameters, escaped messages, receipt ownership, amount validation, transfer rollback, and a successful transfer. These checks used a mocked database. Docker was unavailable during this session, so the baseline and repaired behavior still needs to be confirmed against the real PostgreSQL service before treating these findings as fully proven.

For finding 1, we checked the stored password format in PostgreSQL. After a failed login, the seeded student's password was still in legacy format. The first successful login upgraded it to scrypt. After logout the same account could sign in again, and an incorrect password was still rejected. New accounts use scrypt immediately. Other legacy accounts migrate individually on their next successful login.

**Finding 2.** The baseline configuration in Git matched the running service. A normal student login could open the wallet and read the student's own receipt (both HTTP 200). After key rotation, the same browser session redirected to login (302), and the same API token received 401 for that receipt. A fresh login restored both operations (200). The new credentials remained valid after the web container was recreated. All requests in this check used credentials issued at login. [Baseline configuration and login](evidence/signing-key-baseline.png) · [Results after rotation](evidence/signing-key-rotation.png)

In two fresh temporary key directories, the initializer from `67d4207` generated four distinct keys and preserved them on a second run. The loader rejected missing configuration and identical JWT and Flask keys. [Isolated key configuration checks](evidence/signing-key-checks.png)

**Finding 3.** We inspected the rendered login and transfer forms on the original service. We also rendered the templates from both commits locally with sample role data. At `67d4207`, all seven existing POST forms lacked a CSRF field. At `71f1d87`, each of those forms and both new logout forms contained one populated hidden token. The baseline evidence covers form inspection. [Original service](evidence/csrf-baseline-forms.png) · [Form counts by commit](evidence/csrf-form-coverage.png)

After the fix, transfer requests with a missing or incorrect token returned 403 and left both test balances and the receipt count unchanged. A valid €1.00 transfer between temporary PostgreSQL accounts changed their balances from €20.00 each to €19.00 and €21.00 and created one receipt. The cashier API accepted a session request with a valid CSRF token and a separate request authenticated by Bearer token. Opening the logout page kept the session active until confirmation. [Transfer and route checks](evidence/csrf-transfer-results.png)

For finding 4, we rebuilt the web service with the existing database and signing keys. The application ran as `canteencard` (UID and GID 10001). It could append a login event to its log and read the monthly export. It could no longer write its source or read the backup, and the host checkout was no longer mounted. A session and an API token issued before the rebuild still opened the student's wallet and receipt. With an empty key directory, the initializer created both keys and the web process read them as UID 10001.

## Cashier and admin review (LIU CONGWEN)

The web top-up handler at `119d6e8` checked only that the caller had signed in. `d066117` requires the caller to hold the staff role for each operation and checks that the account is still active. `6ac2db9` commits the card balance and its receipt together and enforces the balance ceiling.

The monthly export tool at `119d6e8` passed the submitted filename to a shell. `f5d1936` reads the size and modification time of a regular monthly export file directly. The log-count tool already passes the search term as a separate argument after the option delimiter. `605622e` validates usernames, passwords, roles and user IDs in account management.

The following checks ran on the repaired code using Flask's test client and an isolated PostgreSQL 15 database.

- A student and an admin each submitted the cashier form with a valid form token. Both requests redirected to login. The test card stayed at €0.00 with zero receipts. A cashier added €2.50 through the form and €1.25 through the API. The card then held €3.75 with two receipts.
- The API refused invalid amounts, excess decimal precision, an unknown card and a cashier as the target. A temporary database constraint forced one receipt write to fail. The previous balance and receipt count survived the rollback. With room for exactly €1.00, two concurrent €1.00 requests returned 200 and 400. The final balance was €999999.99 with one new receipt.
- An admin created a student who could sign in, deleted the student, read the sample monthly export's size and date, and counted a unique log entry once. The export tool handled a missing monthly file and rejected an unrelated filename. All four admin routes refused a cashier. After the admin deleted the test cashier, its existing session and API token lost cashier access.

## The most severe flaw

Three sentences: which flaw, why it is the worst one, and how you fixed it.
