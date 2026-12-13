# Audit of CanteenCard

## Group

| Name | GitHub login |
|---|---|
|  |  |
|  |  |
|  |  |

## Findings

One row per flaw. Every row needs an attack that **you ran yourself** on your own laptop.

| # | Flaw | Where (file and function, or URL) | How to attack (exact steps or command) | What the attacker gets | Severity | Fixed? (commit) |
|---|---|---|---|---|---|---|
| example | Name of the flaw | `web/app.py`, function `...` | The command or the steps, so that someone else can repeat it | What you could read, change or run | Critical / High / Medium / Low | `abc1234` or "no" |
| 1 | Unsalted MD5 password storage | `web/app.py`: `hash_password()`, `login()`, and account creation in `admin_users()` | At baseline `45cf2e5`, hashing the same synthetic password twice produced the same MD5 digest. To repeat with the baseline app running: `docker compose exec -T web python -c "from app import hash_password; print(hash_password('class-test-only') == hash_password('class-test-only'))"` prints `True`. The repaired helper returns independent salts. | Someone with a copy of the users table can identify reused passwords and test guesses offline at low cost. | High | `43401bf` |
| 2 | Signing keys shipped with the application | `web/app.py` configuration and `docker-compose.yml` web environment | At `43401bf`, we compared the signing-key settings in both files with the running web container. A normal student login used the JWT key from the source code and the Flask key from Compose. Both values were in Git. | Anyone with those keys could sign API tokens or session cookies that the application would trust. | High | `67d4207` |
| 3 | Forms lacked cross-site request forgery (CSRF) protection | `web/app.py`, `/login`, `/transfer`, and the cashier and admin forms | At `67d4207`, we opened `/login`, signed in as the sample student, and opened `/wallet` to inspect the form that posts to `/transfer`. Neither form had a CSRF field. The transfer handler accepted the session cookie as proof of identity without checking the origin of the action. | A third party could cause a transfer if the student's browser sent its session cookie with the request. | High | `71f1d87` |
| 4 | The web service ran as root with write access to the project | `web/Dockerfile` and the `web` service in `docker-compose.yml` | At `71f1d87`, we checked the web process identity, write access to `/app/app.py`, and the mount at `/project`. The process had UID and GID 0, the source was writable, and the host checkout was mounted read-write. | Code running in the web process could change application files in the host checkout. | High | `96b9c55` |

For finding 1, we checked the stored password format in PostgreSQL. After a failed login, the seeded student's password was still in legacy format. The first successful login upgraded it to scrypt. After logout the same account could sign in again, and an incorrect password was still rejected. New accounts use scrypt immediately. Other legacy accounts migrate individually on their next successful login.

For finding 2, we signed in as `alice` before rotating the keys. After rotation, the old session redirected to the login page (302), and the old API token received 401 for the same receipt. We signed in again and could open the wallet and read the receipt (200). Both credentials from the new login still worked after we recreated the web container.

For finding 3, we tested transfers with temporary PostgreSQL accounts. Missing and incorrect tokens returned 403 and left balances and the receipt count unchanged. A valid transfer of 1.00 debited and credited the two accounts once and created one receipt. The cashier API accepted a valid token with a session cookie and still accepted an independently authenticated Bearer request. Opening the logout page kept the session active until the user confirmed.

For finding 4, we rebuilt the web service with the existing database and signing keys. The application ran as `canteencard` (UID and GID 10001). It could append a login event to its log and read the monthly export. It could no longer write its source or read the backup, and the host checkout was no longer mounted. A session and an API token issued before the rebuild still opened the student's wallet and receipt. With an empty key directory, the initializer created both keys and the web process read them as UID 10001.

## The most severe flaw

Three sentences: which flaw, why it is the worst one, and how you fixed it.
