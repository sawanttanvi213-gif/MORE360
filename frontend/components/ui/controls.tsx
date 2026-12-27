"use client";
import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { Checkbox as CheckboxRoot, Slider as SliderRoot, Slot, Switch as SwitchRoot } from "radix-ui";
import { Check } from "lucide-react";
import { cn } from "@/lib/utils";

const buttonVariants = cva("inline-flex shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-[5px] font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50 [&_svg]:size-4 [&_svg]:shrink-0", {
  variants: {
    variant: {
      primary: "bg-brand text-white hover:bg-brand-dark",
      outline: "border border-line-strong bg-paper hover:bg-cloud",
      ghost: "text-ink hover:bg-brand-soft",
      danger: "border border-critical/40 bg-paper text-critical hover:bg-critical-soft",
      link: "h-auto! p-0! text-brand underline decoration-sky underline-offset-4 hover:decoration-brand",
    },
    size: { md: "h-9 px-3.5 text-sm", sm: "h-8 px-2.5 text-[13px]", icon: "size-9", iconSm: "size-7" },
  },
  defaultVariants: { variant: "primary", size: "md" },
});

export type ButtonProps = React.ComponentProps<"button"> & VariantProps<typeof buttonVariants> & { asChild?: boolean };
export function Button({ className, variant, size, asChild, type, ...props }: ButtonProps) {
  const Comp = asChild ? Slot.Root : "button";
  return <Comp className={cn(buttonVariants({ variant, size }), className)} {...(asChild ? {} : { type: type ?? "button" })} {...props} />;
}

export const Input = (p: React.ComponentProps<"input">) => <input {...p} className={cn("field", p.className)} />;
export const Textarea = (p: React.ComponentProps<"textarea">) => <textarea rows={3} {...p} className={cn("field h-auto py-2", p.className)} />;
export const Select = (p: React.ComponentProps<"select">) => <select {...p} className={cn("field pr-8", p.className)} />;

export function Field({ label, hint, error, children, className, required }: { label: string; hint?: React.ReactNode; error?: string; children: React.ReactNode; className?: string; required?: boolean }) {
  return (
    <label className={cn("block", className)}>
      <span className="mb-1 block text-[13px] font-medium">{label}{required && <span className="font-normal text-muted"> (required)</span>}</span>
      {children}
      {hint && <span className="mt-1 block text-xs text-muted">{hint}</span>}
      {error && <span role="alert" className="mt-1 block text-xs text-critical">{error}</span>}
    </label>
  );
}

export function Checkbox({ label, className, ...p }: React.ComponentProps<typeof CheckboxRoot.Root> & { label: React.ReactNode }) {
  const id = React.useId();
  return (
    <div className={cn("flex items-start gap-2", className)}>
      <CheckboxRoot.Root id={id} {...p} className="mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-[3px] border border-line-strong bg-paper data-[state=checked]:border-brand data-[state=checked]:bg-brand">
        <CheckboxRoot.Indicator><Check className="size-3 text-white" strokeWidth={3} /></CheckboxRoot.Indicator>
      </CheckboxRoot.Root>
      <label htmlFor={id} className="text-sm">{label}</label>
    </div>
  );
}

export const Switch = (p: React.ComponentProps<typeof SwitchRoot.Root>) => (
  <SwitchRoot.Root {...p} className="relative h-5 w-9 shrink-0 rounded-full bg-line-strong transition-colors data-[state=checked]:bg-brand">
    <SwitchRoot.Thumb className="block size-4 translate-x-0.5 rounded-full bg-white transition-transform data-[state=checked]:translate-x-[18px]" />
  </SwitchRoot.Root>
);

export function Slider({ label, value, onChange, min, max, step = 1, format = String, disabled }: { label: string; value: number; onChange: (v: number) => void; min: number; max: number; step?: number; format?: (v: number) => string; disabled?: boolean }) {
  return (
    <div>
      <div className="mb-2 flex justify-between gap-3 text-[13px]"><span className="font-medium">{label}</span><span className="num text-muted">{format(value)}</span></div>
      <SliderRoot.Root value={[value]} min={min} max={max} step={step} disabled={disabled} onValueChange={([v]) => onChange(v)} className="relative flex h-5 touch-none items-center select-none">
        <SliderRoot.Track className="relative h-1 grow rounded-full bg-line"><SliderRoot.Range className="absolute h-full rounded-full bg-brand" /></SliderRoot.Track>
        <SliderRoot.Thumb aria-label={label} aria-valuetext={format(value)} className="block size-4 rounded-full border-2 border-brand bg-white" />
      </SliderRoot.Root>
    </div>
  );
}
