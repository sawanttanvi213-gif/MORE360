import * as React from "react";
import { go, hashFor } from "./router";

export default function Link({ href, onClick, replace, scroll: _s, prefetch: _p, ...props }: React.ComponentProps<"a"> & { href: string; replace?: boolean; scroll?: boolean; prefetch?: boolean }) {
  if (!href.startsWith("/") && !href.startsWith("?")) return <a href={href} onClick={onClick} {...props} />;
  return <a href={hashFor(href)} {...props} onClick={(e) => { onClick?.(e); if (e.defaultPrevented) return; e.preventDefault(); go(href, replace); }} />;
}
