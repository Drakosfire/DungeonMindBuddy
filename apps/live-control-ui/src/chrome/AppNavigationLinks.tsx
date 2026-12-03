import type { MouseEventHandler } from "react";
import { APP_NAV_ITEMS, type AppNavItem } from "./appChromeConfig";

/** The same destinations and emphasis in both workspace and authentication states. */
export function AppNavigationLinks({ current, hrefFor, onNavigate }: {
  current: (item: AppNavItem) => boolean;
  hrefFor?: (item: AppNavItem) => string;
  onNavigate?: MouseEventHandler<HTMLAnchorElement>;
}) {
  return <>{APP_NAV_ITEMS.map(item => {
    const active = current(item);
    const primary = item.route === "build" || item.route === "plan" || item.route === "play";
    return <a key={item.href} href={hrefFor?.(item) ?? item.href}
      className={[active && "active", primary && "app-site-nav__primary"].filter(Boolean).join(" ") || undefined}
      aria-current={active ? "page" : undefined} onClick={onNavigate}>{item.label}</a>;
  })}</>;
}
