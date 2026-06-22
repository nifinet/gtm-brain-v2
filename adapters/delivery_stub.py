"""A fake delivery engine so you can watch the brain work before it sends anything.

In production this is Overloop AI: the drafted message becomes the next step in a
multichannel sequence (email + LinkedIn), and Overloop handles sending, timing,
and follow-ups. The only contract is `send(draft, dry_run) -> send_id`.

In --dry-run mode (the default) this just prints. Wire Overloop (push the draft
into a campaign as the next step) and pass dry_run=False from run.py to send.
"""

import time


class OverloopDelivery:
    def send(self, draft, dry_run: bool = True) -> str:
        send_id = f"overloop-{int(time.time()*1000)}"
        header = "DRAFT (dry run, nothing queued)" if dry_run else "QUEUED -> Overloop sequence"
        print(f"\n--- {header} -> {draft.account} / {draft.contact or 'unknown contact'} ---")
        print(f"play:    {draft.play}  (prompt {draft.prompt_variant})")
        print(f"subject: {draft.subject}")
        print(draft.body)
        print(f"send_id: {send_id}")
        return send_id
