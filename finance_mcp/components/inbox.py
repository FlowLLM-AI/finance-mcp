from ..data import content_revision
from ..data.models import utcnow
from .storage import atomic, child, exclusive, read


class InboxHook:
    def __init__(self, workspace):
        self.root = child(workspace, "inbox")

    async def deliver(self, event):
        path = child(self.root, content_revision(event.event_id) + ".json")
        with exclusive(self.root):
            if not path.exists():
                atomic(path, {"event": event.model_dump(mode="json"), "read": False})
        return {"event_id": event.event_id, "at": utcnow().isoformat()}

    def list(self, limit, unread, visible=None):
        items = []
        for p in sorted(self.root.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
            value = read(p)
            if value is None:
                continue
            if visible is not None and not visible(value["event"]["metadata"]):
                continue
            if not unread or not value["read"]:
                items.append(value)
            if len(items) >= limit:
                break
        return items

    def ack(self, event_id):
        path = child(self.root, content_revision(event_id) + ".json")
        with exclusive(self.root):
            item = read(path)
            if not item or item["event"]["event_id"] != event_id:
                return None
            if not item["read"]:
                atomic(path, dict(item, read=True))
            return item["event"]
