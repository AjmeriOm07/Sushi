
import asyncio
import getpass

from app.agent.conversation import ConversationManager
from app.rag.service import RAGService
from app.mcp.client import SpreeMCPClient
from app.mcp.client import CustomerContext
from app.mcp.action_manager import ActionManager
from app.services.spree_client import SpreeClient
from llm.groq_client import LLMClient


def _print_help():
    print(
        "Commands:\n"
        "  login <email> [password]\n"
        "  logout\n"
        "  cart\n"
        "  confirm <action_id>\n"
        "  cancel <action_id>\n"
        "  exit"
    )


def _parse_login_command(command_parts):
    if len(command_parts) not in (2, 3):
        raise ValueError("Usage: login <email> [password]")

    email = command_parts[1]
    password = command_parts[2] if len(command_parts) == 3 else None

    return email, password


def _get_authenticated_customer(mcp_client):
    customer = mcp_client.get_customer_context()

    if not mcp_client.is_authenticated() or customer is None:
        raise PermissionError("Customer login is required.")

    return customer


def _validate_authentication_result(auth_result):
    if not isinstance(auth_result, dict):
        raise ValueError("Invalid authentication response.")

    token = auth_result.get("token")
    if not isinstance(token, str) or not token.strip():
        raise ValueError("Authentication response has no valid token.")

    customer = auth_result.get("user")
    if not isinstance(customer, dict):
        raise ValueError("Authentication response has no valid user.")

    customer_id = customer.get("id")
    if not isinstance(customer_id, str) or not customer_id.strip():
        raise ValueError(
            "Authentication response has no valid customer identity."
        )

    customer_name = customer.get("full_name")
    if customer_name is not None and not isinstance(customer_name, str):
        raise ValueError(
            "Authentication response has invalid customer information."
        )

    return CustomerContext(
        customer_id=customer_id,
        customer_name=customer_name,
        authenticated=True,
        customer_token=token,
    )


def _action_success_message(result):
    tool_result = result.get("result")
    structured_content = getattr(
        tool_result,
        "structured_content",
        None,
    )

    if isinstance(structured_content, dict):
        message = structured_content.get("message")
        if isinstance(message, str) and message.strip():
            return message.strip()

    if result.get("action_type") == "add_to_cart":
        return "Object added to cart"

    return f"Action executed: {result['status']}"


def _authenticate_customer(
    spree_client,
    mcp_client,
    manager,
    email,
    password,
):
    # Discard the previous customer's identity and session before contacting
    # the authentication service.
    mcp_client.set_customer_context(None)
    manager.reset_customer_session()

    auth_result = spree_client.login_customer(email, password)
    customer_context = _validate_authentication_result(auth_result)

    mcp_client.set_customer_context(customer_context)


async def _handle_action_command(
    command,
    action_id,
    action_manager,
    mcp_client,
):
    customer = _get_authenticated_customer(mcp_client)

    if command == "confirm":
        action_manager.confirm_action(
            action_id,
            customer.customer_id,
        )
        result = await action_manager.execute_confirmed_action(
            action_id,
            customer.customer_id,
            mcp_client,
        )
        print(_action_success_message(result))
        return

    action_manager.cancel_action(
        action_id,
        customer.customer_id,
    )
    print("Action cancelled.")


async def main():

    llm = LLMClient()
    rag_service = RAGService(top_k=2, candidate_k=20)
    mcp_client = SpreeMCPClient()
    action_manager = ActionManager()
    spree_client = SpreeClient()

    manager = None

    try:
        # Establish MCP connection.
        await mcp_client.connect()

        # Initialize conversation manager.
        manager = ConversationManager(
            llm,
            keep_turns=3,
            rag_service=rag_service,
            mcp_client=mcp_client,
            action_manager=action_manager,
        )

        greeting = "Hii, I am Sushi. How can I help you?"

        print("=" * 50)
        print("       SUSHI - AI SHOPPING ASSISTANT")
        print("=" * 50)
        print(f"\nSushi: {greeting}\n")
        print("Type 'exit' to end the conversation.\n")
        _print_help()

        manager.messages.append({
            "role": "assistant",
            "content": greeting
        })

        while True:

            try:
                user_input = input("You: ").strip()

                if user_input.lower() in ["exit", "quit"]:
                    break

                if not user_input:
                    continue

                command_parts = user_input.split(maxsplit=2)
                command = command_parts[0].lower()

                if command == "login":
                    try:
                        email, password = _parse_login_command(command_parts)
                    except ValueError as error:
                        print(error)
                        continue

                    try:
                        if password is None:
                            password = getpass.getpass("Password: ")

                        if not password:
                            print("Password cannot be empty.")
                            continue

                        _authenticate_customer(
                            spree_client,
                            mcp_client,
                            manager,
                            email,
                            password,
                        )

                        print("Customer login successful.")

                    except (KeyboardInterrupt, EOFError):
                        print("\nLogin cancelled.")

                    finally:
                        password = None

                    continue
                    

                if command == "logout":
                    if len(command_parts) != 1:
                        print("Usage: logout")
                        continue

                    mcp_client.set_customer_context(None)
                    manager.reset_customer_session()
                    print("Customer logout successful.")
                    continue

                if command == "cart":
                    _get_authenticated_customer(mcp_client)
                    result = await mcp_client.call_tool(
                        "get_active_cart",
                        {},
                    )
                    print(
                        "Active cart:",
                        getattr(result, "structuredContent", None)
                        or getattr(result, "content", None),
                    )
                    continue

                if command in {"confirm", "cancel"}:
                    if len(command_parts) != 2:
                        print(f"Usage: {command} <action_id>")
                        continue

                    await _handle_action_command(
                        command,
                        command_parts[1],
                        action_manager,
                        mcp_client,
                    )
                    continue

                pending_count = len(manager.pending_actions)
                response = await manager.send_message(user_input)

                print(f"\nSushi: {response}\n")

                for pending in manager.pending_actions[pending_count:]:
                    print(
                        f"Pending action: {pending['description']}"
                    )
                    print(
                        "Type 'confirm "
                        f"{pending['action_id']}' or "
                        "'cancel "
                        f"{pending['action_id']}'."
                    )

            except KeyboardInterrupt:
                break

            except Exception as error:
                print(f"\nAn error occurred: {error}\n")

    finally:
        await mcp_client.close()
        spree_client.close()
        rag_service.close()

    print("\nConversation ended.")

    if manager is not None:
        print("\n--- SESSION SUMMARY ---")
        print("Customer State:", manager.customer_state)
        print("Conversation Summary:", manager.summary)
        print("Usage:", manager.usage_tracker)


if __name__ == "__main__":
    asyncio.run(main())
