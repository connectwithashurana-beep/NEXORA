import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { AuthLayout } from "../../layouts/AuthLayout";
import { Button, Notice, TextInput } from "../../components/ui";
import { useAuth } from "../../contexts/AuthContext";
import { authApi } from "../../api/endpoints";
import { errorCode, errorMessage } from "../../api/client";
import { useToast } from "../../components/Toast";

const schema = z.object({ email: z.string().min(1, "Enter your email address").email("Enter a valid email address"), password: z.string().min(1, "Enter your password") });
type Values = z.infer<typeof schema>;

export default function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const toast = useToast();
  const [problem, setProblem] = useState<{ message: string; code?: string } | null>(null);
  const [resending, setResending] = useState(false);
  const { register, handleSubmit, getValues, formState: { errors, isSubmitting } } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = async (v: Values) => {
    setProblem(null);
    try {
      await login(v.email, v.password);
      navigate((location.state as { from?: string } | null)?.from ?? "/", { replace: true });
    } catch (e) {
      setProblem({ message: errorMessage(e), code: errorCode(e) });
    }
  };

  const resend = async () => {
    setResending(true);
    try { await authApi.resendVerification(getValues("email")); toast.success("Verification email sent. Check your inbox."); }
    catch (e) { toast.error(errorMessage(e)); }
    finally { setResending(false); }
  };

  return (
    <AuthLayout title="Sign in" subtitle="Welcome back. Enter your details to continue."
      footer={<>New to NEXORA? <Link to="/register" className="font-medium text-accent hover:underline">Register your company</Link></>}>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        {problem && (
          <Notice tone={problem.code === "invalid_credentials" ? "danger" : "signal"}>
            {problem.message}
            {problem.code === "invalid_credentials" && <span className="mt-1 block text-xs text-muted">After several failed attempts an account is temporarily locked. Resetting your password unlocks it right away.</span>}
            {problem.code === "email_not_verified" && <Button type="button" variant="secondary" className="mt-2" loading={resending} onClick={resend}>Resend verification email</Button>}
          </Notice>
        )}
        <TextInput label="Email" type="email" autoComplete="email" autoFocus error={errors.email?.message} {...register("email")} />
        <TextInput label="Password" type="password" autoComplete="current-password" error={errors.password?.message} {...register("password")} />
        <div className="text-right text-sm"><Link to="/forgot-password" className="text-accent hover:underline">Forgot password?</Link></div>
        <Button type="submit" className="w-full" loading={isSubmitting}>Sign in</Button>
      </form>
    </AuthLayout>
  );
}
