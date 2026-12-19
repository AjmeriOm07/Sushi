"use server";

import type { PaginatedResponse, Wishlist } from "@spree/sdk";
import { updateTag } from "next/cache";
import { getClient, withAuthRefresh } from "@/lib/spree";
import { actionResult, withFallback } from "./utils";

const EMPTY_WISHLISTS_RESPONSE: PaginatedResponse<Wishlist> = {
  data: [],
  meta: {
    page: 1,
    limit: 50,
    count: 0,
    pages: 0,
    from: 0,
    to: 0,
    in: 0,
    previous: null,
    next: null,
  },
};

export async function getWishlists(): Promise<PaginatedResponse<Wishlist>> {
  return withFallback(
    async () =>
      withAuthRefresh(async (options) => {
        const response = await getClient().wishlists.list(
          { limit: 50 },
          options,
        );

        const data = await Promise.all(
          response.data.map((wishlist) =>
            getClient().wishlists.get(
              wishlist.id,
              { expand: ["items", "items.product"] },
              options,
            ),
          ),
        );

        return { ...response, data };
      }),
    EMPTY_WISHLISTS_RESPONSE,
  );
}

export async function createWishlist(name: string) {
  return actionResult(async () => {
    const wishlist = await withAuthRefresh(async (options) =>
      getClient().wishlists.create(
        {
          name,
          is_private: true,
        },
        options,
      ),
    );

    updateTag("wishlists");
    return { wishlist };
  }, "Failed to create wishlist");
}

export async function addWishlistItem(variantId: string, quantity = 1) {
  return actionResult(async () => {
    const item = await withAuthRefresh(async (options) => {
      const response = await getClient().wishlists.list({ limit: 50 }, options);

      let wishlist = response.data.find((candidate) => candidate.is_default);

      if (!wishlist) {
        wishlist = await getClient().wishlists.create(
          {
            name: "My Wishlist",
            is_default: true,
            is_private: true,
          },
          options,
        );
      }

      return getClient().wishlists.items.create(
        wishlist.id,
        {
          variant_id: variantId,
          quantity,
        },
        options,
      );
    });

    updateTag("wishlists");
    return { item };
  }, "Failed to add product to wishlist");
}

export async function removeWishlistItem(wishlistId: string, itemId: string) {
  return actionResult(async () => {
    await withAuthRefresh(async (options) =>
      getClient().wishlists.items.delete(wishlistId, itemId, options),
    );

    updateTag("wishlists");
    return {};
  }, "Failed to remove product from wishlist");
}
