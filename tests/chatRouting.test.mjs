import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transform } from "./frontendEsbuild.mjs";

const source = await readFile(new URL("../frontend/src/api/chatRoute.ts", import.meta.url), "utf8");
const { code } = await transform(source, { loader: "ts", format: "esm", target: "node20" });
const { caseChatStreamRoute } = await import(`data:text/javascript,${encodeURIComponent(code)}`);

test("private-safe case chat uses the case chat stream unless web research is explicit", () => {
  assert.equal(caseChatStreamRoute(undefined), "chat");
  assert.equal(caseChatStreamRoute("all"), "chat");
  assert.equal(caseChatStreamRoute("rag"), "chat");
  assert.equal(caseChatStreamRoute("graph"), "chat");
  assert.equal(caseChatStreamRoute("web"), "web-research");
});
