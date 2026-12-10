import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import App from "./App";

test("T03 smoke (mock): App renders the app name", () => {
  render(<App />);
  expect(screen.getByRole("heading", { name: "FlowReader" })).toBeTruthy();
});
