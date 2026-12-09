import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";
import { transform } from "./frontendEsbuild.mjs";

const source = await readFile(new URL("../frontend/src/utils/cameraSupport.ts", import.meta.url), "utf8");
const { code } = await transform(source, { loader: "ts", format: "esm", target: "node20" });
const { getCameraSupport, stopCameraStream } = await import(`data:text/javascript,${encodeURIComponent(code)}`);

test("requires a secure context and browser getUserMedia support before camera start", () => {
  assert.equal(getCameraSupport(true, true), "supported");
  assert.equal(getCameraSupport(false, true), "insecure");
  assert.equal(getCameraSupport(true, false), "unavailable");
});

test("stops every camera track when the capture view closes", () => {
  const stopped = [];
  stopCameraStream({
    getTracks: () => [
      { stop: () => stopped.push("video") },
      { stop: () => stopped.push("audio") },
    ],
  });

  assert.deepEqual(stopped, ["video", "audio"]);
  assert.doesNotThrow(() => stopCameraStream(null));
});
