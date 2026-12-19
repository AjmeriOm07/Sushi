import type { Category, Collection } from "@spree/sdk";
import { User } from "lucide-react";
import dynamic from "next/dynamic";
import Link from "next/link";
import { getTranslations } from "next-intl/server";
import type { ReactNode } from "react";
import { CartButton } from "@/components/layout/CartButton";
import { SearchToggle } from "@/components/layout/SearchToggle";
import { Button } from "@/components/ui/button";
import { getStore } from "@/lib/data/store";
import { isMarketplaceEnabled, isWholesaleEnabled } from "@/lib/spree";

const LazyMobileMenu = dynamic(
  () =>
    import("@/components/layout/MobileMenu").then((mod) => ({
      default: mod.MobileMenu,
    })),
  {
    loading: () => (
      <div className="inline-flex items-center justify-center h-10 w-10" />
    ),
  },
);

const LazyRegionPreferences = dynamic(
  () =>
    import("@/components/layout/RegionPreferences").then((mod) => ({
      default: mod.RegionPreferences,
    })),
  {
    loading: () => <div className="size-11" aria-hidden="true" />,
  },
);

interface HeaderProps {
  basePath: string;
  locale: Locale;
  mobileNavigation: ReactNode;
}

interface HeaderMobileMenuProps {
  rootCategories: Category[];
  collections?: Collection[];
  basePath: string;
}

export function HeaderMobileMenu({
  rootCategories,
  collections,
  basePath,
}: HeaderMobileMenuProps) {
  return (
    <LazyMobileMenu
      rootCategories={rootCategories}
      collections={collections}
      basePath={basePath}
      wholesaleEnabled={isWholesaleEnabled()}
      marketplaceEnabled={isMarketplaceEnabled()}
    />
  );
}

export async function Header({
  basePath,
  locale,
  mobileNavigation,
}: HeaderProps) {
  const [t, store] = await Promise.all([
    getTranslations({ locale, namespace: "header" }),
    getStore(locale),
  ]);
  const wholesaleEnabled = isWholesaleEnabled();
  const marketplaceEnabled = isMarketplaceEnabled();

  return (
    <SearchToggle
      basePath={basePath}
      left={mobileNavigation}
      center={
        <Link
          href={basePath || "/"}
          className="max-w-[9.5rem] truncate font-display text-[1.65rem] font-medium leading-none tracking-tight text-foreground sm:max-w-[16rem]"
        >
          {store.name}
        </Link>
      }
      rightStart={
        <div className="hidden lg:flex lg:items-center lg:gap-1">
          <Link
            href={`${basePath}/collections`}
            className="whitespace-nowrap px-3 py-1.5 text-sm text-foreground/65 transition-colors hover:text-foreground"
          >
            {t("collections")}
          </Link>
          {marketplaceEnabled && (
            <Link
              href={`${basePath}/sellers`}
              className="whitespace-nowrap px-3 py-1.5 text-sm text-foreground/65 transition-colors hover:text-foreground"
            >
              {t("sellers")}
            </Link>
          )}
          {/* Trade portal entry point — understated, secondary to the catalog nav.
              Only shown when the wholesale addon is enabled. */}
          {wholesaleEnabled && (
            <Link
              href={`${basePath}/wholesale`}
              className="whitespace-nowrap px-3 py-1.5 text-sm text-foreground/65 transition-colors hover:text-foreground"
            >
              {t("wholesale")}
            </Link>
          )}
          <LazyRegionPreferences variant="header" />
        </div>
      }
      rightEnd={
        <>
          {/* Account - desktop only */}
          <div className="hidden md:block">
            <Button variant="ghost" size="icon-lg" asChild>
              <Link href={`${basePath}/account`} aria-label={t("account")}>
                <User className="size-5" />
              </Link>
            </Button>
          </div>

          {/* Cart */}
          <CartButton />
        </>
      }
    />
  );
}
