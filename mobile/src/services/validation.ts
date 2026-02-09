export function validateEmail(email: string) {
  if (!email) return "Email is required";
  const ok = /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email.trim());
  return ok ? null : "Invalid email";
}

export function validatePassword(password: string) {
  if (!password) return "Password is required";
  if (password.length < 8) return "Password must be at least 8 characters";
  return null;
}

export function validateRequired(value: string, label: string) {
  if (!value || value.trim().length === 0) return `${label} is required`;
  return null;
}

export function validatePositiveNumber(value: number, label: string) {
  if (Number.isNaN(value) || value <= 0) return `${label} must be positive`;
  return null;
}
