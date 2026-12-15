# Four-minute group presentation

## 0:00–1:10 · ZHOU YI · What was exposed?

Open the [additional issues table](AUDIT.md#additional-issues-reviewed-locally) at the credentials row. The original deployment used a database password and an administrator password that were recoverable from the project's history. Removing a file from the latest version left older revisions readable.

Explain the original evidence. An offline comparison matched one historical value to the database configuration and the other to the seed administrator's password verifier. The record contains the match results. It does not document a login with either historical value. Keep the values off screen.

## 1:10–2:25 · WU SIYUAN · Why does this matter?

Use one ordinary transfer as the example. In the repaired test Alice sent Bob EUR 1.00. The wallet showed a new balance and the database stored a receipt. The database role can change both records. Someone who obtains that role and can reach the database could change a balance and the evidence used to check it. Administrator access separately exposes account management.

Point out the deployment boundary. The course stack runs on a laptop. Possessing credentials and having network access are distinct conditions. Explain why the group ranked the ability to alter money and its transaction history highest.

## 2:25–4:00 · LIU CONGWEN · What changed and what survived?

Show the credential volume references in [Compose](docker-compose.yml) and the [submission checks](AUDIT.md#submission-checks). Commit `ba5e324` provisions separate database and administrator credentials for each installation. It also updates installations with an existing data volume.

Open the [rotation record](evidence/browser-2026-12-15/repaired-rotation-record.png). In this run Alice sent EUR 2.50 from her EUR 20.00 wallet. The fixture replaced both disposable deployment credentials. After the restart the database connection succeeded, the administrator verifier matched its newly provisioned value, Alice still had EUR 17.50 and the transfer appeared once. The image shows the actual check output with credential values omitted.

Close with the reason for rotation. Copies of old Git history can persist. Replacing the deployed credentials removes the application's reliance on the published values.
