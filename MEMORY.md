# Ledger: memory that keeps receipts

Every message is logged, every record points to the messages it came from, and forgetting deletes both. Design: my build plan plus my answers during the build, quoted in `DECISIONS.md`.

## 1. What I store, and what I throw away
- **Logged:** every message, until forgotten. **Skipped without a model call:** marketing mail, and automated mail naming no known person or date. App changes (calendar, tickets, docs, reminders) are saved as structured state, also without a model call.
- **Extracted** (one model call): events, facts, instructions, routines, one-off exceptions, the user's past-tense activity, other people's requests, approvals, progress and forget requests.
- **Trust:** my chats and app actions are trusted, as are the assistant's actions. Another person's words are `quoted` under their name, never a fact about me. An assistant reply is context; it counts only if I accept it.
- **Injection:** only my own unpasted words create instructions or delete memory. Earlier messages help tell a request from an order. Orders from others or pasted text are logged for reporting, never followed. Code enforces who may instruct; spotting pasted text and orders relies on patterns and the model.

## 2. How it is stored
SQLite: `messages` (the log), `entities`, `facts`, `fact_sources` (which messages each record came from), `audit`. A record has kind (stated, inferred, quoted), status, record id, initial sender, who changed it, validity times and attributes. The plan's `summaries` table is unused. No embeddings or full-text index; the data is small and structured.

## 3. What happens at recall time
Records are ranked by words shared with the question, then newest. "Important" and "pending" questions put one **open-items list** first: open or overdue instructions, held changes, others' requests and important items. Old versions appear for past-tense questions. Facts and instructions are listed apart. One model call, kept under about 3,600 input tokens. The model says "I don't know" when lines don't support an answer. Evidence is the source messages of the lines it used.

## 4. How a fact changes
- A new version is added; the old one is kept as history. Answers give the current value plus one short clause about the change.
- **Initial sender rule:** whoever first recorded an item can change or cancel it. Anyone else's change is held until that sender approves; answers and job messages give the current value and say a change is under discussion.
- Same-name events with different times: the update is held and I'm asked which. Chat and calendar copies are not linked; the answer uses the latest one.
- **Instructions:** done needs my statement and an app event. An event alone counts after 30 seconds of message time. A statement alone leads to a question: is it enough? Overdue ones become undone unless I reschedule. Standing rules stay.

## 5. What a delete removes
A model call matches the request to records and messages and removes every strong match, including indirect ones. Code then removes all versions, their source messages and anything built only from them, then sweeps for distinctive names the model returned. Forgetting only a change restores the older version. The request itself is deleted. Rows are physically deleted (`secure_delete`); the receipt holds counts only. If matching fails, it deletes by any distinctive word: **forget more, not less**. Unsure items are offered back to me. I check with direct and indirect questions in testing; the per-message call budget leaves no room at runtime.

## 6. The agent
It gets all instructions, upcoming plans, routines and related records, then runs a tool loop with a fixed "enough information" checklist: which item, which instructions, its live state, and free time in calendar and memory. Code, not just the prompt, blocks: sends after a "don't message X after a time" rule (also read from my raw chat lines); bookings over plans missing from the calendar (30 min either side, 2 h if no end, travel from 3 h before to day's end); repeated writes; more than 8 writes. Cancelled items are marked; ambiguity means ask, not act. Replies end with a code-written list of writes that succeeded.

## 7. Cost
Latest Docker run: 100 model calls, 302k input tokens, $0.020. Messages: 41 calls for 43 messages (limit 2 each). Questions: 1 call, about 1,600 tokens (limit 4,000). Jobs: 4.9 calls, about 29k tokens (limit 12 calls, 60k).

**Result:** 86.5/100 in Docker; 86.2 average of three runs outside it. Practice persona, offline keyword judge, which is not the real judge. I tuned after seeing practice failures, so expect less on unseen data.

## 8. Tools I coded with
Claude Code with `claude-sonnet-5-5`. The design decisions are mine; the assistant explained trade-offs, wrote the code, and chose values where I delegated (buffers, sweep limit). It added two safety fixes: reading send-time limits from raw chat, and taking what a job request states as true. Runtime model: `deepseek/deepseek-v4.1-flash`. Sessions: `prompt_history/`.

## 9. With another day: known weaknesses
- **Manager updates can erase a correct fact.** `manager_of` doesn't fix who manages whom. In one demo rehearsal, "Priya now reports to Anil" was saved backwards and replaced "Priya is my manager". No chain query is built, so "my manager's manager" is unreliable.
- **"What is still pending?" is unreliable.** One rehearsal gave an unapproved date as current, against my approval rule. Others listed past or unrelated items.
- I tried fixing both and **dropped the fix**. It passed five targeted trials, but the dentist question was fully correct in 3 of 6 runs against 6 of 6 without it, twice giving the old time. One Docker run with it scored 80.9 (86.5 without). I didn't establish that the fix caused either drop.
- Forgetting was tested with the real model on one case. Matching sees clipped text and may not fit a long history; the word fallback may delete too much. Job logs aren't swept. Unsure items can't be picked by replying "the second one".
- No linking of chat and calendar records, and people are matched by name or handle only.
- Calendar and ticket updates can't confirm an instruction. The approval rule can leave a real change pending.
- Not built: graph view, full-text search over original messages. Untested: a long history, a fresh clone, running with no internet.
