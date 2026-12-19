import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const { mockCookies, mockGetAccessToken, mockGetCustomer } = vi.hoisted(() => ({
  mockCookies: vi.fn(),
  mockGetAccessToken: vi.fn(),
  mockGetCustomer: vi.fn(),
}));

vi.mock("next/headers", () => ({
  cookies: mockCookies,
}));

vi.mock("@/lib/spree", () => ({
  getAccessToken: mockGetAccessToken,
}));

vi.mock("@/lib/data/customer", () => ({
  getCustomer: mockGetCustomer,
}));

import { handleSushiAction, sendSushiMessage } from "@/lib/data/sushi";

describe("Sushi customer authentication context", () => {
  const guestCookies = new Map<string, string>();

  beforeEach(() => {
    vi.clearAllMocks();
    guestCookies.clear();
    mockCookies.mockResolvedValue({
      get: (name: string) => {
        const value = guestCookies.get(name);
        return value ? { value } : undefined;
      },
      set: (name: string, value: string) => guestCookies.set(name, value),
    });
    vi.stubEnv("SUSHI_AGENT_URL", "http://localhost:8000");
    vi.stubEnv("SUSHI_INTERNAL_API_SECRET", "test-secret");
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
  });

  it("reads the access token after customer lookup can refresh it", async () => {
    let accessToken = "expired-token";
    mockGetCustomer.mockImplementation(async () => {
      await Promise.resolve();
      accessToken = "refreshed-token";
      return {
        id: "cust_123",
        full_name: "Test Customer",
      };
    });
    mockGetAccessToken.mockImplementation(async () => accessToken);

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ message: "Ready", pending_actions: [] }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await sendSushiMessage(
      "Show my wishlist",
      "conversation-123",
    );

    expect(result).toEqual({
      success: true,
      message: "Ready",
      pendingActions: [],
    });
    expect(mockGetCustomer).toHaveBeenCalledOnce();
    expect(mockGetAccessToken).toHaveBeenCalledOnce();
    expect(JSON.parse(fetchMock.mock.calls[0][1].body as string)).toMatchObject(
      {
        customer_id: "cust_123",
        customer_token: "refreshed-token",
        conversation_id: "conversation-123",
      },
    );
  });

  it("allows guest questions with an httpOnly session identity and no customer token", async () => {
    mockGetCustomer.mockResolvedValue(null);
    mockGetAccessToken.mockResolvedValue(undefined);

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          message: "This product is available.",
          pending_actions: [{ action_id: "must-not-be-shown" }],
        }),
        {
          status: 200,
          headers: { "Content-Type": "application/json" },
        },
      ),
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await sendSushiMessage(
      "Tell me about this product",
      "conversation-123",
    );

    expect(result).toEqual({
      success: true,
      message: "This product is available.",
      pendingActions: [],
    });
    expect(JSON.parse(fetchMock.mock.calls[0][1].body as string)).toMatchObject(
      {
        guest_session_id: expect.stringMatching(/^[0-9a-f-]{36}$/i),
        message: "Tell me about this product",
        conversation_id: "conversation-123",
      },
    );
    expect(
      JSON.parse(fetchMock.mock.calls[0][1].body as string),
    ).not.toHaveProperty("customer_token");
    expect(guestCookies.has("_sushi_guest_session")).toBe(true);
  });

  it("does not allow guests to execute customer actions", async () => {
    mockGetCustomer.mockResolvedValue(null);
    mockGetAccessToken.mockResolvedValue(undefined);
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const result = await handleSushiAction(
      "action-id",
      "confirm",
      "conversation-123",
    );

    expect(result).toEqual({
      success: false,
      error: "authentication_required",
    });
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("uses the current conversation ID when executing a customer action", async () => {
    mockGetCustomer.mockResolvedValue({
      id: "cust_123",
      full_name: "Test Customer",
    });
    mockGetAccessToken.mockResolvedValue("customer-token");

    const fetchMock = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ message: "Wishlist updated." }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      }),
    );
    vi.stubGlobal("fetch", fetchMock);

    const result = await handleSushiAction(
      "action-123",
      "confirm",
      "conversation-123",
    );

    expect(result).toEqual({
      success: true,
      message: "Wishlist updated.",
    });
    expect(JSON.parse(fetchMock.mock.calls[0][1].body as string)).toMatchObject(
      {
        customer_id: "cust_123",
        customer_token: "customer-token",
        conversation_id: "conversation-123",
        action_id: "action-123",
        command: "confirm",
      },
    );
  });
});
