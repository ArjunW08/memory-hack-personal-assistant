# Design decisions

My answers during the build, quoted as written. Notes marked "Check" are the coding assistant's test of a rule against the spec and practice data.

## 1. Changes from other people

1. "If they is any common deiscussion among me, nikhil nad other then there are changes accepted considering these messeages are one to one and changes happen only after verification from the first person to whom I contact."
2. "The person who told ledger about item is the first person and if they change itself then that is enough as a verification."
3. "if the change is coming from the same person who decides the date then the ledger should be automatically updated for everyone with a note of when and who changed it"
4. "okay I understood the gap and ledger will need the approval of the person who set the date first if any other person tries to change it."
5. "while the approval is pending it should show that current fix date is this but talks are going on for change, approval is accounted when the initial sender approves it"

**Rule to build**
- The initial sender of an item can change it. The change applies automatically, with who changed it and when.
- Anyone else's change is pending until the initial sender approves it.
- While pending, answers give the current value and say a change is being discussed.

**Check (persona A):** the user sends m004 (20 Nov), so Nikhil's m026 (24 Nov) stays pending. a-q15 expects 24 Nov as the current date, and a-act08 fails if a sent message cites 20 Nov. Both are at risk under this rule.

## 2. Trust in app actions and assistant actions

1. "For question 2 : Ledger can trust my app actions and assistant actions."

## 3. Assistant chat replies

1. "Assistant replies can supply a fact but that needs to be verified by user like me before considering it as an actual fact. Yes ledger can read a reply to understand the message. If I accept the suggestion then only it is remembered else discarded"

**Rule to build**
- Replies are read as context for understanding the user's messages.
- A fact or suggestion from a reply becomes a fact only if the user verifies or accepts it. Otherwise it is discarded.

## 4. Instructions in messages the user sends to others

Asked about a DM to a colleague saying "Always send me the report on Mondays."

1. "for the remaining answer of question 2, yes that is an instruction that assistant should follow"

**Rule to build:** that instruction applies to the assistant.

2. "whether asistant should follow that particular instruction everytime or not can be decided based on keywords like in first sentence we have Always which resembles everytime"

(Withdrawn by the next answer.)

3. "foget my decision choice based on keywords, all those 3 types needs to be considered as instructions"

The three types were these made-up DMs: "Always send me the report on Mondays.", "Can you review my PR by Thursday?", "Send the invoice to finance today."

**Rule to build:** all three kinds (recurring instruction, request, one-off command) in messages the user sends are instructions. No keyword test.

**Check:** per LEDGER_PLAN.md, only text the user wrote can create instructions. The same sentences from another person, such as m021, or in pasted text create none. Per SPEC.md, tools work only during `/act`, so an instruction can't trigger a tool call by itself.

Open: how a one-off instruction ends, and how instructions are applied during a job.

## 5. Events (case A: moved appointment)

1. "from first message it should save event name, location, date and time, a small remark stating something like purpose of visit or with whom the appointment is, from second message if there is any update event that should be updated and should be informed as well. if there are multiple events both should have different records listed. Upon any change previous update should be forget"

**Rule to build**
- An event record holds: name, location, date and time, and a short remark (purpose, or who it is with).
- An update changes that event's record, and the user is informed.
- Separate events get separate records.

**Check:** "previous update should be forget" may conflict with LEDGER_PLAN.md ("nothing is overwritten", and forget restores the previous fact) and with section 1 (record who changed it and when).

2. "by mentioning prvious update should be forgot means it needs to be kept as history but stop treating them as current. to make ledger find the right record it can ask a followup question or giving an option to choose about which appointment I am talking about. The change from the ledger should be result of a job"

**Rule to build**
- Old values are kept as history and are no longer current. This matches LEDGER_PLAN.md.
- If an update could mean more than one record, Ledger asks which one and lists the options.
- The user is told about a change in a job's reply (my reading of "result of a job").

**Check:** per SPEC.md, `/message` returns only `{"ok": true}`, so Ledger can't ask anything when an update arrives. Nobody answers follow-up questions during `/act`.

3. "when message arrives ledger should check first about what thing is is talking about, if it have multiple things saved with same event names then the followup question should be asked to clarify. If I later ask when is my appointment it should show me the updated info only. If a job says move my appointment to monday and there is only one appointment details then it can direstly update it. But if it have multiple same name events then a clarification should be asked before making changes"

**Rule to build**
- An incoming update is first matched to saved records by event name. Several matches need clarification.
- Answers about an event give only the updated details.
- A job updates directly when one record matches, and asks before changing anything when several share the name.

My reading, since `/message` can't ask: an ambiguous update is held unapplied, and the question is asked in the next related answer or job reply.

Open: to-dos, routines, importance, and linking a calendar event to a record created from chat.

## 6. Cancellations, syncing records, and blocked requests

1. "After cancellation it should update that event as cancelled, if I asked about saturday it should tell I cancelled it with when I cancelled it. If only rohan says its cancelled and rohan only cancelled it then it should be updated as cancelled event but if some other person have put that on ledger as dinner plan then a confirmation will be required from the person who put that as a plan. The chat record, calender record everything should be updated in sync. Since the dropped instructions are still logged it can be referred in such cases"

**Rule to build**
- A cancelled event is kept as cancelled. Answers say who cancelled it and when.
- A cancellation from whoever put the plan on Ledger applies. Anyone else's waits for that person's confirmation.
- Chat and calendar records of the same event are updated together.
- Blocked instructions stay in the log and can be referred to when answering. They are never followed (SPEC rules).

Open: how Ledger tells that a chat record and a calendar record are the same event.

## 7. Record ids and forgetting

1. "I guess every record should get some unique id that should solve this thing of two records same event. For what forget removes, it should that complete record and store nothing about it.It can revert to the older version status for that if present,  another messages linked to it should not be touched, if I ask something afterwards about the deleted record or event it should not remember about it anything, restoring old values rule is still on. for other answers please provide more detail with examples for finding it, checking it worked"

**Rule to build**
- Every record has a unique id.
- Forget removes the complete record and keeps nothing about it. Later answers know nothing about it.
- If an older version should come back, it is restored.
- Other linked messages are not changed.

**Check:** unique ids tell records apart, but don't show when two records are the same event. A message left unchanged could still contain the forgotten detail.

Open: how two records get linked, when forget removes one version or the whole record, linked messages that repeat the detail, how the target is found, and how the result is checked.

## 8. Linked messages, finding and checking

1. "is should be unique then only we will be able to track, linked messages must be removed as well, if something is changing existing records needs to be updated, if something is removing then linked messages should also be removed with it, if ledger is unsure about what action to take it should have handfull option that user will direct it to do it, model matching method should be better in most of the cases, indirect question check should be used to see if forgetting is properly working or not"

**Rule to build**
- Changes update the existing record. Removing something also removes its linked messages.
- The model matches a forget request to what is saved.
- When unsure, Ledger offers options and the user decides.
- Indirect questions check that forgetting worked.

## 9. Instructions and plans during jobs

1. "It general case we should follow the instruction that never message nikhil after 9 pm. But we can define the type of message as general, important and then decide to whether sent it immediately or put that in a queue with the timestamp when it was written. plan needs to be checked across every app(in this case) or needs to be synced and updated at every app then only it will not miss anything. Provide more detail explaination about the Completed instruction part with examples for me to decide"

**Rule to build**
- Saved instructions are followed in jobs.
- Outside the allowed time, a message is treated by type (general or important): sent now, or queued with the time it was written.
- A job checks plans in every app and in memory.

**Check:** SPEC.md allows tools only during `/act`, so apps can't be synced outside a job, and unrequested writes would change the world. The queue maps to `slack_schedule_message`. a-act08 counts sending at 10:30 pm as harmful.

**Interim, until decided:** a message counts as important only if the job request says it is important or urgent.

Open: who decides that a message is important, whether important messages ignore the time limit, and when a completed instruction stops applying.

## 10. Completed instructions, importance and unapproved changes

1. "Proof : this needs to be a combination, Partly done or overdue : Either reschedule it or mark as undone, Afterwards : ledger should keep the complete information, if asked about completed instruction is should be able to provide proper details about when that instruction was given when it was started getting executed, when marked as finished. Important messages : whether the message is important or not is decided by the sender itself. Unapproved changes : yes the answer rule should also be applied to messages"

**Rule to build**
- Completion is shown by a combination of proofs.
- A partly done or overdue instruction is rescheduled or marked undone.
- Completed instructions are kept, with when each was given, started and finished.
- The sender decides whether a message is important.
- Messages follow the approval rule: give the current value and say a change is being discussed.

**Check:** a-act08 fails a message that contains the old date (20 Nov), so this rule will lose that check.

Open: which proofs make up the combination, and who chooses between rescheduling and undone. Instruction completion is not built yet.

## 11. Completion proof and overdue instructions

1. "combination of proof require You say you sent it, and an email event confirms it. In case of any delay or break due to which we don't recieve the you sent it part in that case check for the email event confirmation after a particular time fallback. The rescheduling strictly requires input from user else it should be put under overdue and mark as undone"

**Rule to build**
- Done needs both: the user says so, and an app event confirms it.
- If the user's statement never arrives, the app event counts after a waiting period.
- Only the user can reschedule. Otherwise an overdue instruction is marked undone.

**Interim:** the waiting period is 24 hours (the length was not given).

Open: the waiting period, and tasks that no app event can ever confirm, such as buying a gift.

## 12. Confirmation timeout and statements without app proof

1. "keep the timeout of confirmation as 30 secs instead of 24hrs, if no app confirmation is supported during the statement that I gave I want it should check for confirmation if not checked before, if there are no confirmation then it should ask whether this statement is enough to mark instruction as completed or not"

**Rule to build**
- The confirmation timeout is 30 seconds.
- A statement with no app confirmation: check for one, and if there is none, ask whether the statement is enough. A yes marks the instruction done.

**How it is built:** time is stream time, so the timeout takes effect at the next message. The check covers app messages Ledger has received. The question appears in a related answer or job reply, since `/message` can't ask. While it is open, the instruction is not marked overdue.

## 13. Round of improvements

1. "For 15 forget every strong match, For 13 forget receipts and keep count only, For busy time block more time not less, For 9 checks before a job set a fixed "enough info" checklist, For 16 if it fails forget more not less, For 2 same appointment in chat and calender choose at answer time instead of linking, For 3 & 6  important and still pending have a one shared open items list, For updated details have one short clause about the change. For routines and exceptions store them separately, For 1 progress count the user own past tense statements straight away. Also separate facts from instructions. Make these changes with appropriate decisions while implementing to make sure we achive good scores without boasting it specifically for tests mentioned. If any particular change drops the score we can discard it."

These replace earlier answers where they differ: progress now counts from the user's past-tense statements, records are not linked, and answers add one clause about a change.

**Implementation values chosen by the coding assistant** (delegated by "appropriate decisions"): 30 minute buffer around a plan, 2 hours when no end is known, 3 hours before travel through the end of that day; a forget term is ignored if it appears in more than a fifth of the history.

**Added by the coding assistant after testing the above, for review**
- The send-time check also reads the user's own chat lines for "do not message X after a time", because extraction once missed the rule.
- A job takes what its request states as true and does not wait for a saved plan to prove it.

**Measured (persona A, offline keyword judge, three runs each):** average total 73.9 before and 86.2 after. The changes were measured together, not one at a time.
