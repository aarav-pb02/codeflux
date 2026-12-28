# Agent communication

Agents communicate through a central SQLite-backed bus. A message is scoped to one project and carries an ID, sender, recipient or broadcast audience, message type, content, timestamp and optional correlation ID. Direct messages, broadcasts, questions, replies, progress and task handoffs use the same project membership rules.

```mermaid
sequenceDiagram
  participant A as Builder agent
  participant B as Message bus
  participant S as Scheduler
  participant R as Reviewer agent
  A->>B: Delegate task and send findings
  B->>S: Persist message/task relation
  S->>R: Run eligible review task
  R->>B: Reply with review result
  B->>A: Deliver correlated reply to inbox
  A->>A: Use the received result in a later turn
```

Project membership is checked at send and delivery boundaries. Agents cannot address another project's members. A recipient-specific delivery key and atomic inbox consumption prevent repeat delivery. Messages persist over restart; this is a local single-process bus, not distributed exactly-once delivery.

The provider-facing `AgentCommunication` interface supports sending, receiving, replies, timed requests and publishing concise context. Only relevant inbox entries and bounded shared context are supplied to a task. Full conversation history is not repeatedly copied into prompts. Project requirements, decisions, interface contracts and completed task summaries can be shared by relevance.

Progress notifications flow over the existing WebSocket channel. Public status and summaries are shown; private model reasoning and raw CLI event streams are not displayed or stored. User messages are attributed to `user`. Reply limits, message-size bounds and delegation limits prevent loops.

The simulated calculator demo actually routes a contract question and reply through the bus and checks that the dependent agent uses the returned contract. The Phase 5 real validation also proved a real Codex builder consumed a reviewer task's persisted message. A real Codex–Claude message exchange has not yet been validated because Claude is unauthenticated in the development environment.
