// Logo.tsx — brand logo: variant picks the color set, size scales it.

import { logoRed, logoWhite } from "@shared/assets";

const LOGO_SIZES = {
  sm: { img: "w-8 h-8", title: "text-lg", tagline: "text-[10px]" },
  md: { img: "w-15 h-10", title: "text-xl", tagline: "text-xs" },
  lg: { img: "w-20 h-20", title: "text-3xl", tagline: "text-sm" },
  responsive: {
    img: "w-8 h-8 md:w-15 md:h-10",
    title: "text-lg md:text-xl",
    tagline: "text-[10px] md:text-xs",
  },
} as const;

const LOGO_VARIANTS = {
  light: {
    bike: "text-black",
    express: "text-red-600",
    taglineColor: "text-muted",
    logo: logoRed,
  },
  dark: {
    bike: "text-white",
    express: "text-red-500",
    taglineColor: "text-gray-300",
    logo: logoWhite,
  },
} as const;

export type LogoSize = keyof typeof LOGO_SIZES;
export type LogoVariant = keyof typeof LOGO_VARIANTS;

interface LogoProps {
  variant?: LogoVariant;
  size?: LogoSize;
}

export default function Logo({ variant = "light", size = "md" }: LogoProps) {
  const v = LOGO_VARIANTS[variant];
  const s = LOGO_SIZES[size];

  return (
    <div className="flex items-center  shrink-0">
      <img
        src={v.logo}
        alt="BikeXpress Logo"
        className={`${s.img} object-contain`}
      />
      <div>
        <h1 className={`font-black leading-none ${s.title}`}>
          <span className={v.bike}>BIKE</span>
          <span className={v.express}>XPRESS</span>
        </h1>
        <p className={`${s.tagline} ${v.taglineColor}`}>
          Quality Parts. Smooth Rides.
        </p>
      </div>
    </div>
  );
}