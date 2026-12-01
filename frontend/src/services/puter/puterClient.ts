/**
 * Puter.js Client wrapper for optional in-browser AI preview.
 */

declare global {
  interface Window {
    puter?: {
      ai?: {
        chat: (prompt: string, options?: { model?: string; systemPrompt?: string }) => Promise<any>;
      };
    };
  }
}

export function isPuterAvailable(): boolean {
  return typeof window !== "undefined" && Boolean(window.puter?.ai?.chat);
}

export async function callPuterAI(
  prompt: string,
  options: { systemPrompt?: string; model?: string } = {}
): Promise<string> {
  if (!isPuterAvailable() || !window.puter?.ai) {
    throw new Error("Puter.js is not loaded or available in the current environment.");
  }

  const response = await window.puter.ai.chat(prompt, {
    model: options.model || "claude-3-5-sonnet",
    systemPrompt: options.systemPrompt,
  });

  if (typeof response === "string") {
    return response;
  }

  if (response && typeof response === "object") {
    if ("message" in response && typeof response.message === "object" && response.message?.content) {
      return String(response.message.content);
    }
    if ("text" in response && typeof response.text === "string") {
      return response.text;
    }
  }

  return String(response);
}
