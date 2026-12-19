"use client";

import { Check, Loader2, Send, X, XCircle } from "lucide-react";
import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useTranslations } from "next-intl";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useAuth } from "@/contexts/AuthContext";
import {
  handleSushiAction,
  type SushiPendingAction,
  sendSushiMessage,
} from "@/lib/data/sushi";
import { buildAccountLoginHref } from "@/lib/utils/account-redirect";
import { extractBasePath } from "@/lib/utils/path";

interface SushiMessage {
  id: number;
  role: "assistant" | "user";
  content: string;
}

export function SushiAgent() {
  const { user, loading } = useAuth();

  return (
    <SushiAgentContent
      key={user?.id ?? "guest"}
      isAuthenticated={Boolean(user)}
      loading={loading}
    />
  );
}

function SushiAgentContent({
  isAuthenticated,
  loading,
}: {
  isAuthenticated: boolean;
  loading: boolean;
}) {
  const t = useTranslations("sushi");
  const pathname = usePathname();
  const basePath = extractBasePath(pathname);
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<SushiMessage[]>([
    {
      id: 0,
      role: "assistant",
      content: t("greeting"),
    },
  ]);
  const [pendingActions, setPendingActions] = useState<SushiPendingAction[]>(
    [],
  );
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [actionId, setActionId] = useState<string | null>(null);
  const [nextMessageId, setNextMessageId] = useState(1);
  const [conversationId, setConversationId] = useState<string | null>(null);

  useEffect(() => {
    setConversationId(crypto.randomUUID());
  }, []);

  const loginHref = buildAccountLoginHref(basePath, pathname);

  const appendMessage = (role: SushiMessage["role"], content: string) => {
    setMessages((current) => [
      ...current,
      {
        id: nextMessageId,
        role,
        content,
      },
    ]);
    setNextMessageId((current) => current + 1);
  };

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const message = input.trim();
    if (!message || sending || !conversationId) return;

    appendMessage("user", message);
    setInput("");
    setSending(true);

    const result = await sendSushiMessage(message, conversationId);

    if (result.success) {
      appendMessage("assistant", result.message);
      setPendingActions(result.pendingActions);
    } else {
      appendMessage("assistant", t("unavailable"));
    }

    setSending(false);
  };

  const handlePendingAction = async (
    pendingAction: SushiPendingAction,
    command: "confirm" | "cancel",
  ) => {
    if (!conversationId) return;

    setActionId(pendingAction.action_id);

    const result = await handleSushiAction(
      pendingAction.action_id,
      command,
      conversationId,
    );

    if (result.success) {
      appendMessage("assistant", result.message);
      setPendingActions((current) =>
        current.filter(
          (action) => action.action_id !== pendingAction.action_id,
        ),
      );
    } else {
      appendMessage("assistant", t("unavailable"));
    }

    setActionId(null);
  };

  return (
    <div className="fixed bottom-6 right-6 z-50">
      {open && (
        <div className="mb-4 flex h-[520px] w-[360px] max-w-[calc(100vw-3rem)] flex-col overflow-hidden rounded-3xl border border-border bg-card shadow-2xl">
          <div className="flex items-center justify-between border-b border-border bg-primary px-4 py-3 text-primary-foreground">
            <div className="flex items-center gap-2">
              <div className="flex h-9 w-9 items-center justify-center overflow-hidden rounded-full ring-2 ring-primary-foreground/30">
                <Image
                  src="/sushi-logo.png"
                  alt=""
                  width={36}
                  height={36}
                  className="h-9 w-9 rounded-full object-cover"
                />
              </div>
              <div>
                <p className="font-semibold text-primary-foreground">
                  {t("title")}
                </p>
                <p className="text-xs text-primary-foreground/70">
                  {t("subtitle")}
                </p>
              </div>
            </div>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              onClick={() => setOpen(false)}
              aria-label={t("close")}
              className="text-primary-foreground hover:bg-primary-foreground/10 hover:text-primary-foreground"
            >
              <X className="h-5 w-5" />
            </Button>
          </div>

          <div
            className="flex-1 space-y-3 overflow-y-auto p-4"
            aria-live="polite"
          >
            {loading ? (
              <div className="flex items-center justify-center py-8">
                <Loader2 className="h-5 w-5 animate-spin text-gray-400" />
              </div>
            ) : (
              <>
                {!isAuthenticated && (
                  <div className="rounded-xl bg-gray-50 p-4 text-sm text-gray-600">
                    <p>{t("signInRequired")}</p>
                    <Button asChild size="sm" className="mt-3">
                      <Link href={loginHref}>{t("signIn")}</Link>
                    </Button>
                  </div>
                )}
                {messages.map((message) => (
                  <div
                    key={message.id}
                    className={`flex ${
                      message.role === "user" ? "justify-end" : "justify-start"
                    }`}
                  >
                    <div
                      className={`max-w-[85%] rounded-2xl px-3 py-2 text-sm ${
                        message.role === "user"
                          ? "bg-primary text-white"
                          : "bg-gray-100 text-gray-900"
                      }`}
                    >
                      {message.content}
                    </div>
                  </div>
                ))}

                {isAuthenticated &&
                  pendingActions.map((pendingAction) => (
                    <div
                      key={pendingAction.action_id}
                      className="rounded-xl border border-gray-200 bg-white p-3"
                    >
                      <p className="text-sm font-medium text-gray-900">
                        {t("confirmAction")}
                      </p>
                      <p className="mt-1 text-xs text-gray-500">
                        {pendingAction.description}
                      </p>
                      <div className="mt-3 flex gap-2">
                        <Button
                          size="sm"
                          onClick={() =>
                            handlePendingAction(pendingAction, "confirm")
                          }
                          disabled={actionId !== null}
                        >
                          {actionId === pendingAction.action_id ? (
                            <Loader2 className="h-4 w-4 animate-spin" />
                          ) : (
                            <Check className="h-4 w-4" />
                          )}
                          {t("confirm")}
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() =>
                            handlePendingAction(pendingAction, "cancel")
                          }
                          disabled={actionId !== null}
                        >
                          <XCircle className="h-4 w-4" />
                          {t("cancel")}
                        </Button>
                      </div>
                    </div>
                  ))}
              </>
            )}
          </div>

          {!loading && (
            <form
              onSubmit={handleSubmit}
              className="flex gap-2 border-t border-gray-200 p-3"
            >
              <Input
                value={input}
                onChange={(event) => setInput(event.target.value)}
                placeholder={t("placeholder")}
                aria-label={t("placeholder")}
                disabled={sending || !conversationId}
              />
              <Button
                type="submit"
                size="icon"
                disabled={!input.trim() || sending || !conversationId}
                aria-label={t("send")}
              >
                {sending ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <Send className="h-4 w-4" />
                )}
              </Button>
            </form>
          )}
        </div>
      )}

      <Button
        type="button"
        size="icon"
        className="h-14 w-14 overflow-hidden rounded-full p-0 shadow-lg ring-2 ring-background"
        onClick={() => setOpen((current) => !current)}
        aria-label={open ? t("close") : t("open")}
      >
        {open ? (
          <X className="h-6 w-6" />
        ) : (
          <Image
            src="/sushi-logo.png"
            alt=""
            width={56}
            height={56}
            className="h-14 w-14 object-cover"
          />
        )}
      </Button>
    </div>
  );
}
