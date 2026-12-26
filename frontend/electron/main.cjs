const { app, BrowserWindow, session, dialog } = require("electron");
const { spawn, spawnSync } = require("child_process");
const path = require("path");
const fs = require("fs");
const net = require("net");

const DB_PORT = 55440;
const APP_DATA = path.join(process.env.LOCALAPPDATA, "AIInvestigationSystem");
const DATA_DIR = path.join(APP_DATA, "postgres-data");
const SECRET_FILE = path.join(APP_DATA, "database-password.dpapi");
const LOG_DIR = path.join(APP_DATA, "logs");
const STARTUP_LOG = path.join(LOG_DIR, "startup.log");
const BACKEND_LOG = path.join(LOG_DIR, "backend.log");

const RESOURCES = process.resourcesPath;
const PG_BIN = path.join(RESOURCES, "standalone", "postgresql", "bin");
const PG_CTL = path.join(PG_BIN, "pg_ctl.exe");
const BACKEND = path.join(RESOURCES, "backend", "AIInvestigationBackend.exe");
const FRONTEND = path.join(RESOURCES, "frontend");
const PROVISIONER = path.join(RESOURCES, "scripts", "provision_database.ps1");

let backendProcess = null;
let mainWindow = null;
let quitting = false;
let cleanupStarted = false;

app.setAppUserModelId("com.aiinvestigation.system");

function log(message) {
  fs.appendFileSync(
    STARTUP_LOG,
    `${new Date().toISOString()} ${message}\n`
  );
}

function runFile(file, args, options = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(file, args, {
      windowsHide: true,
      ...options,
    });

    let stderr = "";

    child.stderr?.on("data", data => {
      stderr += data.toString();
    });

    child.on("error", reject);

    child.on("exit", code => {
      if (code === 0) resolve();
      else reject(new Error(
        `${path.basename(file)} failed (${code}): ${stderr}`
      ));
    });
  });
}

function getFreePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();

    server.once("error", reject);

    server.listen(0, "127.0.0.1", () => {
      const port = server.address().port;
      server.close(error => {
        if (error) reject(error);
        else resolve(port);
      });
    });
  });
}

async function waitForBackend(port, timeoutMs = 45000) {
  const started = Date.now();

  while (Date.now() - started < timeoutMs) {
    if (!backendProcess || backendProcess.exitCode !== null) {
      throw new Error(
        "Backend exited before becoming ready. Check backend.log."
      );
    }

    try {
      const response = await fetch(
        `http://127.0.0.1:${port}/health`
      );

      if (response.ok) {
        const result = await response.json();

        if (result.status === "ok") {
          log("Backend health check passed.");
          return;
        }
      }
    } catch (_) {
      // Backend is still starting.
    }

    await new Promise(resolve => setTimeout(resolve, 500));
  }

  throw new Error(
    "Backend did not become ready within 45 seconds. Check backend.log."
  );
}

function decryptDatabasePassword() {
  log("Decrypting local database credentials.");

  const script = [
    "$secure = ConvertTo-SecureString (Get-Content -Raw -LiteralPath $env:AI_INVESTIGATION_SECRET_FILE)",
    "$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)",
    "try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }",
    "finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }",
  ].join("\n");

  const result = spawnSync(
    "powershell.exe",
    ["-NoProfile", "-NonInteractive", "-Command", script],
    {
      encoding: "utf8",
      windowsHide: true,
      env: {
        ...process.env,
        AI_INVESTIGATION_SECRET_FILE: SECRET_FILE,
      },
    }
  );

  if (result.status !== 0 || !result.stdout.trim()) {
    log(`Credential decryption failed: ${result.stderr || "No output"}`);
    throw new Error("Could not decrypt the local database credentials.");
  }

  log("Database credentials decrypted successfully.");
  return result.stdout.trim();
}

async function provisionIfNeeded() {
  if (fs.existsSync(DATA_DIR) && fs.existsSync(SECRET_FILE)) {
    log("Existing private database detected.");
    return;
  }

  if (fs.existsSync(DATA_DIR) || fs.existsSync(SECRET_FILE)) {
    throw new Error(
      "Incomplete database setup detected. Existing data was preserved; manual recovery is required."
    );
  }

  if (!fs.existsSync(PROVISIONER)) {
    throw new Error("Database setup files are missing.");
  }

  log("Provisioning a new private database.");

  await runFile("powershell.exe", [
    "-NoProfile",
    "-NonInteractive",
    "-ExecutionPolicy",
    "Bypass",
    "-File",
    PROVISIONER,
  ]);

  log("Database provisioning completed.");
}

async function startPostgres() {
  log("Checking private PostgreSQL status.");

  const status = spawnSync(PG_CTL, ["-D", DATA_DIR, "status"], {
    windowsHide: true,
    encoding: "utf8",
  });

  if (status.status === 0) {
    log("Private PostgreSQL is already running.");
    return;
  }

  log("Starting private PostgreSQL.");

  await runFile(PG_CTL, [
    "-D", DATA_DIR,
    "-l", path.join(LOG_DIR, "postgres.log"),
    "-o", `-h 127.0.0.1 -p ${DB_PORT}`,
    "-w", "-t", "60",
    "start",
  ]);

  log("Private PostgreSQL started successfully.");
}

async function startBackend(port) {
  log(`Preparing backend on local port ${port}.`);

  const password = decryptDatabasePassword();

  const databaseUrl =
    `postgresql+psycopg://investigation_app:${encodeURIComponent(password)}` +
    `@127.0.0.1:${DB_PORT}/investigation_db`;

  const backendLog = fs.createWriteStream(BACKEND_LOG, {
    flags: "a",
  });

  log("Launching packaged backend executable.");

  backendProcess = spawn(BACKEND, [], {
    cwd: path.dirname(BACKEND),
    windowsHide: true,
    stdio: ["ignore", "pipe", "pipe"],
    env: {
      ...process.env,
      AI_INVESTIGATION_DATABASE_URL: databaseUrl,
      AI_INVESTIGATION_PORT: String(port),
      AI_INVESTIGATION_STANDALONE: "1",
      AI_INVESTIGATION_EVIDENCE_DIR: path.join(APP_DATA, "evidence"),
      AI_INVESTIGATION_FRONTEND_DIR: FRONTEND,
    },
  });

  backendProcess.stdout.on("data", data => {
    backendLog.write(data);
  });

  backendProcess.stderr.on("data", data => {
    backendLog.write(data);
  });

  backendProcess.on("error", error => {
    log(`Backend process error: ${error.message}`);
    backendLog.write(`\nProcess error: ${error.stack || error.message}\n`);
  });

  backendProcess.on("exit", (code, signal) => {
    log(`Backend process exited. Code: ${code}, signal: ${signal}`);
  });

  await waitForBackend(port);

  backendLog.end();
  log("Backend is ready.");
}

async function createWindow(port) {
  log("Creating desktop application window.");

  session.defaultSession.webRequest.onHeadersReceived(
    (details, callback) => {
      callback({
        responseHeaders: {
          ...details.responseHeaders,
          "Content-Security-Policy": [
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'"
          ],
        },
      });
    }
  );

  mainWindow = new BrowserWindow({
    width: 1450,
    height: 900,
    minWidth: 1050,
    minHeight: 700,
    show: false,
    autoHideMenuBar: true,
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      devTools: false,
    },
  });

  mainWindow.webContents.setWindowOpenHandler(() => ({
    action: "deny",
  }));

  mainWindow.webContents.on("will-navigate", (event, url) => {
    if (url !== `http://127.0.0.1:${port}/`) {
      event.preventDefault();
    }
  });

  mainWindow.webContents.on("did-fail-load", (_event, code, description) => {
    log(`Window load failed: ${code} ${description}`);
  });

  mainWindow.webContents.on("render-process-gone", (_event, details) => {
    log(`Renderer process ended: ${JSON.stringify(details)}`);
  });

  await mainWindow.loadURL(`http://127.0.0.1:${port}/`);

  mainWindow.show();
  log("Desktop dashboard window displayed.");
}

async function startApplication() {
  fs.mkdirSync(LOG_DIR, { recursive: true });

  log("========================================");
  log("AI Investigation System startup beginning.");

  if (!fs.existsSync(PG_CTL)) {
    throw new Error("Bundled PostgreSQL files are missing.");
  }

  if (!fs.existsSync(BACKEND)) {
    throw new Error("Packaged backend executable is missing.");
  }

  if (!fs.existsSync(FRONTEND)) {
    throw new Error("Packaged frontend directory is missing.");
  }

  await provisionIfNeeded();
  await startPostgres();

  const port = await getFreePort();
  log(`Selected local application port ${port}.`);

  await startBackend(port);
  await createWindow(port);

  log("Application startup completed successfully.");
}

async function shutdown() {
  if (cleanupStarted) return;
  cleanupStarted = true;

  log("Application shutdown beginning.");

  if (backendProcess && backendProcess.exitCode === null) {
    backendProcess.kill();

    await new Promise(resolve => {
      if (backendProcess.exitCode !== null) {
        resolve();
        return;
      }

      backendProcess.once("exit", resolve);
      setTimeout(resolve, 5000);
    });
  }

  if (fs.existsSync(DATA_DIR)) {
    try {
      log("Stopping private PostgreSQL.");
      await runFile(PG_CTL, [
        "-D", DATA_DIR,
        "-m", "fast",
        "-w", "stop",
      ]);
      log("Private PostgreSQL stopped.");
    } catch (error) {
      log(`PostgreSQL shutdown warning: ${error.message}`);
    }
  }

  log("Application shutdown completed.");
}

app.on("before-quit", event => {
  if (!quitting) {
    event.preventDefault();
    quitting = true;
    shutdown().finally(() => app.quit());
  }
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") app.quit();
});

const hasLock = app.requestSingleInstanceLock();

if (!hasLock) {
  app.quit();
} else {
  app.whenReady().then(startApplication).catch(async error => {
    fs.mkdirSync(LOG_DIR, { recursive: true });

    log(`STARTUP FAILURE: ${error.stack || error.message}`);

    dialog.showErrorBox(
      "AI Investigation System",
      `${error.message}\n\nSee startup.log and backend.log in:\n${LOG_DIR}`
    );

    await shutdown();
    app.quit();
  });
}


