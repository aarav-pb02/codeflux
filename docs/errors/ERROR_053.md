# CLI worker stdin shutdown

**Status:** Fixed application defect.

## Recorded symptom or finding

A focused Windows process test failed at Python interpreter shutdown because a daemon thread held the buffered stdin lock.

## Resolution

The parent-EOF watcher uses os.read on the descriptor, avoiding Python buffered-reader shutdown locking. Windows Job containment remains enforced before launching children.

## Verification

Offline process tests and actual Codex collaboration/cancellation/disconnect/restart requests completed without the shutdown failure.
