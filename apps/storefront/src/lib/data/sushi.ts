"use server";

import { randomUUID } from "node:crypto";
import { cookies } from "next/headers";
import { getAccessToken } from "@/lib/spree";
import { getCustomer } from "./customer";

const GUEST_SESSION_COOKIE = "_sushi_guest_session";
const GUEST_SESSION_MAX_AGE = 60 * 60 * 24 * 30;

export interface SushiPendingAction {
  action_id: string;
  action_type: string;
  arguments: Record<string, unknown>;
  description: string;
  status: string;
  expires_at: string;
}

interface SushiAgentResponse {
  message: string;
  pending_actions?: SushiPendingAction[];
}

type SushiChatContext =
  | {
      customer_id: string;
      customer_token: string;
      customer_name: string | null;
    }
  | {
      guest_session_id: string;
    };

async function callSushiAgent(
  path: "chat" | "action",
  body: Record<string, unknown>,
) {
  const agentUrl = process.env.SUSHI_AGENT_URL?.trim();
  const internalSecret = process.env.SUSHI_INTERNAL_API_SECRET?.trim();

  if (!agentUrl || !internalSecret) {
    return null;
  }

  try {
    const response = await fetch(`${agentUrl}/${path}`, {
      method: "POST",
      cache: "no-store",
      headers: {
        "Content-Type": "application/json",
        "x-sushi-internal-secret": internalSecret,
      },
      body: JSON.stringify(body),
    });

    if (!response.ok) return null;

    return (await response.json()) as SushiAgentResponse;
  } catch {
    return null;
  }
}

async function getAuthenticatedCustomerContext() {
  const customer = await getCustomer();
  const token = await getAccessToken();

  if (!customer || !token) return null;

  return {
    customer_id: customer.id,
    customer_token: token,
    customer_name: customer.full_name,
  };
}

async function getGuestSessionId(): Promise<string> {
  const cookieStore = await cookies();
  const current = cookieStore.get(GUEST_SESSION_COOKIE)?.value;

  if (current && /^[0-9a-f-]{36}$/i.test(current)) {
    return current;
  }

  const sessionId = randomUUID();
  cookieStore.set(GUEST_SESSION_COOKIE, sessionId, {
    httpOnly: true,
    secure: process.env.NODE_ENV === "production",
    sameSite: "lax",
    path: "/",
    maxAge: GUEST_SESSION_MAX_AGE,
  });

  return sessionId;
}

async function getSushiChatContext(): Promise<SushiChatContext> {
  const customer = await getCustomer();
  const token = await getAccessToken();

  if (customer && token) {
    return {
      customer_id: customer.id,
      customer_token: token,
      customer_name: customer.full_name,
    };
  }

  return {
    guest_session_id: await getGuestSessionId(),
  };
}

export async function sendSushiMessage(
  message: string,
  conversationId: string,
) {
  const context = await getSushiChatContext();
  const result = await callSushiAgent("chat", {
    ...context,
    conversation_id: conversationId,
    message,
  });

  if (!result || typeof result.message !== "string") {
    return {
      success: false,
      error: "unavailable",
    } as const;
  }

  return {
    success: true,
    message: result.message,
    pendingActions:
      "customer_id" in context ? (result.pending_actions ?? []) : [],
  } as const;
}

export async function handleSushiAction(
  actionId: string,
  command: "confirm" | "cancel",
  conversationId: string,
) {
  const context = await getAuthenticatedCustomerContext();
  if (!context) {
    return {
      success: false,
      error: "authentication_required",
    } as const;
  }

  const result = await callSushiAgent("action", {
    ...context,
    conversation_id: conversationId,
    action_id: actionId,
    command,
  });

  if (!result || typeof result.message !== "string") {
    return {
      success: false,
      error: "unavailable",
    } as const;
  }

  return {
    success: true,
    message: result.message,
  } as const;
}
