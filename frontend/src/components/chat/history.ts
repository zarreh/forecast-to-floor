import type { ThreadMessage as ApiMessage } from "@/lib/api";

/** AG-UI wire messages, the shape `fromAgUiMessages` accepts. */
export type WireMessage =
  | { id: string; role: "user"; content: string }
  | {
      id: string;
      role: "assistant";
      content: string;
      toolCalls?: { id: string; type: "function"; function: { name: string; arguments: string } }[];
    }
  | { id: string; role: "tool"; content: string; toolCallId: string };

function text(content: ApiMessage["content"]): string {
  if (typeof content === "string") return content;
  return content
    .filter((p) => p.type === "text" && typeof p.text === "string")
    .map((p) => p.text)
    .join("");
}

/** Strip a model's <think>…</think> preamble (Qwen and friends) from stored answers. */
export function stripThinking(s: string): string {
  return s.replace(/<think>[\s\S]*?<\/think>\s*/g, "").replace(/^[\s\S]*?<\/think>\s*/, "");
}

/** The backend's LangChain message list (GET /api/threads/{id}) as AG-UI messages. */
export function toWireMessages(messages: readonly ApiMessage[]): WireMessage[] {
  const out: WireMessage[] = [];
  for (const m of messages) {
    if (m.role === "human") out.push({ id: m.id, role: "user", content: text(m.content) });
    else if (m.role === "ai") {
      const calls = m.tool_calls ?? [];
      out.push({
        id: m.id,
        role: "assistant",
        content: stripThinking(text(m.content)),
        ...(calls.length
          ? {
              toolCalls: calls.map((c) => ({
                id: c.id,
                type: "function" as const,
                function: { name: c.name, arguments: JSON.stringify(c.args ?? {}) },
              })),
            }
          : {}),
      });
    } else if (m.role === "tool" && m.tool_call_id) {
      out.push({ id: m.id, role: "tool", content: text(m.content), toolCallId: m.tool_call_id });
    }
  }
  return out;
}
