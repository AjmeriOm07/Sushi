import { Heart } from "lucide-react";
import { connection } from "next/server";
import { getTranslations } from "next-intl/server";
import { WishlistManagement } from "@/components/account/WishlistManagement";
import { getWishlists } from "@/lib/data/wishlists";

interface WishlistPageProps {
  params: Promise<{ country: string; locale: string }>;
}

export default async function WishlistPage({ params }: WishlistPageProps) {
  await connection();
  const { country, locale } = await params;
  const t = await getTranslations({
    locale: locale as Locale,
    namespace: "wishlist",
  });
  const response = await getWishlists();
  const basePath = `/${country}/${locale}`;

  return (
    <div>
      <div className="mb-6">
        <div className="flex items-center gap-3">
          <Heart className="w-7 h-7 text-primary" />
          <h1 className="text-2xl font-bold text-gray-900">{t("title")}</h1>
        </div>
        <p className="mt-2 text-gray-500">{t("description")}</p>
      </div>

      <WishlistManagement
        initialWishlists={response.data}
        basePath={basePath}
      />
    </div>
  );
}
