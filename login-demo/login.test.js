import { describe, it, expect } from "vitest";
import { login } from "./auth.js";

describe("login", () => {
  it("returns 200 for valid credentials regardless of email case", () => {
    const res = login("Alice@example.com", "secret123");
    expect(res.status).toBe(200);
  });

  it("returns 401 for wrong password", () => {
    const res = login("alice@example.com", "wrong");
    expect(res.status).toBe(401);
  });
});