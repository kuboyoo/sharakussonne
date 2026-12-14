// sharakussonne Lite in the browsers of phones (an iPhone's Safari, an Android phone's Chrome) and of desktops
// (Chrome, Edge, Firefox, Safari). Safari is its engine WebKit; Brave and Opera have the engine of Chrome.
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "web/tests",
  timeout: 180_000,
  use: { baseURL: "http://localhost:8791" },
  webServer: { command: "python3 -m http.server 8791", url: "http://localhost:8791/web/index.html", reuseExistingServer: true },
  projects: [
    { name: "iPhone (Safari)", use: { ...devices["iPhone 13"] } },
    { name: "Android (Chrome)", use: { ...devices["Pixel 7"] } },
    { name: "Chrome", use: { ...devices["Desktop Chrome"], channel: "chrome" } },
    { name: "Edge", use: { ...devices["Desktop Edge"], channel: "msedge" } },
    { name: "Firefox", use: { ...devices["Desktop Firefox"] } },
    { name: "Safari", use: { ...devices["Desktop Safari"] } },
  ],
});
