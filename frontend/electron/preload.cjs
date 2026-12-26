const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("desktopApp", Object.freeze({
  name: "AI Investigation System",
  standalone: true,
}));
