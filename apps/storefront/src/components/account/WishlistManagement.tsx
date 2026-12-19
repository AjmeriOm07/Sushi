"use client";

import type { Wishlist } from "@spree/sdk";
import { Heart, Loader2, ShoppingBag, Trash2 } from "lucide-react";
import Link from "next/link";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ProductImage } from "@/components/ui/product-image";
import { useCart } from "@/contexts/CartContext";
import { useFormatMoney } from "@/hooks/useFormatMoney";
import { createWishlist, removeWishlistItem } from "@/lib/data/wishlists";

interface WishlistManagementProps {
  initialWishlists: Wishlist[];
  basePath: string;
}

export function WishlistManagement({
  initialWishlists,
  basePath,
}: WishlistManagementProps) {
  const t = useTranslations("wishlist");
  const formatMoney = useFormatMoney();
  const { addItem } = useCart();
  const [wishlists, setWishlists] = useState(initialWishlists);
  const [name, setName] = useState("");
  const [pendingAction, setPendingAction] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleCreate = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const trimmedName = name.trim();
    if (!trimmedName) return;

    setError(null);
    setPendingAction("create");

    const result = await createWishlist(trimmedName);

    if (result.success) {
      setWishlists((current) => [...current, result.wishlist]);
      setName("");
    } else {
      setError(result.error);
    }

    setPendingAction(null);
  };

  const handleRemove = async (wishlistId: string, itemId: string) => {
    setError(null);
    setPendingAction(`remove-${itemId}`);

    const result = await removeWishlistItem(wishlistId, itemId);

    if (result.success) {
      setWishlists((current) =>
        current.map((wishlist) =>
          wishlist.id === wishlistId
            ? {
                ...wishlist,
                items: wishlist.items?.filter((item) => item.id !== itemId),
              }
            : wishlist,
        ),
      );
    } else {
      setError(result.error);
    }

    setPendingAction(null);
  };

  const handleAddToCart = async (variantId: string, quantity: number) => {
    setError(null);
    setPendingAction(`cart-${variantId}`);
    await addItem(variantId, quantity);
    setPendingAction(null);
  };

  return (
    <div className="space-y-6">
      <form onSubmit={handleCreate} className="flex flex-col sm:flex-row gap-3">
        <Input
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder={t("namePlaceholder")}
          aria-label={t("wishlistName")}
          maxLength={100}
        />
        <Button
          type="submit"
          disabled={!name.trim() || pendingAction === "create"}
        >
          {pendingAction === "create" ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              {t("creating")}
            </>
          ) : (
            t("create")
          )}
        </Button>
      </form>

      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}

      {wishlists.length === 0 ? (
        <div className="bg-white rounded-xl border border-gray-200 p-12 text-center">
          <Heart className="w-12 h-12 text-gray-400 mx-auto mb-4" />
          <h2 className="text-lg font-medium text-gray-900 mb-2">
            {t("emptyTitle")}
          </h2>
          <p className="text-gray-500 mb-6">{t("emptyDescription")}</p>
          <Button asChild>
            <Link href={`${basePath}/products`}>{t("startShopping")}</Link>
          </Button>
        </div>
      ) : (
        wishlists.map((wishlist) => (
          <section
            key={wishlist.id}
            className="bg-white rounded-xl border border-gray-200 overflow-hidden"
          >
            <div className="px-5 py-4 border-b border-gray-200">
              <h2 className="text-lg font-medium text-gray-900">
                {wishlist.name}
              </h2>
            </div>

            {!wishlist.items || wishlist.items.length === 0 ? (
              <div className="p-8 text-center text-gray-500">
                {t("emptyWishlist")}
              </div>
            ) : (
              <ul className="divide-y divide-gray-200">
                {wishlist.items.map((item) => {
                  const product = item.product;
                  const image =
                    product?.thumbnail_url ??
                    item.variant.thumbnail_url ??
                    null;
                  const name =
                    product?.name ?? item.variant.sku ?? t("product");
                  const price = formatMoney(
                    item.variant.price.amount,
                    item.variant.price.currency,
                  );

                  return (
                    <li
                      key={item.id}
                      className="p-5 flex flex-col sm:flex-row gap-4"
                    >
                      <div className="relative h-24 w-24 flex-shrink-0 rounded-lg overflow-hidden">
                        <ProductImage
                          src={image}
                          fill
                          sizes="96px"
                          alt={name}
                          className="object-cover"
                        />
                      </div>

                      <div className="flex-1 min-w-0">
                        {product ? (
                          <Link
                            href={`${basePath}/products/${product.slug}`}
                            className="font-medium text-gray-900 hover:text-primary"
                          >
                            {name}
                          </Link>
                        ) : (
                          <p className="font-medium text-gray-900">{name}</p>
                        )}

                        {item.variant.options_text && (
                          <p className="text-sm text-gray-500 mt-1">
                            {item.variant.options_text}
                          </p>
                        )}

                        <p className="text-sm text-gray-500 mt-1">
                          {t("quantity")}: {item.quantity}
                        </p>

                        {price && (
                          <p className="font-medium text-gray-900 mt-2">
                            {price}
                          </p>
                        )}
                      </div>

                      <div className="flex sm:flex-col gap-2">
                        <Button
                          size="sm"
                          onClick={() =>
                            handleAddToCart(item.variant_id, item.quantity)
                          }
                          disabled={pendingAction === `cart-${item.variant_id}`}
                        >
                          {pendingAction === `cart-${item.variant_id}` ? (
                            <>
                              <Loader2 className="w-4 h-4 animate-spin" />
                              {t("adding")}
                            </>
                          ) : (
                            <>
                              <ShoppingBag className="w-4 h-4" />
                              {t("addToCart")}
                            </>
                          )}
                        </Button>

                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => handleRemove(wishlist.id, item.id)}
                          disabled={pendingAction === `remove-${item.id}`}
                        >
                          {pendingAction === `remove-${item.id}` ? (
                            <Loader2 className="w-4 h-4 animate-spin" />
                          ) : (
                            <Trash2 className="w-4 h-4" />
                          )}
                          {t("remove")}
                        </Button>
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </section>
        ))
      )}
    </div>
  );
}
