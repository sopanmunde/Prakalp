import { Container, getContainer } from "@cloudflare/containers";

type WorkerEnv = {
  BACKEND: DurableObjectNamespace<BackendContainer>;
  APP_ENV: string;
  DATABASE_URL: string;
  JWT_SECRET: string;
  JWT_ALGORITHM?: string;
  JWT_EXPIRE_MINUTES?: string;
  CORS_ORIGINS: string;
  AUTO_INIT_DB?: string;
  AUTO_SEED_DEMO?: string;
};

export class BackendContainer extends Container<WorkerEnv> {
  defaultPort = 8000;
  sleepAfter = "10m";
  enableInternet = true;

  override envVars = {
    APP_ENV: this.env.APP_ENV ?? "production",
    DATABASE_URL: this.env.DATABASE_URL,
    JWT_SECRET: this.env.JWT_SECRET,
    JWT_ALGORITHM: this.env.JWT_ALGORITHM ?? "HS256",
    JWT_EXPIRE_MINUTES: this.env.JWT_EXPIRE_MINUTES ?? "1440",
    CORS_ORIGINS: this.env.CORS_ORIGINS ?? "",
    AUTO_INIT_DB: this.env.AUTO_INIT_DB ?? "false",
    AUTO_SEED_DEMO: this.env.AUTO_SEED_DEMO ?? "false",
  };
}

export default {
  async fetch(request: Request, env: WorkerEnv): Promise<Response> {
    const url = new URL(request.url);
    if (url.pathname === "/__worker/health") {
      return Response.json({ status: "ok", service: "prakalp-backend-worker" });
    }
    const container = getContainer(env.BACKEND);
    return container.fetch(request);
  },
};
