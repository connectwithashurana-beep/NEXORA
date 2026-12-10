import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link } from "react-router-dom";
import { AuthLayout } from "../../layouts/AuthLayout";
import { Button, Notice, TextInput } from "../../components/ui";
import { authApi } from "../../api/endpoints";
import { errorMessage } from "../../api/client";

const schema = z.object({ email: z.string().min(1, "Enter your email address").email("Enter a valid email address") });

export default function ForgotPasswordPage() {
  const [done, setDone] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<z.infer<typeof schema>>({ resolver: zodResolver(schema) });

  const onSubmit = async (v: z.infer<typeof schema>) => {
    setProblem(null);
    try { await authApi.requestReset(v.email); setDone(true); } catch (e) { setProblem(errorMessage(e)); }
  };

  return (
    <AuthLayout title="Reset your password" subtitle="Enter your email and we’ll send you a link to choose a new password."
      footer={<Link to="/login" className="font-medium text-accent hover:underline">Back to sign in</Link>}>
      {done ? (
        <Notice tone="ok">If an account exists for that email, a reset link is on its way. The link works once and expires in 24 hours.</Notice>
      ) : (
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
          {problem && <Notice tone="danger">{problem}</Notice>}
          <TextInput label="Email" type="email" autoComplete="email" autoFocus error={errors.email?.message} {...register("email")} />
          <Button type="submit" className="w-full" loading={isSubmitting}>Send reset link</Button>
        </form>
      )}
    </AuthLayout>
  );
}
