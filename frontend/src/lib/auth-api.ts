import { Platform } from "react-native";
import { t } from "@/i18n";

export type User = {
  id: string;
  email: string;
  nickname: string;
  email_verified_at: string;
  created_at: string;
};

export type Session = { access_token: string; refresh_token: string };
export type AuthResponse = Session & { user: User };

export const baseUrl = (
  process.env.EXPO_PUBLIC_API_URL ??
  (Platform.OS === "android"
    ? "http://10.0.2.2:8000/api/v1"
    : "http://localhost:8000/api/v1")
).replace(/\/$/, "");

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
    public code?: string,
  ) {
    super(message);
  }
}

const verificationErrorKeys = new Map<string, Parameters<typeof t>[0]>([
  ["verification_not_found", "auth.verificationUnavailable"],
  ["verification_expired", "auth.verificationExpired"],
  ["verification_attempts_exceeded", "auth.verificationAttemptsExceeded"],
  ["invalid_verification_code", "auth.verificationCodeInvalid"],
  ["verification_resend_cooldown", "auth.verificationResendCooldown"],
  ["email_not_verified", "auth.verificationRequired"],
]);

export async function request<T>(
  path: string,
  body?: object,
  token?: string,
  method?: "PATCH" | "DELETE",
  timeoutMs = 15000,
): Promise<T> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(`${baseUrl}${path}`, {
      method: method ?? (body ? "POST" : "GET"),
      headers: {
        ...(body ? { "Content-Type": "application/json" } : {}),
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: body ? JSON.stringify(body) : undefined,
      signal: controller.signal,
    });
    if (response.status === 204) return undefined as T;
    let data: {
      error?: { details?: unknown; message?: string; code?: string };
    };
    try {
      data = await response.json();
    } catch {
      throw new ApiError(
        response.status,
        `${t("common.requestFailed")} (${response.status})`,
      );
    }
    if (!response.ok) {
      const validationDetails = Array.isArray(data.error?.details)
        ? data.error.details
            .filter(
              (detail: { loc?: unknown; msg?: unknown }) =>
                Array.isArray(detail.loc) && typeof detail.msg === "string",
            )
            .map(
              (detail: { loc: unknown[]; msg: string }) =>
                `${detail.loc.slice(1).join(".")}: ${detail.msg}`,
            )
            .join("; ")
        : "";
      const code =
        typeof data.error?.code === "string" ? data.error.code : undefined;
      const key = code ? verificationErrorKeys.get(code) : undefined;
      const message = key
        ? t(key)
        : (data.error?.message ?? t("common.requestFailed"));
      throw new ApiError(
        response.status,
        validationDetails ? `${message} (${validationDetails})` : message,
        code,
      );
    }
    return data as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof Error && error.name === "AbortError") {
      throw new Error(t("api.timeout"));
    }
    throw new Error(t("api.connectionFailed"));
  } finally {
    clearTimeout(timeout);
  }
}

export const authApi = {
  sendPasswordResetCode: (email: string) =>
    request<{ message: string }>("/auth/password-reset/send-code", { email }),
  verifyPasswordResetCode: (email: string, code: string) =>
    request<{ reset_token: string }>("/auth/password-reset/verify", {
      email,
      code,
    }),
  completePasswordReset: (
    email: string,
    reset_token: string,
    password: string,
    password_confirmation: string,
  ) =>
    request<{ message: string }>("/auth/password-reset/complete", {
      email,
      reset_token,
      password,
      password_confirmation,
    }),
  signOut: (refresh_token: string) =>
    request<{ message: string }>("/auth/logout", { refresh_token }),
  sendCode: (email: string) =>
    request<{ message: string }>("/auth/email/send-code", { email }),
  verifyCode: (email: string, code: string) =>
    request<{ message: string }>("/auth/email/verify", { email, code }),
  signIn: (email: string, password: string) =>
    request<AuthResponse>("/auth/login", { email, password }),
  signUp: (email: string, nickname: string, password: string) =>
    request<AuthResponse>("/auth/signup", { email, nickname, password }),
  me: (token: string) => request<User>("/users/me", undefined, token),
  refresh: (refresh_token: string) =>
    request<{ access_token: string }>("/auth/refresh", { refresh_token }),
};
