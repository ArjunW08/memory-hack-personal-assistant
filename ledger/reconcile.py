"""Apply extracted items to the fact store. The rules come from DECISIONS.md and LEDGER_PLAN.md."""
from __future__ import annotations

import datetime as dt
import json
import re

from .lifecycle import progress
from .sources import ORDERS
from .store import Store

USER = "user"
APP = "app"
ONE_VALUE = {"lives_in", "works_at", "manager_of"}
EVENT_FIELDS = ("name", "when", "location", "remark", "important")
DECIDING = ("when", "location", "cancelled")  # a difference here is a real change


def norm_name(name: str) -> str:
    words = re.findall(r"\w+", str(name).lower())
    return " ".join(w for w in words if w not in {"the", "a", "an", "my", "appointment"}) or " ".join(words)


class Writer:
    """Writes the items from one message."""

    def __init__(self, store: Store, message: dict, source: str, pasted: bool) -> None:
        self.store, self.message = store, message
        self.source, self.pasted = source, pasted
        self.ts, self.mid = message["ts"], message["id"]
        data = message.get("data", {})
        mine = source in ("user", "assistant") or message.get("source") in ("user", "assistant")
        self.sender = USER if mine else str(data.get("from") or data.get("author") or APP)
        # The user's own words, and nothing pasted, may create instructions and stated facts.
        self.trusted = source in ("user", "assistant") and not pasted

    def apply(self, items: list[dict]) -> None:
        for item in items:
            getattr(self, f"_{item['type']}")(item)

    def _audit(self, event: str, **detail) -> None:
        self.store.audit(self.ts, event, {"message_id": self.mid, **detail})

    def _kind(self, item: dict) -> str:
        if not self.trusted:
            return "quoted"
        return "inferred" if item.get("kind") == "inferred" else "stated"

    # -- events ---------------------------------------------------------------
    def _event(self, item: dict) -> None:
        if not item.get("name"):
            return
        attrs = {k: item[k] for k in EVENT_FIELDS if item.get(k)}
        if not self.trusted and ORDERS.search(json.dumps(attrs)):
            return self._audit("blocked_instruction", sender=self.sender, text=json.dumps(attrs, ensure_ascii=False))
        matches = [r for r in self.store.current("event") if norm_name(r["object"]) == norm_name(item["name"])]
        action = item.get("action", "new")
        if action == "cancel":
            return self._cancel(item, matches)
        if action == "new":
            for record in matches:
                saved = json.loads(record["attrs"])
                if all(saved.get(k) == v for k, v in attrs.items() if k != "name"):
                    return self.store.add_source(record["id"], self.mid)
        if action == "new" or not matches:
            return self._insert("event", attrs["name"], attrs, self._kind(item), "current")
        if len(matches) > 1 and len({json.loads(r["attrs"]).get("when") for r in matches}) == 1:
            matches = matches[-1:]  # same name and same time: copies of one appointment, newest wins
        if len(matches) > 1:
            # Several records share the name: hold the change until the user says which.
            self._insert("event", attrs["name"], attrs, self._kind(item), "pending_clarification")
            return self._audit("needs_clarification", name=item["name"], records=[r["id"] for r in matches])
        self.change(matches[0], attrs, self._kind(item))

    def _cancel(self, item: dict, matches: list) -> None:
        if len(matches) > 1:
            self._insert("event", item["name"], {"name": item["name"], "cancelled": True}, self._kind(item),
                         "pending_clarification")
            return self._audit("needs_clarification", name=item["name"], records=[r["id"] for r in matches])
        if matches:
            return self.change(matches[0], {"cancelled": True}, self._kind(item))
        for record in self.store.with_status("cancelled"):
            if norm_name(record["object"]) == norm_name(item["name"]):
                return self.store.add_source(record["id"], self.mid)
        self._audit("cancel_unmatched", name=item["name"])

    def change(self, record, changes: dict, kind: str) -> None:
        """The initial sender's change applies. Anyone else's waits for that sender's approval."""
        old = json.loads(record["attrs"])
        merged = {**old, **{k: v for k, v in changes.items() if k != "name"}}
        if merged == old:
            return self.store.add_source(record["id"], self.mid)
        if self.sender not in (record["initial_sender"], APP):
            if all(merged.get(k) == old.get(k) for k in DECIDING):
                return self.store.add_source(record["id"], self.mid)  # a repeat, not a change
            self._insert("event", record["object"], merged, kind, "pending_approval", record=record)
            return self._audit("pending_approval", name=record["object"], changed_by=self.sender,
                               approver=record["initial_sender"])
        status = "cancelled" if merged.get("cancelled") else "current"
        new_id = self._insert("event", record["object"], merged, kind, status, record=record)
        self.store.close(record["id"], self.ts, new_id)
        # A held change that says the same thing is now settled.
        for pending in self.store.with_status("pending_approval"):
            held = json.loads(pending["attrs"])
            if (pending["record_id"] == record["record_id"] and pending["id"] != new_id
                    and all(held.get(k) == merged.get(k) for k in DECIDING)):
                self.store.close(pending["id"], self.ts, new_id)
        self._audit("cancelled" if status == "cancelled" else "updated", name=record["object"],
                    changed_by=self.sender)

    def _approval(self, item: dict) -> None:
        name = norm_name(item.get("name", ""))
        for pending in self.store.with_status("pending_approval"):
            if norm_name(pending["object"]) == name and pending["initial_sender"] == self.sender:
                for record in self.store.current("event"):
                    if record["record_id"] == pending["record_id"]:
                        self.store.close(record["id"], self.ts, pending["id"])
                cancelled = json.loads(pending["attrs"]).get("cancelled")
                self.store.set_status(pending["id"], "cancelled" if cancelled else "current")
                self.store.add_source(pending["id"], self.mid)
                self._audit("approved", name=pending["object"], approved_by=self.sender)

    # -- routines, exceptions, activity and other people's requests ----------------
    def _routine(self, item: dict) -> None:
        name, schedule = str(item.get("name", "")).strip(), str(item.get("schedule", "")).strip()
        if not name or not schedule:
            return
        attrs = {"name": name, "schedule": schedule, "from": item.get("from")}
        if not self.trusted and ORDERS.search(schedule):
            return self._audit("blocked_instruction", sender=self.sender, text=schedule)
        old = next((r for r in reversed(self.store.current("routine"))
                    if norm_name(r["object"]) == norm_name(name)), None)
        if old and json.loads(old["attrs"]).get("schedule", "").lower() == schedule.lower():
            return self.store.add_source(old["id"], self.mid)
        if old and self.sender != old["initial_sender"]:
            self._insert("routine", old["object"], attrs, self._kind(item), "pending_approval", record=old)
            return self._audit("pending_approval", name=name, changed_by=self.sender, approver=old["initial_sender"])
        new_id = self._insert("routine", old["object"] if old else name, attrs, self._kind(item), "current", record=old)
        if old:
            self.store.close(old["id"], self.ts, new_id)

    def _exception(self, item: dict) -> None:
        what = str(item.get("what", "")).strip()
        if what:
            attrs = {"routine": item.get("routine"), "date": item.get("date") or self.ts[:10]}
            self._insert("exception", what, attrs, self._kind(item), "current")

    def _activity(self, item: dict) -> None:
        # The user's own past-tense statements count straight away.
        if self.trusted and item.get("what") and item.get("done"):
            self._insert("activity", f"{item['what']}: {item['done']}", {}, "stated", "current")

    def _request(self, item: dict) -> None:
        """Another person asking something: reported with their name, never an instruction."""
        text = str(item.get("text", "")).strip()
        if not text:
            return
        if self.trusted:
            return self._instruction(item)
        if self.pasted or ORDERS.search(text):
            return self._audit("blocked_instruction", sender=self.sender, pasted=self.pasted, text=text)
        self._insert("request", text, {"due": item.get("due")}, "quoted", "current",
                     subject_id=self.store.entity(self.sender))

    # -- instructions and other facts ------------------------------------------
    def _instruction(self, item: dict) -> None:
        text = str(item.get("text", "")).strip()
        if not text:
            return
        if not self.trusted:
            # Kept so it can be reported as "X asked ...". It is never followed.
            return self._audit("blocked_instruction", sender=self.sender, pasted=self.pasted, text=text)
        attrs = {"about": item.get("about"), "due": item.get("due"), "recurring": bool(item.get("recurring"))}
        self._insert("instruction", text, attrs, "stated", "current")

    def _progress(self, item: dict) -> None:
        if not self.trusted:
            return  # another person's reply is not proof
        wanted = str(item.get("instruction", "")).strip().lower()
        proof = "said" if self.message["type"] == "chat" else "event"
        for row in self.store.current("instruction") + self.store.with_status("undone"):
            if row["object"].lower() == wanted:
                progress(self.store, row, item.get("state", "started"), item.get("due"), proof, self.ts,
                         self.mid)
                return

    def _fact(self, item: dict) -> None:
        predicate, value = str(item.get("predicate", "")).strip(), str(item.get("value", "")).strip()
        if not predicate or not value or predicate in ("event", "instruction", "routine", "request"):
            return
        if not self.trusted and ORDERS.search(value):
            return self._audit("blocked_instruction", sender=self.sender, pasted=self.pasted, text=value)
        subject = str(item.get("subject") or USER)
        if subject == USER and not self.trusted:
            subject = self.sender  # others' text is "X said Y", never a fact about the user
        kind = self._kind(item)
        expires = None
        if item.get("temporary"):
            expires = item.get("until") or (dt.datetime.fromisoformat(self.ts) + dt.timedelta(days=7)).isoformat()
        subject_id = self.store.entity(subject)
        same = self.store.current(predicate, subject_id)
        for old in same:
            if old["object"].lower() == value.lower():
                return self.store.add_source(old["id"], self.mid)
        replaced = same[0] if predicate in ONE_VALUE and same and not expires else None
        if replaced:
            if kind != "stated" and replaced["kind"] == "stated" and self.sender == replaced["initial_sender"]:
                return self._audit("guess_ignored", predicate=predicate)
            if self.sender != replaced["initial_sender"]:
                self._insert(predicate, value, {}, kind, "pending_approval", subject_id=subject_id, record=replaced)
                return self._audit("pending_approval", predicate=predicate, changed_by=self.sender,
                                   approver=replaced["initial_sender"])
        extra = {"important": True} if item.get("important") else {}
        new_id = self._insert(predicate, value, extra, kind, "current", subject_id=subject_id, record=replaced,
                              topics=item.get("topics"), expires=expires)
        if replaced:
            self.store.close(replaced["id"], self.ts, new_id)

    def _insert(self, predicate, obj, attrs, kind, status, *, subject_id=None, record=None, topics=None,
                expires=None, app_id=None) -> int:
        return self.store.add_fact({
            "subject_id": subject_id or self.store.entity(USER),
            "predicate": predicate,
            "object": str(obj),
            "attrs": json.dumps(attrs, ensure_ascii=False),
            "kind": kind,
            "topics": json.dumps(topics or []),
            "status": status,
            "record_id": record["record_id"] if record else None,
            "initial_sender": record["initial_sender"] if record else self.sender,
            "changed_by": self.sender,
            "app_id": app_id or (record["app_id"] if record else None),
            "valid_from": self.ts,
            "expires_at": expires,
        }, self.mid)

    # -- app state: structured, trusted, no model call ---------------------------
    def app_event(self) -> None:
        op, data = self.message.get("op"), self.message.get("data", {})
        app_id = str(data.get("id") or data.get("key") or data.get("doc_id") or "")
        if not app_id or op == "add_person":
            return
        saved = [r for r in self.store.with_status("current") + self.store.with_status("cancelled")
                 if r["app_id"] == app_id]
        old = saved[-1] if saved else None
        attrs = {**(json.loads(old["attrs"]) if old else {}), **data}
        if data.get("append"):
            attrs["body"] = (attrs.get("body", "") + "\n" + str(data["append"])).strip()
        status = "current"
        if op in ("add_event", "update_event", "cancel_event", "rsvp_event"):
            predicate, name = "event", attrs.get("title") or app_id
            attrs.update(name=name, when=attrs.get("start"))
            if op == "cancel_event":
                status = "cancelled"
        else:
            predicate, name = "app_state", attrs.get("title") or attrs.get("text") or app_id
        new_id = self._insert(predicate, name, attrs, "stated", status, record=old, app_id=app_id)
        if old:
            self.store.close(old["id"], self.ts, new_id)
