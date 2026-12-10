/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const apiProxy = { "/api": "http://127.0.0.1:8000" };
// DEC-106: 터널(Cloudflare quick tunnel) 주소만 Host로 추가 허용한다. true(모든 호스트)는 쓰지 않는다.
const tunnelHosts = [".trycloudflare.com"];

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: apiProxy,
    allowedHosts: tunnelHosts,
  },
  preview: {
    host: "127.0.0.1",
    port: 4173,
    strictPort: true,
    proxy: apiProxy,
    allowedHosts: tunnelHosts,
  },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
  },
});
