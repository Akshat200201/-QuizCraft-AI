import { z } from "zod";

/** Mirrors backend rules in app/schemas/auth.py so users get instant feedback. */
export const passwordSchema = z
  .string()
  .min(8, "Use at least 8 characters.")
  .max(128, "Use at most 128 characters.")
  .refine((v) => v.trim() === v, "Password must not start or end with spaces.")
  .refine(
    (v) => !/^\d+$/.test(v) && !/^\p{L}+$/u.test(v),
    "Include at least one letter and one number or symbol.",
  );

export const loginSchema = z.object({
  email: z.email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
});

export const registerSchema = z
  .object({
    displayName: z.string().trim().max(80, "Use at most 80 characters.").optional(),
    email: z.email("Enter a valid email address."),
    password: passwordSchema,
    confirmPassword: z.string(),
  })
  .refine((v) => v.password === v.confirmPassword, {
    path: ["confirmPassword"],
    message: "Passwords do not match.",
  });

export type LoginValues = z.infer<typeof loginSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;
