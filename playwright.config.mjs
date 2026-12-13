// sharakussonne Lite in the browsers of phones: an iPhone's Safari (WebKit) and an Android phone's Chrome.
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "web/tests",
  timeout: 180_000,
  use: { baseURL: "http://localhost:8791" },
  webServer: { command: "python3 -m http.server 8791", url: "http://localhost:8791/web/index.html", reuseExistingServer: true },
  projects: [
    { name: "iPhone (Safari)", use: { ...devices["iPhone 13"] } },
    { name: "Android (Chrome)", use: { ...devices["Pixel 7"] } },
  ],
});
