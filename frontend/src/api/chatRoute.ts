export function caseChatStreamRoute(mode?: "all" | "rag" | "graph" | "web"): "chat" | "web-research" {
  return mode === "web" ? "web-research" : "chat";
}
