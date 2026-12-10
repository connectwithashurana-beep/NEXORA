import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import { AppLayout } from "./layouts/AppLayout";
import { FullPageLoading, RedirectIfAuthenticated, RequireAuth, RequirePermission, RequireSuperAdmin } from "./routes/guards";

const LoginPage = lazy(() => import("./features/auth/LoginPage"));
const RegisterCompanyPage = lazy(() => import("./features/auth/RegisterCompanyPage"));
const VerifyEmailPage = lazy(() => import("./features/auth/VerifyEmailPage"));
const ForgotPasswordPage = lazy(() => import("./features/auth/ForgotPasswordPage"));
const ResetPasswordPage = lazy(() => import("./features/auth/ResetPasswordPage"));
const DashboardPage = lazy(() => import("./features/dashboard/DashboardPage"));
const UsersPage = lazy(() => import("./features/users/UsersPage"));
const CompanySettingsPage = lazy(() => import("./features/settings/CompanySettingsPage"));
const ProfilePage = lazy(() => import("./features/settings/ProfilePage"));
const AuditLogPage = lazy(() => import("./features/audit/AuditLogPage"));
const PlatformCompaniesPage = lazy(() => import("./features/platform/PlatformCompaniesPage"));

function NotFound() {
  return <div className="px-4 pt-20 text-center"><h1 className="text-lg font-semibold">Page not found</h1><p className="mt-1 text-sm text-muted">The page you’re looking for doesn’t exist.</p></div>;
}

export default function App() {
  return (
    <Suspense fallback={<FullPageLoading />}>
      <Routes>
        <Route path="/login" element={<RedirectIfAuthenticated><LoginPage /></RedirectIfAuthenticated>} />
        <Route path="/register" element={<RedirectIfAuthenticated><RegisterCompanyPage /></RedirectIfAuthenticated>} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/forgot-password" element={<ForgotPasswordPage />} />
        <Route path="/reset-password" element={<ResetPasswordPage />} />
        <Route element={<RequireAuth><AppLayout /></RequireAuth>}>
          <Route index element={<DashboardPage />} />
          <Route path="users" element={<RequirePermission permission="users.view"><UsersPage /></RequirePermission>} />
          <Route path="company" element={<RequirePermission permission="company.view"><CompanySettingsPage /></RequirePermission>} />
          <Route path="audit" element={<RequirePermission permission="audit.view"><AuditLogPage /></RequirePermission>} />
          <Route path="profile" element={<ProfilePage />} />
          <Route path="platform/companies" element={<RequireSuperAdmin><PlatformCompaniesPage /></RequireSuperAdmin>} />
          <Route path="*" element={<NotFound />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
