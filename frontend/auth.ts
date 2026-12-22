import NextAuth, { CredentialsSignin } from "next-auth";
import Credentials from "next-auth/providers/credentials";
import type { AccountStatus, UserRole } from "@/lib/rbac";
import { getAuthBaseUrl, getFastApiUrl, isHosted } from "@/lib/api-config";

const FASTAPI_URL = getFastApiUrl();

class CustomAuthError extends CredentialsSignin {
  constructor(code: string) {
    super();
    this.code = code;
  }
}

interface FastApiLoginResponse {
  access_token: string;
  token_type: string;
  user: {
    id: string;
    email: string;
    full_name: string;
    roles: UserRole[];
    primary_role: UserRole | null;
    status: AccountStatus;
    department_id?: string | null;
    department_name?: string | null;
    group_id?: string | null;
    group_name?: string | null;
  };
}

function allowedOrigins(baseUrl: string): Set<string> {
  const origins = new Set<string>();
  const hosted = isHosted();
  for (const raw of [baseUrl, getAuthBaseUrl(baseUrl), process.env.AUTH_URL, "http://localhost:3000", "https://prakalp-delta.vercel.app"]) {
    if (!raw) continue;
    if (hosted && raw.includes("localhost")) continue;
    try {
      origins.add(new URL(raw).origin);
    } catch {}
  }
  return origins;
}

function safeRedirectUrl(value: string | null | undefined, baseUrl: string) {
  const resolvedBase = getAuthBaseUrl(baseUrl);
  if (!value) return `${resolvedBase}/dashboard`;
  if (value.startsWith("/") && !value.startsWith("//")) return `${resolvedBase}${value}`;
  try {
    const target = new URL(value);
    if (isHosted() && target.origin.includes("localhost")) {
      return `${resolvedBase}${target.pathname}${target.search}${target.hash}`;
    }
    if (allowedOrigins(resolvedBase).has(target.origin)) return target.toString();
  } catch {}
  return `${resolvedBase}/dashboard`;
}

export const { handlers, auth, signIn, signOut } = NextAuth({
  trustHost: true,
  session: { strategy: "jwt", maxAge: 60 * 60 * 24 },
  pages: { signIn: "/sign-in" },
  providers: [
    Credentials({
      name: "Prakalp Credentials",
      credentials: {
        email: { label: "Email", type: "email" },
        password: { label: "Password", type: "password" },
        role: { label: "Role", type: "text" },
        otp_code: { label: "OTP", type: "text" },
      },
      async authorize(credentials) {
        const email = typeof credentials?.email === "string" ? credentials.email.trim() : "";
        const password = typeof credentials?.password === "string" ? credentials.password : "";
        const selectedRole = typeof credentials?.role === "string" && credentials.role.trim() ? (credentials.role.trim() as UserRole) : null;
        const otpCode = typeof credentials?.otp_code === "string" && credentials.otp_code.trim() ? credentials.otp_code.trim() : null;
        if (!email || !password) throw new CustomAuthError("Email and password are required.");

        const loginBody = JSON.stringify({
          email,
          password,
          selected_role: selectedRole,
          require_role_choice: !selectedRole,
          otp_code: otpCode,
          require_2fa: true,
        });
        let response: Response | undefined;
        let lastError: unknown;
        for (let attempt = 0; attempt < 2; attempt++) {
          try {
            response = await fetch(`${FASTAPI_URL}/api/v1/auth/login`, {
              method: "POST",
              headers: { "Content-Type": "application/json" },
              body: loginBody,
              cache: "no-store",
              signal: AbortSignal.timeout(25000),
            });
            break;
          } catch (err) {
            lastError = err;
            if (attempt === 0) await new Promise((r) => setTimeout(r, 1500));
          }
        }
        if (!response) {
          console.error("[auth] FastAPI login failed", FASTAPI_URL, lastError);
          throw new CustomAuthError(`Authentication server is unreachable at ${FASTAPI_URL}. Check FASTAPI_URL / backend deployment.`);
        }

        if (!response.ok) {
          let detail = "Invalid email or password.";
          try {
            const errBody = (await response.json()) as {
              detail?: string | { code?: string; message?: string; roles?: string[]; dev_otp?: string | null };
            };
            if (typeof errBody.detail === "string") {
              detail = errBody.detail;
            } else if (errBody.detail && typeof errBody.detail === "object") {
              if (errBody.detail.code === "ROLE_SELECTION_REQUIRED" && Array.isArray(errBody.detail.roles)) {
                detail = `ROLE_SELECTION_REQUIRED:${errBody.detail.roles.join(",")}`;
              } else if (errBody.detail.code === "EMAIL_OTP_REQUIRED") {
                detail = `EMAIL_OTP_REQUIRED:${errBody.detail.dev_otp ?? ""}`;
              } else if (errBody.detail.message) {
                detail = errBody.detail.message;
              }
            }
          } catch {}
          throw new CustomAuthError(detail);
        }

        const data = (await response.json()) as FastApiLoginResponse;
        const availableRoles = data.user.roles ?? (data.user.primary_role ? [data.user.primary_role] : ["STUDENT"]);
        let primary: UserRole;
        if (selectedRole) {
          if (!availableRoles.includes(selectedRole)) {
            throw new CustomAuthError("You do not have access to the selected role.");
          }
          primary = selectedRole;
        } else {
          primary = data.user.primary_role ?? availableRoles[0] ?? "STUDENT";
        }
        return {
          id: data.user.id,
          email: data.user.email,
          name: data.user.full_name,
          role: primary,
          roles: availableRoles,
          status: data.user.status,
          accessToken: data.access_token,
          departmentId: data.user.department_id ?? null,
          department: data.user.department_name ?? null,
          groupId: data.user.group_id ?? null,
          groupName: data.user.group_name ?? null,
        };
      },
    }),
  ],
  callbacks: {
    async redirect({ url, baseUrl }) {
      return safeRedirectUrl(url, baseUrl);
    },
    async jwt({ token, user, trigger, session }) {
      if (user) {
        token.id = user.id;
        token.role = user.role;
        token.roles = (user as { roles?: UserRole[] }).roles ?? [user.role];
        token.status = user.status;
        token.accessToken = user.accessToken;
        token.departmentId = (user as { departmentId?: string | null }).departmentId ?? null;
        token.department = user.department ?? null;
        token.groupId = user.groupId ?? null;
        token.groupName = user.groupName ?? null;
      }
      if (trigger === "update" && session) {
        const s = session as Record<string, unknown>;
        if ("groupId" in s) token.groupId = (s.groupId as string | null) ?? null;
        if ("groupName" in s) token.groupName = (s.groupName as string | null) ?? null;
      }
      return token;
    },
    async session({ session, token }) {
      if (session.user) {
        session.user.id = token.id as string;
        session.user.role = token.role as UserRole;
        session.user.roles = (token.roles as UserRole[]) ?? [token.role as UserRole];
        session.user.status = token.status as AccountStatus;
        session.user.departmentId = (token.departmentId as string | null) ?? null;
        session.user.department = (token.department as string | null) ?? null;
        session.user.groupId = (token.groupId as string | null) ?? null;
        session.user.groupName = (token.groupName as string | null) ?? null;
      }
      session.accessToken = token.accessToken as string;
      return session;
    },
  },
});
