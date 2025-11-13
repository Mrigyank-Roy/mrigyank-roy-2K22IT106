Boostly API – Test Cases

This document lists all test cases required to verify the core functionality of the Boostly API.

🚀 Prerequisites
1. Start the Server

Make sure the Flask server is running from your src/ directory:

python app.py


The server will run at:

http://127.0.0.1:5000

2. How to Use These Commands

You can run the provided cURL commands using:

Terminal – Paste each command into a new terminal window.

Postman –

Click Import → Raw Text

Paste any cURL command

Click Continue → Import

3. Test Data (Student IDs)
Name	ID
Alice	1
Bob	2
Charlie	3
✅ Test Suite
1. Setup – Create Students
Test Case 1.1 – Create Alice (ID 1)

Endpoint: POST /students

curl -X POST http://127.0.0.1:5000/students \
-H "Content-Type: application/json" \
-d '{"name": "Alice"}'


Expected: 201 Created with id: 1, sending_balance: 100.

Test Case 1.2 – Create Bob (ID 2)
curl -X POST http://127.0.0.1:5000/students \
-H "Content-Type: application/json" \
-d '{"name": "Bob"}'

Test Case 1.3 – Create Charlie (ID 3)
curl -X POST http://127.0.0.1:5000/students \
-H "Content-Type: application/json" \
-d '{"name": "Charlie"}'

2. Core Feature: Recognition
Test Case 2.1 – Successful Recognition

Alice (1) → Bob (2), amount = 50

curl -X POST http://127.0.0.1:5000/recognize \
-H "Content-Type: application/json" \
-d '{"sender_id": 1, "recipient_id": 2, "amount": 50, "message": "Great job on the project!"}'

Test Case 2.2 – Verify Balances After Recognition
Check Alice (ID 1)
curl http://127.0.0.1:5000/students/1

Check Bob (ID 2)
curl http://127.0.0.1:5000/students/2

Test Case 2.3 – [FAIL] Self-Recognition Not Allowed
curl -X POST http://127.0.0.1:5000/recognize \
-H "Content-Type: application/json" \
-d '{"sender_id": 1, "recipient_id": 1, "amount": 10}'


Expected:
400 — { "error": "Self-recognition is not allowed" }

Test Case 2.4 – [FAIL] Insufficient Sending Balance
curl -X POST http://127.0.0.1:5000/recognize \
-H "Content-Type: application/json" \
-d '{"sender_id": 1, "recipient_id": 2, "amount": 60}'

Test Case 2.5 – [FAIL] Monthly Sending Limit
Step 1: Valid 40-credit recognition
curl -X POST http://127.0.0.1:5000/recognize \
-H "Content-Type: application/json" \
-d '{"sender_id": 1, "recipient_id": 2, "amount": 40}'

Step 2: Try to send 20 more
curl -X POST http://127.0.0.1:5000/recognize \
-H "Content-Type: application/json" \
-d '{"sender_id": 1, "recipient_id": 2, "amount": 20}'


Expected:
400 insufficient balance error, or monthly limit exceeded if enough balance exists.

3. Core Feature: Endorsements
Test Case 3.1 – Successful Endorsement

Charlie (3) endorses Recognition ID 1:

curl -X POST http://127.0.0.1:5000/recognitions/1/endorse \
-H "Content-Type: application/json" \
-d '{"endorser_id": 3}'

Test Case 3.2 – Verify Endorsement Count
curl http://127.0.0.1:5000/students/2

Test Case 3.3 – [FAIL] Duplicate Endorsement
curl -X POST http://127.0.0.1:5000/recognitions/1/endorse \
-H "Content-Type: application/json" \
-d '{"endorser_id": 3}'


Expected:
409 Conflict — already endorsed.

4. Core Feature: Redemption
Test Case 4.1 – Successful Redemption

Bob redeems 70 credits:

curl -X POST http://127.0.0.1:5000/redeem \
-H "Content-Type: application/json" \
-d '{"student_id": 2, "amount_to_redeem": 70}'

Test Case 4.2 – [FAIL] Insufficient Redeemable Balance
curl -X POST http://127.0.0.1:5000/redeem \
-H "Content-Type: application/json" \
-d '{"student_id": 2, "amount_to_redeem": 30}'

5. Step-Up Challenge: Leaderboard
Test Case 5.1 – Full Leaderboard
curl http://127.0.0.1:5000/leaderboard

Test Case 5.2 – Leaderboard with Limit
curl "http://127.0.0.1:5000/leaderboard?limit=1"

6. Step-Up Challenge: Monthly Reset (Manual Test)
Test Case 6.1 – Reset & Carry-Forward Logic

Stop server (Ctrl+C)

Open boostly.db in SQLite DB Browser

Edit Alice’s last_reset to a previous month

Save changes

Restart server:

python app.py


Trigger check:

curl http://127.0.0.1:5000/students/1


Expected:

sending_balance = 100 + carried_forward

monthly_spent = 0

last_reset updated to today