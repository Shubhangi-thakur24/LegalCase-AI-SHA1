import { z } from "zod";

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[a-zA-Z]{2,}$/;

export const emailSchema = z
  .string()
  .trim()
  .min(1, "Please enter your e-mail address.")
  .max(254, "That e-mail address is too long.")
  .regex(EMAIL_PATTERN, "Please enter a valid e-mail address, for example name@firm.com");

/** Password policy: 10+ characters with mixed case, a digit and a symbol. */
export const passwordSchema = z
  .string()
  .min(1, "Please enter a password.")
  .min(10, "Use at least 10 characters.")
  .max(128, "Passwords are limited to 128 characters.")
  .regex(/[a-z]/, "Include at least one lowercase letter.")
  .regex(/[A-Z]/, "Include at least one uppercase letter.")
  .regex(/[0-9]/, "Include at least one number.")
  .regex(/[^A-Za-z0-9]/, "Include at least one symbol, such as ! or –");

export const loginSchema = z.object({
  email: emailSchema,
  password: z.string().min(1, "Please enter your password."),
  remember: z.boolean(),
});
export type LoginValues = z.infer<typeof loginSchema>;

export const registerSchema = z
  .object({
    fullName: z
      .string()
      .trim()
      .min(2, "Please enter your full name.")
      .max(120, "Names are limited to 120 characters.")
      .regex(/^[^\d@]+$/, "Please enter a name without numbers or e-mail symbols."),
    email: emailSchema,
    organisation: z.string().trim().max(160, "Organisation names are limited to 160 characters.").optional().or(z.literal("")),
    password: passwordSchema,
    confirmPassword: z.string().min(1, "Please confirm your password."),
    acceptTerms: z.literal(true, { message: "Please accept the terms to continue." }),
  })
  .refine((values) => values.password === values.confirmPassword, {
    path: ["confirmPassword"],
    message: "The two passwords do not match.",
  });
export type RegisterValues = z.infer<typeof registerSchema>;

export const forgotPasswordSchema = z.object({
  email: emailSchema,
});
export type ForgotPasswordValues = z.infer<typeof forgotPasswordSchema>;

export const resetPasswordSchema = z
  .object({
    password: passwordSchema,
    confirmPassword: z.string().min(1, "Please confirm your new password."),
  })
  .refine((values) => values.password === values.confirmPassword, {
    path: ["confirmPassword"],
    message: "The two passwords do not match.",
  });
export type ResetPasswordValues = z.infer<typeof resetPasswordSchema>;

export const verificationSchema = z.object({
  code: z
    .string()
    .trim()
    .length(6, "Enter the six-digit code from your e-mail."),
});
export type VerificationValues = z.infer<typeof verificationSchema>;

export const requestVerificationSchema = z.object({ email: emailSchema });
export type RequestVerificationValues = z.infer<typeof requestVerificationSchema>;

/** Rough strength scoring shared by the register and reset forms. */
export function scorePassword(value: string): number {
  if (!value) return 0;
  let score = 0;
  if (value.length >= 10) score += 1;
  if (value.length >= 14) score += 1;
  if (/[a-z]/.test(value) && /[A-Z]/.test(value)) score += 1;
  if (/[0-9]/.test(value)) score += 1;
  if (/[^A-Za-z0-9]/.test(value)) score += 1;
  if (/(.)\1{2,}/.test(value) || /^(?:password|legalcase|legal|123456)/i.test(value)) score -= 1;
  return Math.max(0, Math.min(4, score));
}

export const PASSWORD_REQUIREMENTS: { label: string; test: (value: string) => boolean }[] = [
  { label: "At least 10 characters", test: (v) => v.length >= 10 },
  { label: "One uppercase and one lowercase letter", test: (v) => /[A-Z]/.test(v) && /[a-z]/.test(v) },
  { label: "At least one number", test: (v) => /[0-9]/.test(v) },
  { label: "At least one symbol", test: (v) => /[^A-Za-z0-9]/.test(v) },
];
