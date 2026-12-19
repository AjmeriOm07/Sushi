import { timingSafeEqual } from "node:crypto";
import type { RequestOptions } from "@spree/sdk";
import { SpreeError } from "@spree/sdk";
import type { NextRequest } from "next/server";
import { NextResponse } from "next/server";
import { getClient, withAuthRefresh } from "@/lib/spree";

const INTERNAL_SECRET_HEADER = "x-sushi-internal-secret";
const NO_STORE_HEADERS = { "Cache-Control": "no-store" };

interface CreateWishlistBody {
  action: "create";
  name: string;
  is_private?: boolean;
  is_default?: boolean;
}

interface AddWishlistItemBody {
  action: "add_item";
  wishlist_id: string;
  variant_id: string;
  quantity?: number;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isNonEmptyString(value: unknown): value is string {
  return typeof value === "string" && value.trim().length > 0;
}

function safeSecretMatches(
  headerValue: string | null,
  secret: string,
): boolean {
  if (!headerValue) return false;

  const provided = Buffer.from(headerValue);
  const expected = Buffer.from(secret);

  return (
    provided.length === expected.length && timingSafeEqual(provided, expected)
  );
}

function hasValidInternalSecret(request: NextRequest): boolean {
  const secret = process.env.SUSHI_INTERNAL_API_SECRET;
  if (!secret) return false;

  return safeSecretMatches(request.headers.get(INTERNAL_SECRET_HEADER), secret);
}

function getBearerToken(request: NextRequest): string | undefined {
  const authorization = request.headers.get("authorization");
  if (!authorization) return undefined;

  const match = /^Bearer\s+(.+)$/i.exec(authorization.trim());
  return match?.[1]?.trim() || undefined;
}

async function withCustomerAuthentication<T>(
  request: NextRequest,
  operation: (options: RequestOptions) => Promise<T>,
): Promise<T> {
  const token = getBearerToken(request);

  if (token) {
    return operation({ token });
  }

  return withAuthRefresh(operation);
}

function errorResponse(error: unknown): NextResponse {
  if (error instanceof SpreeError) {
    return NextResponse.json(
      {
        error: {
          code: error.code,
          message:
            error.status === 401
              ? "Customer authentication is required."
              : error.message,
        },
      },
      {
        status: error.status,
        headers: NO_STORE_HEADERS,
      },
    );
  }

  return NextResponse.json(
    {
      error: {
        code: "internal_error",
        message: "Wishlist request failed.",
      },
    },
    {
      status: 500,
      headers: NO_STORE_HEADERS,
    },
  );
}

function invalidRequest(message: string): NextResponse {
  return NextResponse.json(
    {
      error: {
        code: "invalid_request",
        message,
      },
    },
    {
      status: 400,
      headers: NO_STORE_HEADERS,
    },
  );
}

function checkInternalAccess(request: NextRequest): NextResponse | null {
  if (!process.env.SUSHI_INTERNAL_API_SECRET) {
    return NextResponse.json(
      {
        error: {
          code: "not_configured",
          message: "Sushi API is not configured.",
        },
      },
      { status: 503, headers: NO_STORE_HEADERS },
    );
  }

  if (!hasValidInternalSecret(request)) {
    return NextResponse.json(
      {
        error: {
          code: "unauthorized",
          message: "Invalid internal API secret.",
        },
      },
      { status: 401, headers: NO_STORE_HEADERS },
    );
  }

  return null;
}

function parseCreateBody(
  body: Record<string, unknown>,
): CreateWishlistBody | null {
  if (
    body.action !== "create" ||
    !isNonEmptyString(body.name) ||
    (body.is_private !== undefined && typeof body.is_private !== "boolean") ||
    (body.is_default !== undefined && typeof body.is_default !== "boolean")
  ) {
    return null;
  }

  return {
    action: "create",
    name: body.name.trim(),
    ...(body.is_private !== undefined ? { is_private: body.is_private } : {}),
    ...(body.is_default !== undefined ? { is_default: body.is_default } : {}),
  };
}

function parseAddItemBody(
  body: Record<string, unknown>,
): AddWishlistItemBody | null {
  if (
    body.action !== "add_item" ||
    !isNonEmptyString(body.wishlist_id) ||
    !isNonEmptyString(body.variant_id) ||
    (body.quantity !== undefined &&
      (!Number.isInteger(body.quantity) || (body.quantity as number) <= 0))
  ) {
    return null;
  }

  return {
    action: "add_item",
    wishlist_id: body.wishlist_id,
    variant_id: body.variant_id,
    ...(body.quantity !== undefined
      ? { quantity: body.quantity as number }
      : {}),
  };
}

export async function GET(request: NextRequest): Promise<NextResponse> {
  const accessError = checkInternalAccess(request);
  if (accessError) return accessError;

  const wishlistId =
    request.nextUrl.searchParams.get("id") ??
    request.nextUrl.searchParams.get("wishlist_id");

  try {
    let result;

    if (wishlistId) {
      result = await withCustomerAuthentication(request, (options) =>
        getClient().wishlists.get(
          wishlistId,
          { expand: ["items", "items.product"] },
          options,
        ),
      );
    } else {
      result = await withCustomerAuthentication(request, (options) =>
        getClient().wishlists.list({}, options),
      );
    }

    return NextResponse.json(result, {
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return errorResponse(error);
  }
}

export async function POST(request: NextRequest): Promise<NextResponse> {
  const accessError = checkInternalAccess(request);
  if (accessError) return accessError;

  let body: unknown;

  try {
    body = await request.json();
  } catch {
    return invalidRequest("Request body must be valid JSON.");
  }

  if (!isRecord(body)) {
    return invalidRequest("Request body must be a JSON object.");
  }

  try {
    if (body.action === "create") {
      const params = parseCreateBody(body);
      if (!params) {
        return invalidRequest("Invalid create wishlist request.");
      }

      const result = await withCustomerAuthentication(request, (options) =>
        getClient().wishlists.create(
          {
            name: params.name,
            ...(params.is_private !== undefined
              ? { is_private: params.is_private }
              : {}),
            ...(params.is_default !== undefined
              ? { is_default: params.is_default }
              : {}),
          },
          options,
        ),
      );

      return NextResponse.json(result, {
        status: 201,
        headers: NO_STORE_HEADERS,
      });
    }

    if (body.action === "add_item") {
      const params = parseAddItemBody(body);
      if (!params) {
        return invalidRequest("Invalid add wishlist item request.");
      }

      const result = await withCustomerAuthentication(request, (options) =>
        getClient().wishlists.items.create(
          params.wishlist_id,
          {
            variant_id: params.variant_id,
            ...(params.quantity !== undefined
              ? { quantity: params.quantity }
              : {}),
          },
          options,
        ),
      );

      return NextResponse.json(result, {
        status: 201,
        headers: NO_STORE_HEADERS,
      });
    }

    return invalidRequest('Action must be "create" or "add_item".');
  } catch (error) {
    return errorResponse(error);
  }
}

export async function DELETE(request: NextRequest): Promise<NextResponse> {
  const accessError = checkInternalAccess(request);
  if (accessError) return accessError;

  const wishlistId = request.nextUrl.searchParams.get("wishlist_id");
  const itemId = request.nextUrl.searchParams.get("item_id");

  if (!wishlistId || !itemId) {
    return invalidRequest("Both wishlist_id and item_id are required.");
  }

  try {
    await withCustomerAuthentication(request, (options) =>
      getClient().wishlists.items.delete(wishlistId, itemId, options),
    );

    return new NextResponse(null, {
      status: 204,
      headers: NO_STORE_HEADERS,
    });
  } catch (error) {
    return errorResponse(error);
  }
}
