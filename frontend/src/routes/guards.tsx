import { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ShieldAlert } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { Skeleton } from "../components/ui";

export function FullPageLoading() {
  return (
    <div role="status" aria-label="Loading" className="flex h-full items-center justify-center">
      <div className="w-64 space-y-3"><Skeleton className="h-5 w-32" /><Skeleton className="h-4 w-full" /><Skeleton className="h-4 w-3/4" /></div>
    </div>
  );
}

export function RequireAuth({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  const location = useLocation();
  if (status === "loading") return <FullPageLoading />;
  if (status === "anonymous") return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <>{children}</>;
}

export function Forbidden() {
  return (
    <div className="mx-auto max-w-md px-4 pt-20 text-center">
      <ShieldAlert className="mx-auto mb-3 h-9 w-9 text-signal" aria-hidden />
      <h1 className="text-lg font-semibold">You don’t have access to this page</h1>
      <p className="mt-1 text-sm text-muted">Your role doesn’t include this permission. Ask a company admin if you need it.</p>
    </div>
  );
}

/** UI convenience only - the API enforces the same rule independently and returns 403. */
export function RequirePermission({ permission, children }: { permission: string; children: ReactNode }) {
  const { can } = useAuth();
  return can(permission) ? <>{children}</> : <Forbidden />;
}
export function RequireSuperAdmin({ children }: { children: ReactNode }) {
  const { user } = useAuth();
  return user?.role === "super_admin" ? <>{children}</> : <Forbidden />;
}
export function RedirectIfAuthenticated({ children }: { children: ReactNode }) {
  const { status } = useAuth();
  if (status === "loading") return <FullPageLoading />;
  return status === "authenticated" ? <Navigate to="/" replace /> : <>{children}</>;
}
