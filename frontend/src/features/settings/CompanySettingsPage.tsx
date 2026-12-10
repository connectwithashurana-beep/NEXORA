import { useEffect } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { companyApi } from "../../api/endpoints";
import { applyFieldErrors, errorMessage } from "../../api/client";
import { useAuth } from "../../contexts/AuthContext";
import { Button, Card, ErrorState, Notice, PageHeader, SelectInput, Skeleton, TextInput } from "../../components/ui";
import { useToast } from "../../components/Toast";

const CURRENCIES = ["INR", "USD", "EUR", "GBP", "AED", "SGD", "AUD", "CAD"];
const TIMEZONES = ["Asia/Kolkata", "Asia/Dubai", "Asia/Singapore", "Europe/London", "Europe/Berlin", "America/New_York", "America/Chicago", "America/Los_Angeles", "Australia/Sydney", "UTC"];
const schema = z.object({
  name: z.string().trim().min(2, "Enter your company name"), email: z.string().email("Enter a valid email address"),
  phone: z.string().trim().regex(/^(\+?[0-9\s\-()]{7,20})?$/, "Enter a valid phone number"), address: z.string().max(1000, "Keep the address under 1,000 characters"),
  currency: z.string(), timezone: z.string(), primary_color: z.string().regex(/^#[0-9A-Fa-f]{6}$/, "Use a color like #1E3A8A"),
});
type Values = z.infer<typeof schema>;

export default function CompanySettingsPage() {
  const { can, refreshUser } = useAuth(); const qc = useQueryClient(); const toast = useToast();
  const editable = can("company.update");
  const q = useQuery({ queryKey: ["company"], queryFn: companyApi.get });
  const { register, handleSubmit, reset, setError, watch, setValue, formState: { errors, isDirty } } = useForm<Values>({ resolver: zodResolver(schema) });
  useEffect(() => { if (q.data) reset({ name: q.data.name, email: q.data.email, phone: q.data.phone, address: q.data.address, currency: q.data.currency, timezone: q.data.timezone, primary_color: q.data.primary_color }); }, [q.data, reset]);

  const m = useMutation({
    mutationFn: (v: Values) => companyApi.update(v),
    onSuccess: async (c) => { qc.setQueryData(["company"], c); await refreshUser(); toast.success("Company settings saved."); },
    onError: (e) => { if (!applyFieldErrors(e, setError, ["name", "email", "phone", "address", "currency", "timezone", "primary_color"])) toast.error(errorMessage(e)); },
  });
  const color = watch("primary_color");

  return (
    <>
      <PageHeader title="Company settings" description="Profile, currency and branding for your company." />
      {!editable && <div className="mb-4"><Notice tone="signal">You can view these settings. Only company owners and admins can change them.</Notice></div>}
      <Card className="max-w-2xl">
        {q.isLoading ? <div className="space-y-4 p-6">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-9 w-full" />)}</div> :
          q.isError ? <ErrorState message={errorMessage(q.error)} onRetry={() => q.refetch()} /> : (
            <form noValidate onSubmit={handleSubmit((v) => m.mutate(v))} className="space-y-4 p-6">
              <fieldset disabled={!editable} className="space-y-4">
                <TextInput label="Company name" error={errors.name?.message} {...register("name")} />
                <div className="grid gap-4 sm:grid-cols-2">
                  <TextInput label="Contact email" type="email" error={errors.email?.message} {...register("email")} />
                  <TextInput label="Phone" type="tel" error={errors.phone?.message} {...register("phone")} />
                </div>
                <TextInput label="Address" error={errors.address?.message} {...register("address")} />
                <div className="grid gap-4 sm:grid-cols-2">
                  <SelectInput label="Currency" hint="Used for all money amounts. Default is INR." error={errors.currency?.message} {...register("currency")}>{CURRENCIES.map((c) => <option key={c}>{c}</option>)}</SelectInput>
                  <SelectInput label="Time zone" error={errors.timezone?.message} {...register("timezone")}>{TIMEZONES.map((t) => <option key={t}>{t}</option>)}</SelectInput>
                </div>
                <div className="flex items-end gap-3">
                  <TextInput label="Brand color" error={errors.primary_color?.message} {...register("primary_color")} />
                  <input type="color" aria-label="Pick brand color" value={/^#[0-9A-Fa-f]{6}$/.test(color ?? "") ? color : "#1E3A8A"}
                    onChange={(e) => setValue("primary_color", e.target.value.toUpperCase(), { shouldDirty: true })} className="mb-0.5 h-9 w-12 cursor-pointer rounded border border-line bg-surface p-1" />
                </div>
              </fieldset>
              {editable && <div className="flex justify-end pt-2"><Button type="submit" loading={m.isPending} disabled={!isDirty}>Save changes</Button></div>}
            </form>)}
      </Card>
    </>
  );
}
