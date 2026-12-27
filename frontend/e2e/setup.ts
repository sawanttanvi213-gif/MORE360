import { execFileSync } from "node:child_process";
import path from "node:path";
import { test as setup } from "@playwright/test";

setup("rebuild the demonstration workspace", () => {
  if (process.env.E2E_SKIP_SEED) return;
  const backend = path.resolve(__dirname, "../../backend");
  execFileSync(process.env.E2E_PYTHON ?? path.join(backend, ".venv/bin/python"), ["-m", "app.cli", "seed", "--reset", "--all-departments"], { cwd: backend, stdio: "inherit" });
});
