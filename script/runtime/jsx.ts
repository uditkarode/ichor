/** What the compiler turns the tags of a screen into. */
export const Fragment = "fragment"
export function jsx(tag: unknown, props: Record<string, unknown>, key?: string): unknown { return typeof tag === "function" ? (tag as (p: unknown) => unknown)(props) : { tag, props, key } }
export const jsxs = jsx
