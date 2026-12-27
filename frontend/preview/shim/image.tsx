import * as React from "react";
export type StaticImageData = string;
export default function Image({ src, sizes: _s, fetchPriority: _f, ...props }: React.ComponentProps<"img">) { return <img src={src} {...props} />; }
