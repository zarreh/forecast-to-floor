import { describe, expect, it } from "vitest";

import { privacyNote } from "./privacy";

describe("privacy note", () => {
  it("says how long chats are kept and whether they are logged", () => {
    expect(privacyNote({ retention_days: 1, tracing: false })).toContain("Chats are deleted after 1 day without activity; don't share");
    expect(privacyNote({ retention_days: 30, tracing: true })).toContain("deleted after 30 days without activity and logged for debugging");
    expect(privacyNote({ retention_days: 0, tracing: false })).toContain("Chats are stored on the server;");
  });
  it("falls back to the source note before the server answers", () => {
    expect(privacyNote(undefined)).toBe("Answers come from tool calls on the project database; staffing costs are synthetic.");
  });
});
