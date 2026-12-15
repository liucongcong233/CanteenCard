# Four-minute group presentation

## 0:00–1:10 · ZHOU YI · What was exposed?

Open [finding 12 in the audit table](AUDIT.md#findings) and show the [severity conclusion](AUDIT.md#the-most-severe-flaw). The original deployment used a database password and an administrator password that were recoverable from the project's history. Removing a file from the latest version left older revisions readable.

Explain the original evidence. An offline comparison matched one historical value to the database configuration and the other to the seed administrator's password verifier. The record contains the match results. It does not document a login with either historical value. Keep the values off screen.

## 1:10–2:25 · WU SIYUAN · Why does this matter?

Use the [Compose deployment check](AUDIT.md#submission-checks) at `c2e21d6`. Alice sent Bob EUR 1.00. Her balance fell from EUR 20.00 to EUR 19.00. A cashier then added EUR 0.50, bringing her balance to EUR 19.50. Each operation produced a receipt. Someone with the database credentials and network access to the database could change both the balance and the receipts used to check it. The administrator account separately controlled user management.

Point out the deployment boundary. The course stack runs on a laptop. Possessing credentials and having network access are distinct conditions. Explain why the group ranked the ability to alter money and its transaction history highest.

## 2:25–4:00 · LIU CONGWEN · What changed and what survived?

Show the credential volume references in [Compose](docker-compose.yml) and the [submission checks](AUDIT.md#submission-checks). Commit `ba5e324` provisions separate database and administrator credentials for each installation. It also updates installations with an existing data volume.

Open the [rotation record](evidence/browser-2026-12-15/repaired-rotation-record.png). This separate run used `89ae358` and a fresh EUR 20.00 wallet. Alice sent EUR 2.50. The test replaced both deployment credentials and restarted the services with the same data. The application reconnected to the database and the administrator's password verifier matched the new password. Alice still had EUR 17.50 and the transfer appeared exactly once. The image omits all credential values.

Close with the reason for rotation. Copies of old Git history can persist. Replacing the deployed credentials removes the application's reliance on the published values.
