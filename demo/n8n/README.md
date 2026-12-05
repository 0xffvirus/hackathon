# n8n: voice answers held for approval

`recon-answers.workflow.json` is one workflow with two webhooks. It enforces rule 2: a voice answer is stored as `pending` and stays that way until a person approves or rejects it.

- **Submit** (ElevenLabs `submit_answer` tool) stores the answer as `pending` in the Data Table `recon_answers`, replies at once, then waits up to 1 day for a decision.
- **List** (`recon approve`) returns every answer, newest first, each with a `resume_url`.
- **Decide**: POST `{"decision": "approve"|"reject", "approver": "..."}` to a record's `resume_url`. The record becomes `approved` or `rejected`.

All three calls need the header `X-Recon-Secret: $N8N_SECRET`.

Tested on n8n 3.4.4 (Docker `n8nio/n8n:latest`), imported fresh from this file.

## Set up on n8n Cloud (about 10 minutes)

1. **Credential.** Overview → Create → Credential → **Header Auth**.
   - Credential name: `Recon secret` (exactly this)
   - Name: `X-Recon-Secret`
   - Value: `N8N_SECRET` from the team's `.env`. If it is empty, generate one with `openssl rand -hex 24` and put it in `.env`.
2. **Import.** Workflows → Create workflow → `...` menu (top right) → **Import from file** → `demo/n8n/recon-answers.workflow.json`. Save.
3. **Attach the credential.** Three nodes use it: **Submit answer**, **List answers** and **Wait for approval**. Open each one. If the credential field is empty or red, pick `Recon secret`. On **Wait for approval**, check that Authentication is **Header Auth**.
4. **Data table.** You do not need to create it. The two **Ensure table** nodes create `recon_answers` on the first call and reuse it after that. To create it by hand instead, go to Overview → Data tables → Create `recon_answers` with these string columns: `line_id, answer, conversation_id, status, resume_url, approver, received_at, decided_at`. Do not add an `id` column: `id` is reserved, and the row's built-in `id` is the record id.
5. **Publish.** Click **Publish** (top right). Production URLs (`/webhook/...`) work only on the published version. Test URLs (`/webhook-test/...`) are not used here. After any edit, click **Publish** again.

## URLs

| Call | Method | URL |
|---|---|---|
| Submit (ElevenLabs) | POST | `$N8N_BASE_URL/webhook/recon/submit-answer` |
| List (`recon approve`) | GET | `$N8N_BASE_URL/webhook/recon/answers` |
| Decide (`recon approve`) | POST | the record's `resume_url`, e.g. `https://<you>.app.n8n.cloud/webhook-waiting/123?signature=...` |

## Test with curl

```bash
cd demo && set -a && source .env && set +a   # N8N_BASE_URL, N8N_SECRET

# 1. Submit: replies at once with {"status":"recorded, pending approval","id":N}
curl -s -X POST "$N8N_BASE_URL/webhook/recon/submit-answer" \
  -H "X-Recon-Secret: $N8N_SECRET" -H 'Content-Type: application/json' \
  -d '{"line_id":"B014","answer":"Deposit for the March venue booking","conversation_id":"conv_test_1"}'

# 2. Without the header: HTTP 403 "Authorization data is wrong!"
curl -s -w '\nHTTP %{http_code}\n' -X POST "$N8N_BASE_URL/webhook/recon/submit-answer" \
  -H 'Content-Type: application/json' -d '{"line_id":"B014","answer":"x"}'

# 3. List: B014 is "pending" and has a resume_url
curl -s "$N8N_BASE_URL/webhook/recon/answers" -H "X-Recon-Secret: $N8N_SECRET"

# 4. Approve it: replies with the updated record
RESUME=$(curl -s "$N8N_BASE_URL/webhook/recon/answers" -H "X-Recon-Secret: $N8N_SECRET" \
  | python3 -c 'import json,sys; print([a for a in json.load(sys.stdin)["answers"] if a["status"]=="pending"][0]["resume_url"])')
curl -s -X POST "$RESUME" -H "X-Recon-Secret: $N8N_SECRET" -H 'Content-Type: application/json' \
  -d '{"decision":"approve","approver":"Musa"}'

# 5. List again: "status":"approved","approver":"Musa"
curl -s "$N8N_BASE_URL/webhook/recon/answers" -H "X-Recon-Secret: $N8N_SECRET"

# 6. Reject: submit another answer, then repeat step 4 with "decision":"reject"
```

## Record shape

```json
{"id": 1, "line_id": "B014", "answer": "...", "conversation_id": "conv_...",
 "status": "pending|approved|rejected|expired", "resume_url": "https://.../webhook-waiting/2?signature=...",
 "approver": "Musa", "received_at": "2026-12-04T20:02:22.811Z", "decided_at": "2026-12-04T20:02:23.045Z"}
```

`id` is a number (the Data Table row id). Timestamps are ISO 8601 UTC. `approver` and `decided_at` are `""` while the record is pending. The list endpoint returns `{"answers": [ ...records... ]}`.

## Responses

| Where | Code | Body |
|---|---|---|
| submit | 200 | `{"status":"recorded, pending approval","id":N}` |
| submit | 400 | `{"status":"error","error":"line_id and answer are required"}` (nothing is stored) |
| any call | 403 | `Authorization data is wrong!` (missing or wrong `X-Recon-Secret`) |
| list | 200 | `{"answers":[...]}` |
| decide | 200 | the updated record |
| decide | 400 | `{"status":"error","error":"decision must be \"approve\" or \"reject\"" \| "approver is required","still":"pending"}` (the record stays pending and the same `resume_url` still works) |
| decide | 404 | `{"status":"error","error":"record not found ..."}` (the row was deleted while it waited) |
| decide | 409 | `The execution "N" has finished already.` (already decided or expired) / `... is running already.` (retry in 1 s) |

## ElevenLabs tool `submit_answer`

- Type **Webhook**, method **POST**, URL `$N8N_BASE_URL/webhook/recon/submit-answer` (the real URL, not `/webhook-test/`).
- Header `X-Recon-Secret` set to the `N8N_SECRET` value. Store it as an ElevenLabs secret.
- JSON body parameters:
  - `line_id` (string, required): the bank line asked about, e.g. `B014`
  - `answer` (string, required): the colleague's explanation, in their words
  - `conversation_id` (string): use the dynamic variable `system__conversation_id`
- The reply arrives in about 0.1 s (ElevenLabs allows 20 s). Body: `{"status":"recorded, pending approval","id":N}`. The agent should say the answer was passed on for approval, not that the line is resolved.

## Known limits

- **Storage is a Data Table, not workflow static data.** Static data was tested first. It *is* saved when the submit execution pauses at the Wait node, so the list showed the pending record. But each execution writes back the whole object, so writes that overlap overwrite each other: 6 parallel submits left only 1 record. With the Data Table, 8 parallel submits and then 8 parallel decisions all kept their rows.
- **One waiting execution per answer.** On Cloud it shows as *Waiting* under Executions. Do not delete or stop it, or its `resume_url` stops working.
- **Waits last at most 1 day.** After that the record becomes `expired` and its `resume_url` returns 409. To change this, edit the **Wait for approval** node → Limit Wait Time, then publish again.
- **Waiting survives restarts.** Tested locally: submit, restart n8n, wait 70 s (over the 65 s point where n8n moves the wait to the database), then approve: it worked.
- **Concurrency.** Locally, with the production concurrency limit set to 2, 5 waiting answers did not block new submits or list calls, so waiting executions do not hold a slot. This was not checked on Cloud plan limits.
- **`resume_url` is signed (`?signature=...`) and also requires `X-Recon-Secret`.** `recon approve` must send the header on the decide call too.
- **After a 400 on decide**, the execution goes back to waiting. A call made in the same instant can get 409 "is running already". Retry after about 1 s.
- **Timeouts.** Submit replies before the wait starts, so it is well inside ElevenLabs' 20 s and Cloud's 100 s. Decide replies after one table update.
- **Importing twice** creates a second workflow with the same webhook paths, and publishing it fails with a webhook conflict. Delete or unpublish the old copy first.
- **Older n8n.** If the **Ensure table** nodes are unsupported on your version, they continue on error. In that case, create the table by hand (step 4).
