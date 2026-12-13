// Only public connection addresses from the configuration files go to Vite.
import { spawn, spawnSync } from "node:child_process"
import { existsSync, readFileSync } from "node:fs"
import { createServer } from "node:net"
import { createRequire } from "node:module"
import { dirname, join, resolve } from "node:path"
import { parseEnv } from "node:util"

const root = resolve(import.meta.dirname, "..")
const readEnv = (file) => parseEnv(readFileSync(join(root, file), "utf8"))
const config = { ...readEnv(".env"), ...(existsSync(join(root, ".env.local")) ? readEnv(".env.local") : {}), ...process.env }
const host = config.DEV_HOST
const names = ["ai", "api", "web"]
const ports = Object.fromEntries(names.map(name => [name, Number(config[`DEV_${name.toUpperCase()}_PORT`])]))
if (!host || Object.values(ports).some(port => !Number.isInteger(port) || port < 1 || port > 65535)
    || new Set(Object.values(ports)).size !== names.length) throw Error("Check DEV_HOST and three distinct DEV_*_PORT values in .env")
const args = process.argv.slice(2)
if (args.some(arg => arg !== "--check" && !names.includes(arg))) throw Error("Usage: npm run dev -- [ai|api|web] [--check]")
const chosen = names.filter(name => args.includes(name))
const services = chosen.length ? chosen : names
const windows = process.platform === "win32"
const pythonPath = windows ? "Scripts/python.exe" : "bin/python"
const python = join(root, ".venv", pythonPath)
const aiPython = join(root, "ai-service/.venv", pythonPath)
const requireWeb = createRequire(join(root, "frontend/package.json"))
const commands = services.map(name => {
  const address = `http://${host}:${ports[name]}`
  console.log(`[${name}] ${address}`)
  if (name === "web") {
    const vite = join(dirname(requireWeb.resolve("vite/package.json")), "bin/vite.js")
    return [process.execPath, [vite, "--host", host, "--port", String(ports.web), "--strictPort"], "frontend",
      { VITE_API_URL: `http://${host}:${ports.api}` }]
  }
  const exe = name === "ai" && existsSync(aiPython) ? aiPython : python
  if (!existsSync(exe)) throw Error(`Missing ${exe}; see docs/development.md`)
  return [exe, ["-X", "utf8", "-m", "uvicorn", "app.main:app", "--host", host, "--port", String(ports[name]), "--reload"],
    name === "ai" ? "ai-service" : "backend", name === "api" ? {
      AI_SERVICE_URL: `http://${host}:${ports.ai}`, FRONTEND_HOST: `http://${host}:${ports.web}`,
    } : {}]
})
if (args.includes("--check")) process.exit(0)
for (const name of services) {
  await new Promise((ok, fail) => {
    const server = createServer()
    server.once("error", fail)
    server.listen(ports[name], host, () => server.close(ok))
  })
}
if (!chosen.length) {
  const db = spawnSync("docker", ["compose", "-p", "sanguo-starter", "up", "-d", "--wait", "db"], { cwd: root, stdio: "inherit" })
  if (db.status !== 0) throw Error("Database startup failed. Check Docker Desktop.")
}
const children = new Set()
let stopping = false
function stop(code) {
  if (stopping) return
  stopping = true
  for (const child of children) {
    if (!child.pid || child.exitCode !== null) continue
    if (windows) {
      spawnSync("taskkill", ["/PID", String(child.pid), "/T", "/F"], { windowsHide: true, stdio: "ignore" })
    } else {
      try { process.kill(-child.pid, "SIGTERM") }
      catch (error) { if (error.code !== "ESRCH") throw error }
    }
  }
  process.exitCode = code
}
process.on("SIGINT", () => stop(0))
process.on("SIGTERM", () => stop(0))
for (const [exe, argv, folder, env] of commands) {
  const child = spawn(exe, argv, { cwd: join(root, folder), detached: !windows, stdio: "inherit", env: { ...process.env, ...env } })
  children.add(child)
  child.once("error", error => { console.error(error.message); stop(1) })
  child.once("exit", code => { children.delete(child); stop(code ?? 1) })
}
