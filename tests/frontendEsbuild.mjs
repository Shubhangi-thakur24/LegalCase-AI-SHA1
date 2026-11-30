import { createRequire } from "node:module";

const require = createRequire(new URL("../frontend/frontend/package.json", import.meta.url));
export const { transform } = require("esbuild");
