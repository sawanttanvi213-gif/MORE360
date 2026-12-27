import Image, { type StaticImageData } from "next/image";
import logo from "@/public/assets/web/more-logo.png";
import insights from "@/public/assets/web/more-insights-icon.png";
import administration from "@/public/assets/web/administration.webp";
import community from "@/public/assets/web/community.webp";
import digital from "@/public/assets/web/digital.webp";
import greenEnergy from "@/public/assets/web/green-energy.webp";
import marketing from "@/public/assets/web/marketing.webp";
import realEstate from "@/public/assets/web/real-estate.webp";
import youth from "@/public/assets/web/youth.webp";
import { cn } from "@/lib/utils";

/** The official logo beside the product name. The logo is never recolored or stretched. */
export function Wordmark({ large, markOnly, className }: { large?: boolean; markOnly?: boolean; className?: string }) {
  return (
    <span className={cn("inline-flex items-center gap-2.5", className)}>
      <Image src={logo} alt={markOnly ? "MORE360" : ""} sizes="48px" loading="eager" className={cn("w-auto", large ? "h-8" : "h-6")} />
      {!markOnly && <span className={cn("font-semibold tracking-tight text-ink", large ? "text-[22px]" : "text-[17px]")}>MORE<span className="text-brand">360</span></span>}
    </span>
  );
}

/** Marks the MORE Insights assistant and nothing else. */
export const InsightsIcon = ({ size, className }: { size: number; className?: string }) => <Image src={insights} alt="" width={size} height={size} loading="eager" className={cn("shrink-0", className)} />;

/** Pictures by department code. A department added later has no picture and gets a plain icon. */
export const DEPARTMENT_ART: Record<string, { src: StaticImageData; alt: string }> = {
  REALESTATE: { src: realEstate, alt: "Residential building with balconies, gardens and parking" },
  YOUTH: { src: youth, alt: "Young people presenting a business idea to a seated group" },
  COMMUNITY: { src: community, alt: "Volunteers at a community tent, garden and food table" },
  MARKETING: { src: marketing, alt: "Studio with an interview being filmed and edited" },
  ENERGY: { src: greenEnergy, alt: "Solar panels, wind turbines and a charging car" },
  DIGITAL: { src: digital, alt: "Large screen and phone showing a website, with two people working" },
  ADMIN: { src: administration, alt: "Office with a calendar, checklist and files" },
};
