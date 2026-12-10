import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, XCircle } from "lucide-react";
import { AuthLayout } from "../../layouts/AuthLayout";
import { Button, Skeleton } from "../../components/ui";
import { authApi } from "../../api/endpoints";
import { errorMessage } from "../../api/client";

export default function VerifyEmailPage() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const [state, setState] = useState<{ kind: "loading" } | { kind: "ok" } | { kind: "error"; message: string }>(token ? { kind: "loading" } : { kind: "error", message: "This verification link is incomplete." });
  const started = useRef(false);

  useEffect(() => {
    if (!token || started.current) return;
    started.current = true;
    authApi.verifyEmail(token).then(() => setState({ kind: "ok" })).catch((e) => setState({ kind: "error", message: errorMessage(e) }));
  }, [token]);

  return (
    <AuthLayout title="Email verification">
      {state.kind === "loading" && <div role="status" aria-label="Verifying" className="space-y-3"><Skeleton className="h-5 w-2/3" /><Skeleton className="h-4 w-full" /></div>}
      {state.kind === "ok" && (
        <div className="space-y-4"><CheckCircle2 className="h-9 w-9 text-ok" aria-hidden /><p className="text-sm">Your email is verified. You can sign in now.</p>
          <Link to="/login"><Button>Go to sign in</Button></Link></div>
      )}
      {state.kind === "error" && (
        <div className="space-y-4"><XCircle className="h-9 w-9 text-danger" aria-hidden /><p className="text-sm">{state.message}</p>
          <p className="text-sm text-muted">Sign in with your password and choose “Resend verification email” to get a fresh link.</p>
          <Link to="/login"><Button variant="secondary">Back to sign in</Button></Link></div>
      )}
    </AuthLayout>
  );
}
