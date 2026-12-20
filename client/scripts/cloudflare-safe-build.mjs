import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";

// Cloudflare Pages injects NODE_OPTIONS=--use-openssl-ca. SvelteKit's compile
// step starts a Worker, and Node rejects that flag in a worker's NODE_OPTIONS.
const blocked = new Set(["--use-openssl-ca", "--use-system-ca"]);
const cleaned = (process.env.NODE_OPTIONS || "")
  .split(/\s+/)
  .filter((flag) => flag && !blocked.has(flag))
  .join(" ");

const env = { ...process.env, NODE_OPTIONS: cleaned };
const systemCerts = "/etc/ssl/certs/ca-certificates.crt";
if (!env.NODE_EXTRA_CA_CERTS && existsSync(systemCerts)) {
  env.NODE_EXTRA_CA_CERTS = systemCerts;
}

const result = spawnSync("npx", ["vite", "build"], {
  stdio: "inherit",
  env,
  shell: process.platform === "win32",
});

process.exit(result.status ?? 1);
