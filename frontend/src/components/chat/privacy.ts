/** The composer's footnote: where answers come from, and how long the conversation is kept. Pure, so tested. */
export function privacyNote(agent: { retention_days: number; tracing: boolean } | undefined): string {
  const base = "Answers come from tool calls on the project database; staffing costs are synthetic.";
  if (!agent) return base;
  const days = agent.retention_days;
  const kept = days > 0 ? `Chats are deleted after ${days === 1 ? "1 day" : `${days} days`} without activity` : "Chats are stored on the server";
  return `${base} ${kept}${agent.tracing ? " and logged for debugging" : ""}; don't share personal information.`;
}
