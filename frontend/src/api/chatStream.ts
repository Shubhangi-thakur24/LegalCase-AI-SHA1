export function chatResponseError(status: number, body: string): Error {
  try {
    const parsed = JSON.parse(body);
    return new Error(parsed.detail || parsed.message || `Chat request failed (${status}). Please try again.`);
  } catch {
    return new Error(body || `Chat request failed (${status}). Please try again.`);
  }
}

export function parseChatCompletion(data: string, receivedContent: boolean) {
  let parsed: any = {};
  if (data && data !== "[DONE]") {
    try {
      parsed = JSON.parse(data);
    } catch {
      throw new Error("The AI stream returned an invalid completion event.");
    }
  }
  if (["error", "failed"].includes(String(parsed.status).toLowerCase())) {
    throw new Error(parsed.message || parsed.detail || "The AI request failed. Please try again.");
  }
  if (!receivedContent) throw new Error("The AI returned an empty response. Please try again.");
  return {
    metrics: parsed.metrics ?? parsed.metadata,
    suggestedQueries: Array.isArray(parsed.suggested_queries)
      ? parsed.suggested_queries
      : Array.isArray(parsed.metadata?.suggested_queries)
      ? parsed.metadata.suggested_queries
      : [],
  };
}
