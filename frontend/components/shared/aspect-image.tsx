"use client";

import Image, { type ImageProps } from "next/image";
import { cn } from "@/lib/utils";

type AspectVariant = "showcase" | "avatar";

interface AspectImageProps extends Omit<ImageProps, "fill"> {
  variant?: AspectVariant;
  containerClassName?: string;
}

/** Shared image frame (U8): enforces 16:9 for showcase cards and 1:1 for avatars with object-cover. */
export function AspectImage({
  variant = "showcase",
  containerClassName,
  className,
  alt,
  ...props
}: AspectImageProps) {
  return (
    <div
      className={cn(
        "relative overflow-hidden bg-surface-muted",
        variant === "avatar"
          ? "aspect-square rounded-full"
          : "aspect-video rounded-[14px]",
        containerClassName
      )}
    >
      <Image
        fill
        alt={alt}
        className={cn("object-cover", className)}
        {...props}
      />
    </div>
  );
}
