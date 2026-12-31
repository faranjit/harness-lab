const USERS = {
  "alice@example.com": "secret123",
};

export function login(email, password) {
  const normalized = email.trim().toLowerCase();   
  if (USERS[normalized] !== password) {
        return { status: 401 };
  }
  return { status: 200, token: "tok_abc123" };
}