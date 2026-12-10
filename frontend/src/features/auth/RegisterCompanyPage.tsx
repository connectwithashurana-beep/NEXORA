import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { Link } from "react-router-dom";
import { MailCheck } from "lucide-react";
import { AuthLayout } from "../../layouts/AuthLayout";
import { Button, Notice, TextInput } from "../../components/ui";
import { authApi } from "../../api/endpoints";
import { applyFieldErrors, errorMessage } from "../../api/client";
import { useToast } from "../../components/Toast";

const schema = z.object({
  company_name: z.string().trim().min(2, "Enter your company name"),
  first_name: z.string().trim().min(1, "Enter your first name"),
  last_name: z.string().trim().optional(),
  email: z.string().min(1, "Enter your work email").email("Enter a valid email address"),
  phone: z.string().trim().regex(/^(\+?[0-9\s\-()]{7,20})?$/, "Enter a valid phone number").optional(),
  password: z.string().min(10, "Use at least 10 characters"),
  confirm: z.string(),
}).refine((v) => v.password === v.confirm, { path: ["confirm"], message: "Passwords don’t match" });
type Values = z.infer<typeof schema>;

export default function RegisterCompanyPage() {
  const toast = useToast();
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm<Values>({ resolver: zodResolver(schema) });

  const onSubmit = async ({ confirm: _c, ...v }: Values) => {
    setProblem(null);
    try {
      await authApi.registerCompany({ ...v, last_name: v.last_name ?? "", phone: v.phone ?? "" });
      setSentTo(v.email);
    } catch (e) {
      if (!applyFieldErrors(e, setError, ["company_name", "first_name", "last_name", "email", "phone", "password"])) setProblem(errorMessage(e));
    }
  };

  if (sentTo) {
    return (
      <AuthLayout title="Check your email">
        <div className="space-y-4">
          <MailCheck className="h-9 w-9 text-ok" aria-hidden />
          <p className="text-sm">We sent a verification link to <strong>{sentTo}</strong>. Open it to activate your company account, then sign in.</p>
          <Button variant="secondary" onClick={async () => { try { await authApi.resendVerification(sentTo); toast.success("Verification email sent again."); } catch (e) { toast.error(errorMessage(e)); } }}>Resend email</Button>
          <p className="text-sm text-muted">Already verified? <Link to="/login" className="font-medium text-accent hover:underline">Sign in</Link></p>
        </div>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout title="Register your company" subtitle="You’ll become the Company Owner. You can invite your team after verifying your email."
      footer={<>Already have an account? <Link to="/login" className="font-medium text-accent hover:underline">Sign in</Link></>}>
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        {problem && <Notice tone="danger">{problem}</Notice>}
        <TextInput label="Company name" autoComplete="organization" error={errors.company_name?.message} {...register("company_name")} />
        <div className="grid grid-cols-2 gap-3">
          <TextInput label="First name" autoComplete="given-name" error={errors.first_name?.message} {...register("first_name")} />
          <TextInput label="Last name" autoComplete="family-name" error={errors.last_name?.message} {...register("last_name")} />
        </div>
        <TextInput label="Work email" type="email" autoComplete="email" error={errors.email?.message} {...register("email")} />
        <TextInput label="Phone (optional)" type="tel" autoComplete="tel" error={errors.phone?.message} {...register("phone")} />
        <TextInput label="Password" type="password" autoComplete="new-password" hint="At least 10 characters. Avoid common passwords or your email." error={errors.password?.message} {...register("password")} />
        <TextInput label="Confirm password" type="password" autoComplete="new-password" error={errors.confirm?.message} {...register("confirm")} />
        <Button type="submit" className="w-full" loading={isSubmitting}>Create company account</Button>
      </form>
    </AuthLayout>
  );
}
