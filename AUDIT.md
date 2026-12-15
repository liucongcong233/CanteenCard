# Audit of CanteenCard

## Group

| Name | GitHub login |
|---|---|
| ZHOU YI | KevinChou0412 |
| WU SIYUAN | 1974932179 |
| LIU CONGWEN | liucongcong233 |

## Findings

The evidence column records what was actually observed on the named revision. The impact column explains what the affected code allowed. Rows 2 and 3 include linked configuration and form checks. Rows 5 to 8 have database or HTTP comparisons, with the limits of each comparison stated in the row.

| # | Flaw | Where (file and function, or URL) | How to attack / baseline evidence available | What the attacker gets | Severity | Fixed? (commit) |
|---|---|---|---|---|---|---|
| 1 | Unsalted MD5 password storage | `web/app.py`: `hash_password()`, `login()`, and account creation in `admin_users()` | At baseline `45cf2e5`, hashing the same synthetic password twice produced the same MD5 digest. To repeat with the baseline app running: `docker compose exec -T web python -c "from app import hash_password; print(hash_password('class-test-only') == hash_password('class-test-only'))"` prints `True`. The repaired helper returns independent salts. | Someone with a copy of the users table can identify reused passwords and test guesses offline at low cost. | High | `43401bf` |
| 2 | Signing keys shipped with the application | `web/app.py` configuration and `docker-compose.yml` web environment | At `43401bf`, we compared the signing-key settings in both files with the running web container. A normal student login used the JWT key from the source code and the Flask key from Compose. Both values were in Git. | Anyone with those keys could sign API tokens or session cookies that the application would trust. | High | `67d4207` |
| 3 | Forms lacked cross-site request forgery (CSRF) protection | `web/app.py`, `/login`, `/transfer`, and the cashier and admin forms | At `67d4207`, we opened `/login`, signed in as the sample student, and opened `/wallet` to inspect the form that posts to `/transfer`. Neither form had a CSRF field. The transfer handler accepted the session cookie as proof of identity without checking the origin of the action. | A third party could cause a transfer if the student's browser sent its session cookie with the request. | High | `71f1d87` |
| 4 | The web service ran as root with write access to the project | `web/Dockerfile` and the `web` service in `docker-compose.yml` | At `71f1d87`, we checked the web process identity, write access to `/app/app.py`, and the mount at `/project`. The process had UID and GID 0, the source was writable, and the host checkout was mounted read-write. | Code running in the web process could change application files in the host checkout. | High | `96b9c55` |
| 5 | SQL injection in student search | `web/app.py`, `search()` (`/search`) | At `45cf2e5`, an authenticated search for the test surname `O'Brien` returned an error on the page. At `24bf285`, the same search returned the student's row. The original handler put the input into SQL. | The search could disclose accounts outside the student directory. The recorded HTTP check established a query error. It did not measure the data that could be disclosed. | High | `1a71446` |
| 6 | Stored cross-site scripting in transfer messages | `web/templates/wallet.html`, transaction history | A test transfer carried the note `Soup < 5 & bread`. Its recipient's wallet returned the two characters unchanged at `45cf2e5` and as HTML entities at `24bf285`. The check read the HTTP response. | Stored markup could affect the recipient's page. Browser script execution was not observed in the recorded comparison. | High | `7cb5eef` |
| 7 | Insecure direct object reference in receipt API | `web/app.py`, `api_receipt()` (`/api/receipt/<id>`) | On the original version, tracing a participant's own receipt request showed the database lookup received only the receipt ID. On the repair, both participants received 200, a third student received 404 and a signed-out client received 401. | The original lookup lacked an ownership check for private receipts. The baseline trace covered a participant's request. | High | `886b45d` |
| 8 | Invalid and unaffordable transfers bypass money rules | `web/app.py`, `parse_amount()` and `transfer()` (`/transfer`) | At `45cf2e5`, the amount parser accepted zero. On the repair, a valid EUR 2.50 transfer updated both balances and wrote one receipt. Invalid or unaffordable amounts left balances and the receipt count unchanged. | The original amount and balance checks allowed unauthorized changes to card balances. The PostgreSQL comparison recorded the successful transfer and the repaired rejection cases. | High | `4f75d63` |

## Additional issues reviewed locally

These four rows record the affected code, the risk, the checks actually performed and the fix. The course requires a team member's own baseline demonstration for a formal finding. The group has supplied no additional personal demonstration records for these rows.

| Issue | Location | Baseline evidence and repaired behavior | Impact and severity | Fix |
|---|---|---|---|---|
| Cashier role missing from the web top-up | `web/app.py`, `/topup` | On `45cf2e5`, an observer recorded the authorization call during an ordinary cashier top-up. The route checked login without specifying a role. On the repair, a cashier could add €1.00 and a student request left the card balance unchanged. | **High.** A student who could credit a card would control its spending balance. | `d066117` |
| Shell used for monthly export metadata | `web/app.py`, `/admin/export-info` | On `45cf2e5`, a normal request for the sample November export invoked a shell. The repair read the sample file's size and date directly and refused `notes.txt`. | **High.** An administrator's filename could affect the command run with the web process's permissions. | `f5d1936` |
| Missing login rate limits | `web/app.py`, `/login` | At `9661e71`, the login handler verified passwords without an attempt limit. On the repair, a test fixture placed the account one failure short of its limit. One failed login brought it to the limit. A valid login for that account from a different address then received 429. A separate address at its own limit also received 429 for a different account. | **Medium.** Repeated guesses raise the chance of taking over a weak account. | `67d5d3a` |
| Database and administrator credentials retained in Git history | Deployment configuration and administrator seed | An offline comparison found that both historical values still matched `9661e71`: one matched the Compose database setting and the other's digest matched the seeded administrator record. Only the match results were recorded. An isolated deployment verified fresh credentials and rotation on upgrade. | **Critical.** Disclosure affects the database role and the original administrator account, including access to card and transaction records. | `ba5e324` |

## Browser evidence, 15 December 2026

An automated Chromium browser used separate PostgreSQL 15 databases and synthetic accounts for application versions `45cf2e5` and `89ae358`. Each version used its own templates, dependency list and database seed. Both ran in non-root web containers on a private Docker network. A request observer recorded selected function calls during ordinary form submissions. The screenshots show the application panels, except for the rotation image, which shows the saved test output. These automated observations supplement the team's records. [Recorded results](evidence/browser-2026-12-15/observations.json)

| Check | What the run established | Images |
|---|---|---|
| Cashier role | A cashier added EUR 1.00 on each version. The original handler called its login check with no role. The repaired handler called its staff check with the cashier role. Both screenshots show receipt 26. | [Original](evidence/browser-2026-12-15/baseline-cashier.png) · [Repaired](evidence/browser-2026-12-15/repaired-cashier.png) |
| Monthly export | An administrator opened the supplied November export on each version. The observer saw a shell subprocess during the original request. The repaired request returned the file size and modification time with no subprocess call. | [Original](evidence/browser-2026-12-15/baseline-export.png) · [Repaired](evidence/browser-2026-12-15/repaired-export.png) |
| Login limit | A fixture prepared five recent attempt records for one test account in the repaired database. A single sign-in with its correct password then received HTTP 429. | [Browser message](evidence/browser-2026-12-15/repaired-login-limit.png) |
| Credential rotation | On the repaired deployment, the fixture replaced both generated credentials and restarted the services with the same volumes. The app connected, the administrator's verifier matched the new value, Alice kept EUR 17.50, and the recorded transfer occurred once. This checks rotation of disposable credentials. The original exposure is supported by the separate offline comparison above. | [Rotation output](evidence/browser-2026-12-15/repaired-rotation-record.png) |
| Search, transfers and receipts | Alice sent EUR 2.50 with the plain-text note `Soup & bread`. On each version the recipient saw the note and opened their receipt with HTTP 200. Only the repaired wallet encoded the ampersand in its HTML. The repaired directory also found the synthetic student `O'Brien`. | [Original history](evidence/browser-2026-12-15/baseline-history.png) · [Repaired history](evidence/browser-2026-12-15/repaired-history.png) · [Repaired search](evidence/browser-2026-12-15/repaired-name-search.png) |

These runs establish the observed checks and the normal user workflows. Personal baseline demonstrations of the claimed attack impacts remain undocumented where indicated in the tables above.

## Student route verification with PostgreSQL 15

The earlier checks for rows 5–8 used a mocked database. A second run used Flask's test client against a disposable PostgreSQL 15 database. The baseline comparisons below used the application and templates from `45cf2e5`. The repaired application used the code in `ba5e324`.

| Row | Baseline observation | Result after repair |
|---|---|---|
| 5 – Search | Searching for an ordinary test surname containing an apostrophe produced an error. | The same query returned HTTP 200 and a result row for the student, including the apostrophe. |
| 6 – Wallet messages | The recipient's wallet returned the raw less-than sign and ampersand in the stored note `Lunch < 5 & coffee`. | The same note appeared as escaped HTML in the recipient's wallet. The test inspected the response body. |
| 7 – Receipts | During a participant's own receipt request, the database lookup received only the receipt ID. | For one test receipt the sender and recipient each received 200, a third student received 404 and an anonymous client received 401. |
| 8 – Transfers | The original amount parser accepted zero. | A €2.50 transfer from two €20.00 starting balances produced €17.50 and €22.50 and one receipt. Negative, zero, excess-precision and unaffordable amounts each left both balances and the receipt count unchanged. |

These observations cover the database-backed behavior described above. They do not establish that a team member personally demonstrated every attack in the original findings table.

## HTTP comparison on independent baseline and repaired seed databases

An automated check built the web image and loaded `db/init.sql` separately from each Git revision. Each run used PostgreSQL 15, fresh balances, a loopback HTTP server, and separate cookie jars for the sender, recipient, cashier and administrator. The containers had no published host ports. The check used temporary role accounts and the documented student login. It ran the application with test-only secrets and a non-root process in both cases, so this run measures application behavior rather than the privileges or credentials in the original deployment.

| Request or observation | Original `45cf2e5` | Repaired `24bf285` |
|---|---|---|
| Open login form and sign in as the sample student | No CSRF field. Stored password format stayed MD5 after successful login. | CSRF field present. Stored password format changed from MD5 to scrypt after successful login. |
| Search for the existing test student `O'Brien` | HTTP 200, but the page displayed an error and had no matching result row. | HTTP 200 with a matching student row and no error. |
| Send €2.50 to the test student with the plain-text note `Soup < 5 & bread` | Balances changed from €20.00 and €0.00 to €17.50 and €2.50. The recipient's response contained the raw less-than sign and ampersand. | Same balance changes. The recipient's response encoded the two characters as HTML entities. |
| Sender and recipient each open the new receipt | Both received 200 and the original note. | Both received 200 and the original note. |
| A cashier adds €1.00 to the recipient; an admin opens the sample November export | Recipient finished with €3.50. The transfer and top-up added two transaction rows in total. The export request returned 200 and identified the sample file. | Same final balance, row count and export result. |

The HTML checks inspected the response body. The note contained ordinary text, and the receipt requests used the two participants' own sessions.

## Deployment and login checks

A fresh test stack returned 200 from its HTTP health endpoint. The original student account opened its €20.00 wallet, and the provisioned administrator could open user management. The database and administrator received independent credentials. On the same disposable data volume, the test replaced the database and administrator credentials with throwaway values and simulated an installation awaiting migration. After restarting, the application could connect with the deployment credential, the seed administrator's stored verifier matched the provisioned password, the test receiver retained €24.00 and the original test transfer receipt remained. No historical password was used to sign in.

The login window is ten minutes, with thresholds of five attempts per account and twenty per client address. Advancing the test records beyond the window restored a valid login. With one account slot left, two concurrent reservations obtained exactly one slot.

## Earlier verification records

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

## Submission checks

On 15 December 2026, Bandit checked the application at `6476327` and reported three low-severity warnings and one medium-severity warning. The three low warnings cover the subprocess import and the existing log-count call. That call passes separate arguments to grep with shell processing disabled. The medium warning concerns the web process listening on all interfaces inside its container. Compose publishes the web and database ports on the host's loopback interface.

The dependency scan of that revision reported one distinct advisory for Flask 3.0.3. Commit `c2e21d6` updates Flask to 3.1.3. A second scan of `web/requirements.txt` reported no known vulnerabilities. This dependency check is separate from the application's audit findings. [Flask advisory](https://osv.dev/vulnerability/PYSEC-2026-2151)

A fresh Compose deployment of `c2e21d6` passed the following HTTP checks with PostgreSQL 15. The student and staff sessions used separate cookie jars.

| Operation | Observed result |
|---|---|
| Student sign-in and search | Alice opened her EUR 20.00 wallet and found Bob in the directory. |
| Transfer and receipt | Alice sent Bob EUR 1.00. Her balance became EUR 19.00. Her receipt showed Alice, Bob, EUR 1.00 and the test note. |
| Staff operations | The provisioned administrator created a temporary cashier. That cashier credited Alice EUR 0.50. Alice's balance became EUR 19.50 and the top-up had its own receipt. The administrator also opened the sample monthly export metadata. |
| Logout | Alice confirmed logout. Opening the wallet again showed the sign-in form. |

After a restart of the database and web services with the same volumes, the web application connected to PostgreSQL using its deployment credential. The generated database and administrator credentials differed, and the administrator verifier matched its own credential. Alice still had EUR 19.50 and exactly one test transfer with the recorded note. The host health check returned 200 on port 8081 and PostgreSQL was published on loopback port 5433.

## The most severe flaw

The original Git history exposed credentials for both the database role and the seeded administrator. We rank this first because the database role could alter balances and transaction records directly, including the records a reviewer would rely on to detect a change. The fix provisions separate passwords for each deployment, rotates the credentials on existing installations, and removes the password baked into the web image.
