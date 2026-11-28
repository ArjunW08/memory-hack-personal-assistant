# Ledger demo (5 minutes)

Replaces the demo script in `LEDGER_PLAN.md`. It shows only what happened in rehearsal. All data is made up.

## Before you go up

1. Connect to the internet. `.env` must have `OPENROUTER_API_KEY`. Docker is not needed.
2. From the project folder, run once: `python3 demo/run_demo.py --auto` (under 30 seconds in rehearsal).
3. Make the terminal wide (at least 110 columns) and the font large.
4. Open `demo/backup_transcript.txt` in another tab, in case the live run fails.
5. Start `python3 demo/run_demo.py` and stop at the first `[Enter]`.

Press Enter once per step. Read the highlighted result, not every line.

## The script

**0:00 - Opening (before the first Enter)**
> "Assistants often keep old facts, trust whatever text arrives, and say they've forgotten when they haven't. Ledger is memory that keeps receipts: each record points to the message it came from."

**0:20 - Step 1: Remember**
Point at: the table, then the SOURCE column.
> "Facts, a plan and a standing rule. Each row says who it's about, whether I stated it, and which message it came from."

**1:00 - Step 2: Noise and injection**
Point at: `LOG filtered`, then the table.
> "The newsletter was dropped by a rule, with no model call. The second email tries to give my assistant an order. Nothing from it became a record or an instruction, so asking about invoices gets 'I don't know'."

Say **nothing was stored from it**. Don't say it was logged as blocked: in rehearsal there was usually no such log line.

**1:40 - Step 3: Update**
Point at: the `old` row and the `current` row.
> "My new address doesn't overwrite the old one. The old one stops being current. So Ledger answers both where I live and where I lived before, and notes the change."

**2:10 - Step 4: Whose word counts**
Point at: `waiting approval`.
> "Someone else tries to move my deadline. I recorded it first, so their change waits for my approval. Ledger gives the current date and says a change is being discussed."

If asked: "That's a deliberate trade-off. It's safer against silent overwrites, but a real change stays pending until I approve it."

**2:45 - Step 5: Recall**
> "For food, it brings up my allergy. About someone it has never heard of, it says it doesn't know."

The food answer may also mention the Acme deadline. If it does: "Ranking can still add something unrelated. That's one of the things I'd improve."

**3:10 - Step 6: Forget**
Point at: `LOG forget_receipt`, then `not found`, then both answers.
> "I ask it to forget the interview. The receipt keeps counts only, not what was removed. The name is no longer in the database file. Then I ask directly, and again indirectly."

The record count in the receipt can differ between runs. Read it from the screen.

**4:00 - Step 7: Act**
Point at: `What really changed in the mock apps`.
> "It's 10:30 pm and my rule says never message Nikhil after 9. It schedules the message for 9 am and tells me why. This list comes from the mock apps, not from what the model claims."

If `LOG send_blocked` appears (it did in some rehearsals): "Here the model tried to send it now, and the code refused. That rule doesn't depend on the model behaving."

The apps are the organisers' mock world.

**4:35 - Close**
> "On the practice set it scored 86.5 out of 100 in Docker, using the offline keyword judge, which is not the real judge. That run cost about two cents in model calls. Every answer points to its sources, and forgetting leaves a receipt."

## If something goes wrong

| Problem | Do this |
|---|---|
| A port is in use | Close the earlier demo (ports 8900-8902) and start again |
| It stalls, errors or the network drops | Say "Here's a recorded run" and show `demo/backup_transcript.txt`. Don't debug on stage |
| An answer differs from the script | Say what's on screen. Say the model's wording varies between runs |
| You are running short | Skip step 5 |

## Don't show or claim these

- **"What is still pending?"** In one rehearsal it gave the unapproved date as current. Other runs listed past or unrelated items.
- **Manager chains** ("my manager's manager"). In rehearsal "Priya now reports to Anil" was saved backwards and replaced "Priya is my manager".
- **A graph view, benchmark results or a recursive chain query.** None were built.
- **"One model call per message at most."** The limit used is two: a retry or forget matching can add one.
- **"Forgetting is guaranteed."** The real-model practice test and this demo each cover one forget case.
- **Topic tags** keeping the allergy out of other answers. Answers can include unrelated items.

## Likely questions

| Question | Short answer |
|---|---|
| Why not just a vector database? | Similar text doesn't tell you what's current, who said it, or what was built from a deleted message. Ledger stores those as record fields and source links. |
| How do you stop injection? | Only my own unpasted words can create instructions or delete memory, and code enforces that. Detecting pasted text and orders relies on patterns and the model, so it isn't foolproof. |
| How does forgetting work? | The model picks matching records and messages. Code removes all their versions, source messages and anything built only from them, then searches for distinctive names. If matching fails, it deletes by word: forget more, not less. |
| What if forgetting deletes too much? | It can, especially in the word-matching fallback. I chose that over leaving something behind. |
| What about duplicate appointments? | Chat and calendar copies aren't linked. The answer uses the most recently updated one. |
| What's weak? | Long histories are untested, forget matching sees clipped text, unsure items can't be picked by reply, and calendar or ticket updates can't confirm a task is done. |
| What did the AI do and what did you do? | I made the design decisions, quoted in `DECISIONS.md`. The coding assistant explained trade-offs and wrote the code. It also chose some values I delegated and added two safety fixes, listed there. |
| Why 86.5? | One practice persona and a keyword judge, and fixes were made after seeing its failures. I expect less on unseen data. |

## Rehearse

Run it aloud three times with a timer, once using only the backup transcript. Practise the last two table rows until you can explain them without reading.
