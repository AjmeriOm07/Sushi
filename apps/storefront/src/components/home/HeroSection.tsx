import Link from "next/link";
import { getTranslations } from "next-intl/server";
import { Button } from "@/components/ui/button";
import { getStore } from "@/lib/data/store";

interface HeroSectionProps {
  basePath: string;
  locale: string;
}

export async function HeroSection({ basePath, locale }: HeroSectionProps) {
  const t = await getTranslations({
    locale: locale as Locale,
    namespace: "home",
  });
  const { name: storeName } = await getStore(locale);

  return (
    <section className="relative overflow-hidden border-b border-border">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,oklch(0.92_0.04_70),transparent_58%)]"
      />
      <div className="container relative mx-auto px-4 sm:px-6 lg:px-8 py-20 md:py-28">
        <div className="mx-auto max-w-3xl text-center">
          <h1 className="font-display text-5xl font-medium tracking-tight text-foreground md:text-7xl">
            {t("welcome", { storeName })}
          </h1>
          <p className="mx-auto mt-5 max-w-xl text-lg leading-relaxed text-muted-foreground">
            {t("heroDescription")}
          </p>
          <div className="mt-10 flex justify-center">
            <Button size="lg" asChild className="px-8">
              <Link href={`${basePath}/products`}>{t("shopNow")}</Link>
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
}
