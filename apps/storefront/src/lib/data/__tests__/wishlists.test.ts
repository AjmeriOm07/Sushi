import { beforeEach, describe, expect, it, vi } from "vitest";

const mockClient = {
  wishlists: {
    list: vi.fn(),
    get: vi.fn(),
    create: vi.fn(),
    items: {
      create: vi.fn(),
      delete: vi.fn(),
    },
  },
};

vi.mock("@/lib/spree", () => ({
  getClient: () => mockClient,
  withAuthRefresh: vi.fn(
    async (fn: (options: { token: string }) => Promise<unknown>) =>
      fn({ token: "jwt-token" }),
  ),
}));

vi.mock("next/cache", () => ({
  updateTag: vi.fn(),
}));

import {
  addWishlistItem,
  getWishlists,
  removeWishlistItem,
} from "@/lib/data/wishlists";

describe("wishlist server actions", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("loads each wishlist with expanded items", async () => {
    mockClient.wishlists.list.mockResolvedValue({
      data: [{ id: "wish_1" }],
      meta: {
        page: 1,
        limit: 50,
        count: 1,
        pages: 1,
        from: 1,
        to: 1,
        in: 1,
        previous: null,
        next: null,
      },
    });
    mockClient.wishlists.get.mockResolvedValue({
      id: "wish_1",
      name: "My Wishlist",
      items: [],
    });

    const result = await getWishlists();

    expect(mockClient.wishlists.get).toHaveBeenCalledWith(
      "wish_1",
      { expand: ["items", "items.product"] },
      { token: "jwt-token" },
    );
    expect(result.data).toEqual([
      {
        id: "wish_1",
        name: "My Wishlist",
        items: [],
      },
    ]);
  });

  it("adds to the default wishlist", async () => {
    mockClient.wishlists.list.mockResolvedValue({
      data: [
        {
          id: "wish_default",
          is_default: true,
        },
      ],
    });
    mockClient.wishlists.items.create.mockResolvedValue({
      id: "item_1",
    });

    const result = await addWishlistItem("variant_1", 5);

    expect(mockClient.wishlists.create).not.toHaveBeenCalled();
    expect(mockClient.wishlists.items.create).toHaveBeenCalledWith(
      "wish_default",
      {
        variant_id: "variant_1",
        quantity: 5,
      },
      { token: "jwt-token" },
    );
    expect(result).toEqual({
      success: true,
      item: { id: "item_1" },
    });
  });

  it("creates a default wishlist when none exists", async () => {
    mockClient.wishlists.list.mockResolvedValue({ data: [] });
    mockClient.wishlists.create.mockResolvedValue({
      id: "wish_created",
      is_default: true,
    });
    mockClient.wishlists.items.create.mockResolvedValue({
      id: "item_1",
    });

    await addWishlistItem("variant_1");

    expect(mockClient.wishlists.create).toHaveBeenCalledWith(
      {
        name: "My Wishlist",
        is_default: true,
        is_private: true,
      },
      { token: "jwt-token" },
    );
  });

  it("removes an item through the wishlist API", async () => {
    mockClient.wishlists.items.delete.mockResolvedValue(undefined);

    const result = await removeWishlistItem("wish_1", "item_1");

    expect(mockClient.wishlists.items.delete).toHaveBeenCalledWith(
      "wish_1",
      "item_1",
      { token: "jwt-token" },
    );
    expect(result).toEqual({ success: true });
  });
});
